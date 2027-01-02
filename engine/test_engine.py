import ast
import io
import json
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

from . import __main__ as terminal
from . import agent, manager, ollama, review
from .agent import keep_rest, read_reply
from .core import BUSY, Engine, claim
from .ollama import ModelError, Reply
from .project import Project, Refused

PLAN = "## Goal\nAdd numbers.\n\n## Features\n- Adds\n- Prints\n- Asks\n\n## Done when\n- it adds\n- zero works\n- it prints"
GOOD = "def add(a, b):\n    return a + b\n"
BAD = "def add(a, b):\n    return a - b\n"
MORE = "def add(a, b):\n    return a + b + 1\n"
ADD = {"title": "Add two numbers", "agent": "builder", "files": ["calc.py"], "goal": "Write add(a, b).", "checks": [{"call": "add(2, 3)", "gives": "5"}, {"call": "add(0, 0)", "gives": "0"}]}
MAIN = {"title": "Ask for two numbers", "agent": "upgrader", "files": ["calc.py"], "goal": "Add main().", "checks": [{"typed": ["2", "3"], "prints": "Total: 5"}]}
PROGRAM = GOOD + "\n\nif __name__ == \"__main__\":\n    print(\"Total:\", add(int(input()), int(input())))\n"
SHOWS = ["<2>", "<3>", "Total: 5"]


def answer(code: str, words: str = "", file: str = "calc.py") -> str:
    return f"FILE: {file}\n```python\n{code}```\n{words}"


class FakeModel:
    """Gives scripted answers, and remembers what it was asked."""

    def __init__(self, *replies: str | BaseException | Reply) -> None:
        self.replies = list(replies)
        self.asked = []

    def __call__(self, model: str, messages: list[dict], **options) -> Reply:
        self.asked.append({"model": model, "messages": messages, **options})
        reply = self.replies.pop(0)
        if isinstance(reply, BaseException):
            raise reply
        return reply if isinstance(reply, Reply) else Reply(reply)

    def ask(self, messages: list[dict], **options) -> Reply:
        return self("test-model", messages, **options)


def written_steps(**changes) -> str:
    """The Manager's reply with one step."""
    return json.dumps({"steps": [{"title": "Add", "kind": "change", "files": ["calc.py"], "goal": "Write add."} | changes]})


def written_calls(*calls: tuple[str, str]) -> str:
    return json.dumps({"calls": [{"call": call, "gives": gives} for call, gives in calls]})


def written_screen(*lines: str) -> str:
    return json.dumps({"screen": lines})


class EngineCase(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.heard = []

    def open(self, *replies: str | Exception | Reply) -> Engine:
        self.model = FakeModel(*replies)
        return Engine(self.folder, "test-model", self.model, self.heard.append)

    def ready(self, *replies: str | Exception | Reply, steps: list[dict] = [ADD]) -> Engine:
        """An engine with an approved plan, approved steps, and permission to run code."""
        engine = self.open(PLAN, *replies)
        engine.start_project("Calc")
        engine.brainstorm("calc", "a calculator")
        engine.approve_plan("calc")
        engine.approve_steps("calc", steps)
        engine.allow("calc")
        self.model.asked.clear()
        return engine

    def states(self, task: int = 1) -> list[str]:
        return [event["state"] for event in self.heard if event["task"] == task and event["state"]]


class Planning(EngineCase):
    def test_nothing_is_built_until_the_plan_is_approved(self) -> None:
        engine = self.open(PLAN)
        engine.start_project("Calc")
        for blocked in (lambda: engine.draft("calc"), lambda: engine.approve_steps("calc", [ADD]), lambda: engine.approve_plan("calc")):
            with self.assertRaises(Refused):
                blocked()
        engine.brainstorm("calc", "a calculator")
        with self.assertRaises(Refused):
            engine.draft("calc")
        self.assertEqual(engine.code("calc").files(), {})
        self.assertEqual(engine.tasks("calc"), [])

    def test_changing_the_plan_needs_a_new_approval(self) -> None:
        engine = self.open(PLAN, PLAN)
        engine.start_project("Calc")
        engine.brainstorm("calc", "a calculator")
        engine.approve_plan("calc")
        engine.brainstorm("calc", "make it louder")
        self.assertFalse(engine.project("calc")["approved"])
        self.assertEqual([message["role"] for message in self.model.asked[1]["messages"]], ["system", "user", "assistant", "user"])

    def test_a_project_can_be_started_again_after_installing_git(self) -> None:
        engine = self.open()
        with mock.patch("engine.project.shutil.which", return_value=None), self.assertRaisesRegex(Refused, "Git is needed"):
            engine.start_project("Calc")
        self.assertEqual(engine.start_project("Calc"), "calc")

    def test_an_incomplete_plan_cannot_be_approved(self) -> None:
        engine = self.open("Sure, sounds fun!")
        engine.start_project("Calc")
        self.assertEqual(len(engine.brainstorm("calc", "a calculator")[1]), 3)
        with self.assertRaises(Refused):
            engine.approve_plan("calc")

    def test_a_failed_plan_does_not_leave_the_manager_looking_busy(self) -> None:
        engine = self.open(ModelError("Ollama is not answering."))
        engine.start_project("Calc")
        with self.assertRaises(ModelError):
            engine.brainstorm("calc", "a calculator")
        self.assertEqual(self.heard[-1]["state"], "idle")

    def test_every_step_needs_an_agent_a_goal_and_a_check(self) -> None:
        self.assertEqual(manager.step_problems([ADD, MAIN]), [])
        bad = [{"agent": "manager"}, {"goal": ""}, {"checks": []}, {"files": []}, {"files": ["../calc.py"]}, {"files": ["random.py"]},
               {"checks": [{"call": "add", "gives": "5"}]}, {"checks": [{"call": "add(1, 2)", "gives": "three things"}]},
               {"checks": [{"call": "get_name()", "gives": "'Sam'"}]}, {"checks": [{"typed": [], "prints": ""}]}, {"checks": [{"typed": [], "prints": "a\nb"}]}]
        for change in bad:
            with self.subTest(change):
                self.assertEqual(len(manager.step_problems([ADD | change])), 1)
        self.assertTrue(manager.step_problems([]))
        self.assertTrue(manager.step_problems([ADD] * 6))

    def test_the_worked_examples_follow_the_rules(self) -> None:
        calls = manager.EXAMPLE_CALLS["calls"]
        replies = [json.dumps(manager.EXAMPLE), json.dumps({"calls": calls[:1]}), json.dumps({"calls": calls[1:]}), json.dumps(manager.EXAMPLE_SCREEN)]
        steps, problems = manager.draft_steps(FakeModel(*replies).ask, "x", {})
        self.assertEqual(problems, [])
        files = {
            "pay.py": "def total_pay(hours, rate):\n    return round(sum(hours) * rate, 2)\n",
            "storage.py": "import json\nimport os\n\n\ndef save_hours(name, hours):\n    with open(name, 'w') as file:\n        json.dump(hours, file)\n\n\n"
                          "def load_hours(name):\n    if not os.path.exists(name):\n        return []\n    with open(name) as file:\n        return json.load(file)\n",
            "main.py": "from pay import total_pay\nfrom storage import load_hours, save_hours\n\n\ndef ask(question):\n    while True:\n        try:\n            return float(input(question))\n"
                       "        except ValueError:\n            print('That is not a number. Try again.')\n\n\ndef main():\n    hours, rate = load_hours('hours.txt'), ask('Rate? ')\n"
                       "    while (choice := input('Choose add, show, or quit: ')) != 'quit':\n        if choice == 'add':\n            hours.append(ask('Hours? '))\n"
                       "            save_hours('hours.txt', hours)\n            print(f'Saved {hours[-1]:g} hours.')\n        else:\n            print(f'You earned ${total_pay(hours, rate):.2f}')\n\n\nif __name__ == '__main__':\n    main()\n",
        }
        for step in steps:
            for result in review.run_checks(files, [{**check, "files": step["files"]} for check in step["checks"]]):
                self.assertIsNone(result["problem"])

    def test_one_call_cannot_have_two_answers(self) -> None:
        checks = [{"call": "load('a.txt')", "gives": "[]"}, {"call": "load('a.txt')", "gives": "[1]"}, {"call": "save('a.txt', [1]); load('a.txt')", "gives": "[1]"}]
        problems = manager.step_problems([ADD | {"checks": checks}])
        self.assertEqual(len(problems), 1)
        self.assertIn("can't give both [] and [1]", problems[0])
        self.assertEqual(manager.usable(checks), [checks[0], checks[2]])

    def test_asking_again_gives_a_different_answer(self) -> None:
        engine = self.open(PLAN, "{}", "{}", "{}", "{}")
        engine.start_project("Calc")
        engine.brainstorm("calc", "a calculator")
        engine.approve_plan("calc")
        engine.draft("calc")
        engine.draft("calc")
        seeds = [asked["seed"] for asked in self.model.asked]
        self.assertEqual(len(set(seeds)), 5)

    def test_the_manager_gets_one_chance_to_correct_its_steps(self) -> None:
        engine = self.open(PLAN, written_steps(files=["../calc.py"]), written_steps(), written_calls(("add(2, 3)", "5")))
        engine.start_project("Calc")
        engine.brainstorm("calc", "a calculator")
        engine.approve_plan("calc")
        drafted, problems = engine.draft("calc")
        self.assertEqual((problems, drafted[0]["checks"]), ([], [{"call": "add(2, 3)", "gives": "5"}]))
        self.assertEqual(drafted[0]["agent"], "builder")  # The file does not exist yet, whatever the model called it.
        self.assertIn("../calc.py", self.model.asked[2]["messages"][-1]["content"])
        self.assertEqual(engine.tasks("calc"), [])

    def test_only_the_checks_are_asked_for_again_if_only_they_are_wrong(self) -> None:
        model = FakeModel(written_steps(), written_calls(("add", "5"), ("add(0, 0)", "0")), written_calls(("add(2, 3)", "5"), ("add(0, 0)", "0")))
        steps, problems = manager.draft_steps(model.ask, "x", {})
        self.assertEqual(([check["call"] for check in steps[0]["checks"]], problems), (["add(2, 3)", "add(0, 0)"], []))
        self.assertIn("add is not a Python call", model.asked[2]["messages"][-1]["content"])

    def test_a_sample_screen_becomes_checks_and_part_of_the_goal(self) -> None:
        screen = written_screen("$ python calc.py", "First number: <2>", "Second number: <3>", "-----", "Total: 5", "Again? <no>", "Bye!\\nTotal: 5")
        steps, problems = manager.draft_steps(FakeModel(written_steps(goal="Write main()."), written_screen("Number: <2>"), screen).ask, "x", {})
        self.assertEqual((steps[0]["checks"], problems), ([{"typed": ["2", "3", "no"], "prints": "Total: 5", "after": "3"}, {"typed": ["2", "3", "no"], "prints": "Bye!", "after": "no"}], []))
        self.assertIn("Write main().\n\nThis is how it looks on the screen. What a person types is between < and >.\nFirst number: <2>\nSecond number: <3>\n-----\nTotal: 5\n", steps[0]["goal"])
        self.assertEqual(review.shorten([review.describe(check) for check in steps[0]["checks"]]), ["Typing 2, 3, no prints 'Total: 5'", "... and prints 'Bye!'"])

    def test_answers_with_data_from_nowhere_are_sent_back(self) -> None:
        story = [("load('a.txt')", "[('Food', 50)]"), ("save('a.txt', 'Pets', 5); load('a.txt')", "[('Pets', 5)]"), ("load('a.txt')", "[('Pets', 5)]")]
        model = FakeModel(written_steps(goal="Write save and load."), *[written_calls(*story)] * 3)
        steps, problems = manager.draft_steps(model.ask, "x", {})
        self.assertEqual(([check["gives"] for check in steps[0]["checks"]], problems), (["[('Pets', 5)]", "[('Pets', 5)]"], []))
        self.assertIn("load('a.txt') can't give 'Food', because nothing before it says 'Food'", model.asked[2]["messages"][-1]["content"])

    def test_checks_only_call_functions_the_project_has(self) -> None:
        strange, fine = ("add(2, 3); save_data(5); load_data()", "5"), ("total = add(2, 3); more(round(total))", "6")
        model = FakeModel(written_calls(strange, fine), written_calls(fine))
        step = {"title": "More", "agent": "upgrader", "files": ["calc.py"], "goal": "Write more(a).", "checks": []}
        self.assertEqual(manager.with_checks(model.ask, step, [], {"calc.py": GOOD}, 1)["checks"], [{"call": fine[0], "gives": "6"}])
        self.assertIn("uses save_data, and nothing in this project has that name", model.asked[1]["messages"][-1]["content"])
        self.assertEqual(manager.unknown_names([{"call": "add(2, 3)", "gives": "5"}], ""), [])  # A goal without names leaves them to the checks.

    def test_two_checks_written_as_one_are_sent_back(self) -> None:
        glued, fine = [("add(2, 3); add(0, 0)", "5")], [("add(2, 3)", "5"), ("add(0, 0)", "0")]
        for answers, kept in (([glued, fine], fine), ([glued] * 3, glued)):  # A function that remembers things may really need it.
            model = FakeModel(*[written_calls(*calls) for calls in answers])
            checks = manager.with_checks(model.ask, ADD | {"checks": []}, [], {}, 1)["checks"]
            self.assertEqual([(check["call"], check["gives"]) for check in checks], kept)
        self.assertIn("uses add more than once, and only the last answer counts", model.asked[1]["messages"][-1]["content"])

    def test_the_sample_shows_everything_in_the_plan(self) -> None:
        part = {"title": "Add", "agent": "builder", "files": ["calc.py"], "goal": "Write add(a, b).", "checks": [{"call": "add(2, 3)", "gives": "5"}]}
        model = FakeModel(json.dumps({"steps": [{"title": goal, "kind": "new", "files": ["calc.py"], "goal": goal} for goal in ("Write add(a, b).", "Write main().")]}),
                          written_calls(("add(2, 3)", "5")), written_screen(*SHOWS), written_screen(*SHOWS, "Bye"))
        steps, _ = manager.draft_steps(model.ask, "The approved plan:\n\n- Says Bye", {})
        about = "The approved plan:\n\n- Says Bye\n\nThese parts are finished:\n- Write add(a, b).\n  add(2, 3) gives 5\n\nShow the program that this step makes:\nWrite main()."
        self.assertEqual((model.asked[1]["messages"][1]["content"], model.asked[2]["messages"][1]["content"]), ("Write add(a, b).", about))
        manager.change_step(model.ask, steps, 2, "say Bye", {}, plan="The approved plan:\n\n- Says Bye")
        self.assertEqual(model.asked[3]["messages"][1]["content"], about)
        model = FakeModel(written_screen(*SHOWS))
        manager.with_checks(model.ask, MAIN | {"checks": []}, [part], {}, 1)
        self.assertTrue(model.asked[0]["messages"][1]["content"].startswith("These parts are finished:"))

    def test_a_program_that_is_different_every_time_only_has_to_work(self) -> None:
        guess = ["Guess: <40>", "Right!"]
        for goal in ("Write main(). It picks a random number and asks for a guess.", "Write main(). It asks for a birthday and shows how many days it is from today."):
            model = FakeModel(written_screen("[computer picks 40]", *guess))
            step = manager.with_checks(model.ask, MAIN | {"goal": goal, "checks": []}, [], {}, 1)
            self.assertEqual((step["checks"], manager.open_ended(step), manager.step_problems([step])), ([{"typed": ["40"], "prints": "", "picks": ["40"]}], True, []))
            self.assertIn(f"{manager.SCREEN}\n(The computer picks 40.)\nGuess: <40>", step["goal"])
            self.assertEqual("(The computer picks 2.)" in model.asked[0]["messages"][0]["content"], "random" in goal)
        # The player can correct the example, and it stays one.
        step = manager.rewrite_step([step], 1, "Guess: <7>\nWrong!")[0]
        self.assertEqual(step["checks"], [{"typed": ["7"], "prints": "", "picks": []}])
        model = FakeModel(written_screen(*SHOWS))
        self.assertFalse(manager.open_ended(manager.with_checks(model.ask, MAIN | {"checks": []}, [], {}, 1)))

    def test_a_new_question_is_in_the_sample(self) -> None:
        now, greeted, asked, again = ["Bill: <50>", "Total: 60"], ["Bill: <50>", "Total: 60, Sam"], ["Name: <Sam>", "Bill: <50>", "Total: 60, Sam"], ["Bill: <x>", "Not a number.", "Bill: <50>", "Total: 60"]
        for change, screen, missing in (
            ("Ask for my name first.", greeted, True), ("Ask for my name first.", asked, False), ("If the bill has letters, ask again.", again, False),
            ("When it asks for the bill, allow a dollar sign.", ["Bill: <$50>", "Total: 60"], False), ("When I ask for the total, add my name.", greeted, False), ("Do not ask for the bill.", ["Total: 60"], False),
        ):
            with self.subTest(change):
                self.assertEqual(bool(manager.not_asked(screen, now, change)), missing)
        self.assertEqual(manager.not_asked([], [], "Ask for my name first."), [])  # A step that is tested with calls has no screen.
        model = FakeModel(written_screen(*greeted), written_screen(*asked))
        step = manager.with_checks(model.ask, MAIN | {"checks": []}, [], {"calc.py": "x"}, 1, {"screen": now}, "Ask for my name first.")
        self.assertEqual(step["checks"][0]["typed"], ["Sam", "50"])
        self.assertIn("Show the new question", model.asked[1]["messages"][-1]["content"])

    def test_somebody_plays_the_example_game(self) -> None:
        game, picks = MAIN | {"goal": "Write main(). It picks a random number and asks for a guess.", "checks": []}, "(The computer picks 40.)"
        model = FakeModel(written_screen(picks, "Guess: <>", "Too low!", "Guess: <40>", "Right!"), written_screen(picks, "Guess: <7>", "Too low!", "Guess: <40>", "Right!", "Press Enter to close: <>"))
        self.assertEqual(manager.with_checks(model.ask, game, [], {}, 1)["checks"][0]["typed"], ["7", "40", ""])
        self.assertIn("Show a real answer every time", model.asked[1]["messages"][-1]["content"])

    def test_a_change_to_a_game_says_what_the_computer_picks(self) -> None:
        change = MAIN | {"goal": "Change main(). It asks for a guess.", "checks": []}
        model = FakeModel(written_screen("Guess: <40>", "Right!"), written_screen("(The computer picks 40.)", "Guess: <40>", "Right!"))
        step = manager.with_checks(model.ask, change, [], {"calc.py": "import random\n"}, 1)
        self.assertIn("Say what it picks this time", model.asked[1]["messages"][-1]["content"])
        self.assertEqual(step["checks"], [{"typed": ["40"], "prints": "Right!", "after": "40", "picks": ["40"]}])
        for code, other_guess in (("import random\n", True), ("import json\n", False)):
            model = FakeModel(written_screen("(The computer picks 40.)", "Guess: <40>", "Right!"))
            manager.with_checks(model.ask, change, [], {"calc.py": code}, 1, {"screen": SHOWS}, "say Close!")
            self.assertEqual("change what they type" in model.asked[0]["messages"][-1]["content"], other_guess)

    def test_what_only_the_program_can_show_is_part_of_it(self) -> None:
        goals = ["Write add(a, b).", "Write get_number(). It asks for a number.", "Write main().", "Change main(). It says goodbye."]
        steps = json.dumps({"steps": [{"title": goal, "kind": "new", "files": ["calc.py"], "goal": goal} for goal in goals]})

        def drafted(plan: str, *replies: str) -> list[str]:
            found, problems = manager.draft_steps(FakeModel(steps, *replies).ask, plan, {})
            self.assertEqual((problems, found[0]["agent"]), ([], "builder"))
            return [step["goal"].partition("\n")[0] for step in found]
        calls, screen = written_calls(("add(2, 3)", "5")), written_screen(*SHOWS)
        self.assertEqual(drafted("A calculator", calls, screen, screen), [goals[0], f"{goals[1]} {goals[2]}", goals[3]])
        # A step that gets no usable checks goes the same way. If the program is different every time, nobody could check half of it.
        self.assertEqual(drafted("A calculator", *[written_calls(("add", "1"))] * 3, screen, screen), [" ".join(goals[:3]), goals[3]])
        self.assertEqual(drafted("It shows the date of today", calls, screen), [goals[0], " ".join(goals[1:])])

    def test_a_game_of_chance_is_one_step(self) -> None:
        plan = "The approved plan:\n\nGuess a random number. Run it with `python random.py`."
        model = FakeModel(written_screen("(The computer picks 5.)", *SHOWS))
        [step], problems = manager.draft_steps(model.ask, plan, {})
        self.assertEqual((step["files"], step["checks"], problems), (["my_random.py"], [{"typed": ["2", "3"], "prints": "", "picks": ["5"]}], []))
        self.assertEqual(model.asked[0]["messages"][1]["content"], f"Write main() and everything it needs, so that this whole plan works.\n\n{plan}")
        self.assertTrue(step["goal"].startswith(model.asked[0]["messages"][1]["content"]))
        model = FakeModel(written_screen(*SHOWS))
        manager.change_step(model.ask, [step], 1, "say Bye", {}, plan=plan)
        self.assertEqual(model.asked[0]["messages"][1]["content"].count(plan), 1)

    def test_a_random_answer_is_only_tested_for_what_is_always_true(self) -> None:
        model = FakeModel(written_calls(("import random; code = make_code(); print(code); make_code()", "'abc'")), written_calls(("len(make_code(3))", "3"), ("1 <= roll() <= 6", "True")))
        step = manager.with_checks(model.ask, ADD | {"goal": "Write make_code(length) and roll(). Both are random.", "checks": []}, [], {}, 1)
        self.assertEqual([check["call"] for check in step["checks"]], ["len(make_code(3))", "1 <= roll() <= 6"])
        self.assertIn("test only what is always true", model.asked[0]["messages"][0]["content"])
        checks = [{"call": call, "gives": gives} for call, gives in (("roll(2)", "[3, 5]"), ("roll(0)", "[]"), ("len(roll(2))", "2"), ("total([3, 5])", "8"))]
        self.assertEqual([check["call"] for check, _ in manager.by_luck(checks, "Write roll(n). It returns n random numbers with random.randint(1, 6). Write total(rolls).")], ["roll(2)"])

    def test_the_players_own_words_can_be_in_the_answer(self) -> None:
        calls = {"call": "advice('abc')", "gives": "['Add a number']"}
        model = FakeModel(written_calls(("advice('abc')", "['Add a number', 'Add a symbol']")))
        steps = manager.change_step(model.ask, [{"title": "Advice", "agent": "builder", "files": ["a.py"], "goal": "Write advice(word).", "checks": [calls]}], 1, "Say 'Add a number' and 'Add a symbol'.", {})
        self.assertEqual((steps[0]["checks"][0]["gives"], len(model.asked)), ("['Add a number', 'Add a symbol']", 1))

    def test_a_person_never_types_code(self) -> None:
        self.assertIn("never types code such as add(2, 3)", manager.check_problem({"typed": ["Sam", "add(2, 3)"], "prints": "5"}))
        self.assertIsNone(manager.check_problem({"typed": ["Sam (me)", "2 + 3"], "prints": "5"}))

    def test_printing_is_not_an_answer(self) -> None:
        self.assertIn("gives nothing back", manager.check_problem({"call": "total = add(2, 3); print(total)", "gives": "5"}))

    def test_a_change_to_a_program_starts_from_what_it_shows_now(self) -> None:
        now = ["Name: <Sam>", "Hi Sam"]
        after = ["Name: <7>", "That is not a name.", *now]
        goals = ("Make main() check the name.", "Ask again in the same place.")
        steps = json.dumps({"steps": [{"title": goal, "kind": "fix", "files": ["app.py"], "goal": goal} for goal in goals]})
        model = FakeModel(steps, written_screen(*now), written_screen(*after))
        drafted, problems = manager.draft_steps(model.ask, "x", {"app.py": "code"}, change="7 is not a name", screens={"app.py": now}, fails=lambda _, checks: any("not a name" in check["prints"] for check in checks))
        self.assertEqual((len(drafted), problems), (1, []))  # Both steps change the same program, so they share one sample.
        self.assertTrue(drafted[0]["goal"].startswith(" ".join(goals)) and drafted[0]["goal"].endswith("\n".join(after)))
        _, _, last, change = [message["content"] for message in model.asked[1]["messages"][:4]]
        self.assertEqual(json.loads(last), {"screen": now})
        self.assertIn("7 is not a name", change)
        self.assertIn("All of this works already", model.asked[2]["messages"][-1]["content"])

    def test_a_change_to_a_function_still_gets_calls(self) -> None:
        screens = {"app.py": ["Name: <Sam>"]}
        code = {"app.py": "def greet(name):\n    return 'Hi ' + name\n\n\ndef ask():\n    return input('Name: ')\n\n\ndef play():\n    return greet(ask())\n", "bad.py": "def"}
        for goal, files, expected in (
            ("Write bye(name).", ["app.py"], False), ("Change greet(name).", ["app.py"], False), ("Make it ask again.", ["app.py"], True), ("Make it ask again.", ["other.py"], False),
            ("In play(), say Hello.", ["app.py"], True), ("Say Hello if len(name) > 3.", ["app.py"], True),
        ):
            with self.subTest(goal):
                self.assertEqual(manager.changes_program({"goal": goal, "files": files}, screens, code), expected)

    def test_a_check_has_to_use_the_project(self) -> None:
        for call in ("import random; guess = 95; abs(guess - 97) <= 5 and random.randint(1, 2) < 3", "sorted([2, 1])", "[2, 1].index(1)"):
            self.assertIn("never uses this project", manager.check_problem({"call": call, "gives": "True"}))
        for call in ("import pay; pay.total([8])", "abs(change(3))", "len(Deck().cards) == 52", "import random; random.seed(1); 1 <= roll() <= 6"):
            self.assertIsNone(manager.check_problem({"call": call, "gives": "True"}))

    def test_numbers_from_the_plan_reach_the_steps(self) -> None:
        plan = "# Features\n1. Asks for a word\n- Short is under 6 letters.\n- Repeats 3 times"
        bad, good = "Write rate(word), 3 times.", "Write rate(word), 3 times. Short is under 6 letters."
        checks = written_calls(("rate('a')", "'short'"))
        model = FakeModel(written_steps(goal=bad), written_steps(goal=good), checks)
        steps, problems = manager.draft_steps(model.ask, plan, {})
        self.assertEqual((steps[0]["goal"], problems), (good, []))
        self.assertEqual(model.asked[1]["messages"][-1]["content"].splitlines()[1:], ['- No step says this: "Short is under 6 letters.". Copy it into the goal of the step that needs it.'])
        for second in (written_steps(goal=bad), written_steps(goal=""), "{}"):  # It can be wrong about what matters, so it asks once and never blocks.
            steps, problems = manager.draft_steps(FakeModel(written_steps(goal=bad), second, checks).ask, plan, {})
            self.assertEqual((steps[0]["goal"], problems), (bad, []))
        model = FakeModel(written_steps(goal=bad), checks)  # Every step of a change comes with the player's own words.
        self.assertEqual(manager.draft_steps(model.ask, "Say 6.", {"a.py": "x = 7\n"}, change="Say 6.")[1], [])

    def test_only_a_step_that_asks_questions_gets_a_sample_screen(self) -> None:
        for goal, program in (("Write main().", True), ("Write the menu. It asks for a name.", True), ("Write total(numbers). An empty list returns 0.", False), ("Write task_line(task).", False)):
            with self.subTest(goal):
                model = FakeModel(written_steps(goal=goal), written_screen("Name: <Sam>", "Hi Sam") if program else written_calls((f"{goal.split()[1].split('(')[0]}([1])", "1")))
                self.assertEqual(manager.draft_steps(model.ask, "x", {})[1], [])

    def test_made_up_lines_are_taken_out_of_the_sample(self) -> None:
        screen = ["Category: <Food>", "Totals:", "Food: $50.00", "- Travel: $0.00", "Other categories: 0", "Budget left: $0.00", "Pets: $5.00"]
        self.assertEqual(manager.without_made_up(screen, "Print the budget left."), ["Category: <Food>", "Totals:", "Food: $50.00", "Budget left: $0.00", "Pets: $5.00"])
        self.assertEqual(manager.without_made_up(["Category: <Food>", "Food: $0.00"], "Print totals."), ["Category: <Food>", "Food: $0.00"])

    def test_an_answer_that_is_not_marked_as_typed_is_sent_back(self) -> None:
        goal = "Write main(). Ask for the name, the bill, and number of people. Then print the bill and the tip."
        bad = "Name: <Sam>", "Bill: $50.00", "Number of people: 4", "Tip: $5.00"
        good = "Name: <Sam>", "The bill: <50>", "How many? <4>", "Bill: $50.00", "Tip: $5.00"
        self.assertEqual([problem.split('"')[3] for problem in manager.not_typed(bad, goal)], ["Bill: <50.00>", "Number of people: <4>"])
        self.assertEqual(manager.not_typed(good, goal), [])
        self.assertEqual(manager.not_typed(["Name: <Sam>", "Hi Sam", "Bill: $50.00"], goal), [])
        model = FakeModel(written_steps(goal=goal), written_screen(*bad), written_screen(*good))
        steps, problems = manager.draft_steps(model.ask, "x", {})
        self.assertEqual((steps[0]["checks"][0]["typed"], problems), (["Sam", "50", "4"], []))

    def test_questions_from_the_example_are_sent_back(self) -> None:
        bad, good = ("Word: <abc>", "Weak", "add, show, or quit? <quit>", "Bye"), ("Word: <abc>", "Weak", "Word: <quit>", "Bye")
        model = FakeModel(written_steps(goal="Write main()."), written_screen(*bad), written_screen(*good))
        steps, problems = manager.draft_steps(model.ask, "x", {})
        self.assertTrue(steps[0]["goal"].endswith("\n".join(good)))
        self.assertIn('"add, show, or quit?" is from the example', model.asked[2]["messages"][-1]["content"])
        self.assertEqual(manager.copied(list(bad), "The person can add, show, or quit."), [])

    def test_a_sample_that_stops_too_early_is_sent_back(self) -> None:
        bad, good = ("Word: <>", "Type a word.", "Word: <abc>"), ("Word: <>", "Type a word.", "Word: <abc>", "Weak", "Word: <quit>")
        model = FakeModel(written_steps(goal="Write main()."), written_screen(*bad), written_screen(*good))
        steps, problems = manager.draft_steps(model.ask, "x", {})
        self.assertTrue(steps[0]["goal"].endswith("\n".join(good)))
        self.assertIn("stops right after someone types abc", model.asked[2]["messages"][-1]["content"])
        for last in ("Choose: <5>", "Again? <No>", "Press Enter to close <>", "Bye"):
            self.assertEqual(manager.unfinished([*bad, last]), [])

    def test_the_sample_is_based_on_the_exact_words_of_finished_parts(self) -> None:
        model = FakeModel(written_screen("Word: <abc>", "Add a number"))
        advice = {"title": "Advice", "agent": "builder", "files": ["a.py"], "goal": "Write advice(word).\n\nThe person this is for also said: be kind", "checks": [{"call": "advice('abc')", "gives": "['Add a number']"}]}
        manager.with_checks(model.ask, advice | {"goal": "Write main().", "checks": []}, [advice], {}, 1)
        self.assertIn("- Write advice(word).\n  advice('abc') gives ['Add a number']", model.asked[0]["messages"][1]["content"])

    def test_changing_one_step_leaves_the_others_alone(self) -> None:
        steps = json.dumps({"steps": [{"title": "Add", "kind": "new", "files": ["calc.py"], "goal": "Write add."}, {"title": "Menu", "kind": "new", "files": ["menu.py"], "goal": "Write main()."}]})
        engine = self.open(PLAN, steps, written_calls(("add(2, 3)", "5")), written_screen("First: <2>", "Total: 5"), written_screen("Name: <Sam>", "Hi Sam", "First: <2>", "Total: 5"))
        engine.start_project("Calc")
        engine.brainstorm("calc", "a calculator")
        engine.approve_plan("calc")
        first, _ = engine.draft("calc")
        second, problems = engine.change_step("calc", first, 2, "ask for my name first")
        self.assertEqual((second[0], problems), (first[0], []))
        self.assertEqual([check["prints"] for check in second[1]["checks"]], ["Hi Sam", "Total: 5"])
        self.assertRegex(second[1]["goal"], r"^Write main\(\)\.\n\nThe person this is for also said: ask for my name first\n\nThis is how it looks[^<]*< and >\.\nName: <Sam>")
        _, about, last, change = [message["content"] for message in self.model.asked[-1]["messages"]]
        self.assertIn("- Write add.", about)  # How the finished parts work, so the sample can show it.
        self.assertEqual(json.loads(last), {"screen": ["First: <2>", "Total: 5"]})  # It changes its last sample instead of starting over.
        self.assertIn("ask for my name first", change)

    def test_drafted_steps_wait_for_the_player_even_after_closing(self) -> None:
        goals = json.dumps({"steps": [{"title": goal, "kind": "new", "files": ["calc.py"], "goal": goal} for goal in ("Write add(a, b).", "Write more(a).")]})
        engine = self.open(PLAN, goals, written_calls(("add(2, 3)", "5")), written_calls(("more(1)", "2")), written_calls(("add(2, 3)", "6")))
        engine.start_project("Calc")
        engine.brainstorm("calc", "a calculator")
        engine.approve_plan("calc")
        steps, problems = engine.draft("calc", "keep it short")
        self.assertEqual(self.open().project("calc")["draft"], {"request": "keep it short", "steps": steps, "problems": problems})
        steps, _ = engine.change_step("calc", steps, 1, "one more than that")
        self.assertEqual(engine.project("calc")["draft"], {"request": "keep it short", "steps": steps, "problems": []})
        engine.drop_step("calc", 2)
        self.assertEqual(engine.project("calc")["draft"]["steps"], steps[:1])
        for number in (0, 1, 2):  # The last step can't be left out.
            with self.assertRaises(Refused):
                engine.drop_step("calc", number)
        engine.approve_steps("calc", steps[:1])
        self.assertIsNone(engine.project("calc")["draft"])

    def test_the_player_can_write_the_checks_or_the_sample(self) -> None:
        engine = self.ready()
        asks = MAIN | {"goal": f"Add main().\n\n{manager.SCREEN}\n<2>\n<3>\nTotal: 6", "checks": [{"typed": ["2", "3"], "prints": "Total: 6", "after": "3"}]}
        engine.offer("calc", "", [ADD, asks], [])
        steps, problems = engine.rewrite_step("calc", 1, "add(2, 3) gives 5\n\n add('a gives ', 'b') gives 'a gives b'\n")
        self.assertEqual((steps[0]["checks"], problems), ([{"call": "add(2, 3)", "gives": "5"}, {"call": "add('a gives ', 'b')", "gives": "'a gives b'"}], []))
        steps, _ = engine.rewrite_step("calc", 2, "First: <>\nType a number.\nFirst: <2>\nSecond: <3>\n\nTotal: 5")
        self.assertEqual(steps[1]["goal"], f"Add main().\n\n{manager.SCREEN}\nFirst: <>\nType a number.\nFirst: <2>\nSecond: <3>\nTotal: 5")
        self.assertEqual([(check["typed"], check["prints"], check["after"]) for check in steps[1]["checks"]], [(["", "2", "3"], "Type a number.", ""), (["", "2", "3"], "Total: 5", "3")])
        steps, _ = engine.rewrite_step("calc", 2, "[the computer picks: 3]\nYour guess: <3>\nRight!")
        self.assertEqual((steps[1]["goal"].splitlines()[3], steps[1]["checks"][0]["picks"]), ("(The computer picks 3.)", ["3"]))
        for number, text, problem in ((1, "add(2, 3) = 5", "such as: add(2, 3) gives 5"), (1, "", "no checks"), (1, "add(2, 3) gives five", "not a Python value"), (2, "First: <2>", "no checks"), (3, "add(2, 3) gives 5", "no such step")):
            with self.subTest(text), self.assertRaisesRegex(Refused, re.escape(problem)):
                engine.rewrite_step("calc", number, text)
        self.assertEqual(engine.project("calc")["draft"]["steps"], steps)
        self.assertEqual(self.model.asked, [])

    def test_the_player_can_change_their_mind(self) -> None:
        engine = self.ready(answer(GOOD), written_calls(("add(None, 1)", "1")))
        engine.work("calc")
        engine.checks_for(1, "None must count as 0")
        engine.update("projects", "calc", draft={"request": "", "steps": [ADD], "problems": []})
        engine.forget("calc")
        self.assertEqual((engine.project("calc")["draft"], engine.task(1)["draft"], engine.task(1)["state"]), (None, None, "needs you"))

    def test_checks_for_a_change_are_written_with_the_code_in_view(self) -> None:
        model = FakeModel(written_steps(), written_calls(("add(2, 3)", "5")))
        manager.draft_steps(model.ask, "x", {"calc.py": GOOD, "other.py": "x = 1\n"})
        request = model.asked[1]["messages"][-1]["content"]
        self.assertIn(GOOD, request)
        self.assertNotIn("other.py", request)

    def test_files_that_would_hide_a_part_of_python_are_renamed(self) -> None:
        engine = self.open(PLAN, written_steps(files=["math.py"], goal="Write add in math.py."), written_calls(("add(2, 3)", "5")))
        engine.start_project("Calc")
        engine.brainstorm("calc", "a calculator")
        engine.approve_plan("calc")
        drafted, problems = engine.draft("calc")
        self.assertEqual((drafted[0]["files"], drafted[0]["goal"], problems), (["my_math.py"], "Write add in my_math.py.", []))
        self.assertIn("math.py would hide a part of Python", self.heard[-2]["text"])

    def test_small_slips_in_checks_are_repaired(self) -> None:
        calls = [{"call": "greet('Sam')", "gives": "Hi Sam"}, {"call": "ok(1)", "gives": "true"}, {"call": "save(1)", "gives": "null"}, {"call": "ok('')", "gives": "None"}]
        self.assertEqual(manager.tidy_calls(calls), [{"call": "greet('Sam')", "gives": "'Hi Sam'"}, {"call": "ok(1)", "gives": "True"}, {"call": "save(1); ok('')", "gives": "None"}])
        self.assertEqual(manager.tidy_calls([{"call": "add(1, 1); add(2, 2)", "gives": "2; 4"}, {"call": "save('a', 1); load('a')", "gives": "1"}]),
                         [{"call": "add(1, 1)", "gives": "2"}, {"call": "add(2, 2)", "gives": "4"}, {"call": "save('a', 1); load('a')", "gives": "1"}])
        self.assertEqual(manager.tidy_calls([{"call": "swap('a;b')", "gives": "'b;a'"}]), [{"call": "swap('a;b')", "gives": "'b;a'"}])

    def test_broken_answers_are_told_apart_from_plain_words(self) -> None:
        for text in ("Hi Sam", "[D] Buy milk", "don't stop", "(none)", "$5.00"):
            self.assertEqual(ast.literal_eval(manager.literal(text)), text)
        self.assertEqual(manager.literal('{"ok": true, "left": [null, 1]}'), "{'ok': True, 'left': [None, 1]}")
        for text in ('{"tip": 3.75}"}, {', "['Buy milk', 'Get", "[1, 2", '"Hi'):
            self.assertIn("not a Python value", manager.check_problem({"call": "f(1)", "gives": manager.literal(text)}))

    def test_one_bad_check_does_not_waste_a_good_step(self) -> None:
        def draft(*gives: str) -> tuple[list[dict], list[str]]:
            return manager.draft_steps(FakeModel(written_steps(), *[written_calls(*[("add(2, 3)", give) for give in gives])] * 3).ask, "x", {})
        good, bad = draft("5", "[5"), draft("[5")
        self.assertEqual(([check["gives"] for check in good[0][0]["checks"]], good[1]), (["5"], []))
        self.assertIn("no checks", bad[1][0])


class Building(EngineCase):
    def test_code_never_runs_without_permission(self) -> None:
        engine = self.open(PLAN)
        engine.start_project("Calc")
        engine.brainstorm("calc", "a calculator")
        engine.approve_plan("calc")
        engine.approve_steps("calc", [ADD])
        with mock.patch("engine.core.run_checks") as run, self.assertRaises(Refused):
            engine.work("calc")
        run.assert_not_called()

    def test_finished_work_waits_for_the_player(self) -> None:
        engine = self.ready(answer(GOOD, "I added the `add` function."))
        task = engine.work("calc")
        self.assertEqual((task["state"], task["report"]["verdict"], task["report"]["false_claims"]), ("needs you", "passed", []))
        self.assertIn("+def add(a, b):", task["report"]["difference"])
        self.assertEqual(engine.code("calc").files(), {})
        engine.accept(1)
        self.assertEqual(engine.code("calc").files(), {"calc.py": GOOD})
        self.assertEqual(self.states(), ["waiting", "working", "in review", "needs you", "done"])
        self.assertEqual(engine.code("calc").git("log", "-1", "--format=%an|%s"), "Builder (AI, test-model)|Add two numbers")
        self.assertIsNone(engine.work("calc"))

    def test_failed_work_goes_back_with_the_real_error(self) -> None:
        engine = self.ready(answer(BAD, "All tests pass."), answer(GOOD))
        task = engine.work("calc")
        self.assertEqual((task["report"]["verdict"], task["report"]["fixes"], task["tries"]), ("passed", 1, 2))
        self.assertEqual(self.states(), ["waiting", "working", "in review", "fixing", "in review", "needs you"])
        self.assertEqual([row["text"] for row in engine.answers(1)], [answer(BAD, "All tests pass."), answer(GOOD)])
        self.assertRegex(self.model.asked[1]["messages"][-1]["content"], r"(?s)add\(2, 3\) gave -1, but it should give 5\..*contents of calc\.py and no other file")

    def test_the_agent_stops_after_three_fixes(self) -> None:
        engine = self.ready(*[answer(BAD)] * 4)
        task = engine.work("calc")
        self.assertEqual((task["state"], task["tries"], self.model.replies), ("stopped", 4, []))
        self.assertEqual([asked["temperature"] for asked in self.model.asked], [0.2, 0.2, 0.8, 0.8])
        self.assertEqual(task["report"]["suspects"], [1])
        self.assertEqual(engine.code("calc").files(), {})
        with self.assertRaises(Refused):
            engine.work("calc")
        with self.assertRaises(Refused):
            engine.accept(1)

    def test_more_than_one_answer_before_the_first_fix(self) -> None:
        engine = self.ready(answer(BAD), answer(GOOD))
        engine.drafts = 3
        task = engine.work("calc")
        self.assertEqual((task["report"]["verdict"], task["report"]["fixes"], task["tries"]), ("passed", 0, 2))
        self.assertEqual(self.model.asked[0]["messages"], self.model.asked[1]["messages"])
        self.assertEqual([asked["temperature"] for asked in self.model.asked], [0.2, 0.6])

    def test_fixes_start_from_the_best_answer(self) -> None:
        worst, half = BAD.replace("a - b", "7"), BAD
        engine = self.ready(answer(worst), answer(half), answer(worst), *[answer(worst)] * 3)
        engine.drafts = 3
        task = engine.work("calc")
        fix = self.model.asked[3]["messages"]
        self.assertIn(answer(half), [message["content"] for message in fix])
        self.assertIn("add(2, 3) gave -1", fix[-1]["content"])
        self.assertNotIn("gave 7", fix[-1]["content"])
        self.assertEqual((task["state"], task["tries"], task["result"]), ("stopped", 6, {"calc.py": half}))

    def helped(self, *replies: str | Exception, has: list[str] = ["other-model"]) -> dict:
        """The first model gets stuck. Then the second one gives these answers."""
        engine = self.ready(*[answer(BAD)] * 4, *replies)
        engine.second = "other-model"
        with mock.patch.object(ollama, "installed", return_value=has):
            return engine.work("calc")

    def test_a_second_model_starts_over(self) -> None:
        task = self.helped(answer(MORE), answer(GOOD))
        self.assertEqual((task["state"], task["model"], task["tries"], task["result"]), ("needs you", "other-model", 6, {"calc.py": GOOD}))
        self.assertEqual([asked["model"] for asked in self.model.asked], ["test-model"] * 4 + ["other-model"] * 2)
        # It gets the same question as the first model did, and nothing that one wrote.
        self.assertEqual(self.model.asked[4]["messages"], self.model.asked[0]["messages"])
        self.assertIn(answer(MORE), [message["content"] for message in self.model.asked[5]["messages"]])

    def test_two_models_can_be_stuck(self) -> None:
        task = self.helped(*[answer(MORE)] * 3)
        self.assertEqual((task["state"], task["tries"], self.model.replies), ("stopped", 7, []))
        self.assertIn("Two models are stuck.", [event["text"] for event in self.heard][-1])

    def test_without_the_second_model_a_step_stops_as_before(self) -> None:
        task = self.helped(has=[])
        self.assertEqual((task["state"], task["model"], task["tries"]), ("stopped", "test-model", 4))
        self.assertIn("Stopped after 3 fixes.", self.heard[-1]["text"])

    def test_a_second_model_that_cannot_run_changes_nothing(self) -> None:
        task = self.helped(ModelError("Ollama could not do that: not enough memory"))
        self.assertEqual((task["state"], task["model"], task["tries"], task["result"]), ("stopped", "test-model", 4, {"calc.py": BAD}))
        self.assertIn("other-model could not help. Ollama could not do that: not enough memory", [event["text"] for event in self.heard])

    def test_every_wrong_answer_is_kept_outside_git(self) -> None:
        engine = self.ready(answer(BAD), answer(GOOD))
        engine.work("calc")
        root = engine.code("calc").root
        [failure] = [json.loads(line) for line in (root / "failures.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual((failure["title"], failure["model"], failure["try"], failure["files"]), (ADD["title"], engine.model, 1, {}))
        self.assertEqual((failure["answer"], failure["checks"]), (answer(BAD), engine.task(1)["checks"]))
        self.assertIn("add", failure["problems"][0])
        engine.accept(1)
        self.assertEqual(engine.code("calc").git("ls-files").split(), [".gitignore", "calc.py"])
        self.assertEqual(engine.code("calc").git("status", "--porcelain"), "")

    def test_a_stuck_task_keeps_its_best_version(self) -> None:
        wrong = ADD | {"checks": [*ADD["checks"], {"call": "add(1, 1)", "gives": "3"}]}
        engine = self.ready(answer(BAD), answer(GOOD), answer(BAD), answer(BAD + "\n"), steps=[wrong])
        task = engine.work("calc")
        self.assertEqual((task["state"], task["result"], task["report"]["suspects"]), ("stopped", {"calc.py": GOOD}, [3]))
        engine.drop_check(1, 2)
        self.assertEqual(engine.task(1)["report"]["verdict"], "passed")

    def test_a_program_check_that_always_fails_is_pointed_out(self) -> None:
        engine = self.ready("No code here.", *[answer(PROGRAM.replace("Total", word)) for word in ("Sum", "Total sum", "Answer")], steps=[ADD | {"checks": [*ADD["checks"], *MAIN["checks"]]}])
        self.assertEqual(engine.work("calc")["report"]["suspects"], [3])

    def test_a_game_only_has_to_work_until_the_player_wants_a_change(self) -> None:
        code = "import random\nsecret = random.randint(1, 9)\nprint('Right!' if int(input('Guess: ')) == secret else 'Wrong!')\n"
        play = MAIN | {"agent": "builder", "goal": f"Write main().\n\n{manager.SCREEN}\n(The computer picks 4.)\nGuess: <4>\nWrong!", "checks": [{"typed": ["4"], "prints": "", "picks": ["4"]}]}
        engine = self.ready(answer(code), written_screen("(The computer picks 4.)", "Guess: <4>", "Right! It was 4."), steps=[play])
        report = engine.work("calc")["report"]
        self.assertEqual((report["verdict"], report["checks"][0]["screen"]), ("passed", "(The computer picks 4.)\nGuess: <4>\nRight!"))
        # The Manager starts from what the real program shows, and that shows what the computer picks.
        checks = engine.checks_for(1, "It should say the number")
        self.assertEqual(json.loads(self.model.asked[-1]["messages"][2]["content"])["screen"], ["(The computer picks 4.)", "Guess: <4>", "Right!"])
        self.assertEqual([(check["prints"], check["picks"]) for check in checks], [("Right! It was 4.", ["4"])])

    def test_a_game_that_crashes_is_not_the_mistake_of_its_check(self) -> None:
        engine = self.ready(*[answer(f"print({number} / 0)\n") for number in range(4)], steps=[MAIN | {"agent": "builder", "checks": [{"typed": [], "prints": "", "picks": []}]}])
        task = engine.work("calc")
        self.assertEqual((task["state"], task["report"]["suspects"]), ("stopped", []))
        self.assertIn("ZeroDivisionError", task["report"]["problems"][0])

    def test_agents_see_the_code_they_import_from(self) -> None:
        engine = self.ready(answer(GOOD), steps=[ADD, MAIN | {"files": ["app.py"]}])
        engine.accept(engine.work("calc")["id"])
        self.model.replies = [answer("from calc import add\n\nprint('Total:', add(int(input()), int(input())))\n", file="app.py")]
        self.assertEqual(engine.work("calc")["report"]["verdict"], "passed")
        self.assertIn(f"FILE: calc.py\n```python\n{GOOD}```", self.model.asked[-1]["messages"][1]["content"])

    def test_a_stuck_task_can_be_made_smaller(self) -> None:
        engine = self.ready(*[answer(BAD)] * 4)
        engine.work("calc")
        engine.smaller(1)
        kept, rest = engine.tasks("calc")
        self.assertEqual((kept["state"], [check["call"] for check in kept["checks"]]), ("needs you", ["add(0, 0)"]))
        self.assertEqual((rest["agent"], [check["call"] for check in rest["checks"]]), ("fixer", ["add(2, 3)"]))
        engine.accept(1)
        self.model.replies = [answer(GOOD)]
        self.assertEqual(engine.work("calc")["report"]["verdict"], "passed")

    def test_a_task_where_nothing_works_is_split_in_two(self) -> None:
        engine = self.ready(*["I can't do that."] * 4)
        engine.work("calc")
        engine.smaller(1)
        self.assertEqual([(task["state"], len(task["checks"])) for task in engine.tasks("calc")], [("waiting", 1), ("waiting", 1)])
        self.model.replies = ["no"] * 4
        engine.work("calc")
        with self.assertRaises(Refused):
            engine.smaller(1)

    def test_the_player_can_remove_a_wrong_check(self) -> None:
        wrong = ADD | {"checks": [{"call": "add(2, 3)", "gives": "6"}, {"call": "add(0, 0)", "gives": "0"}]}
        engine = self.ready(*[answer(GOOD)] * 4, steps=[wrong])
        engine.work("calc")
        engine.drop_check(1, 0)
        self.assertEqual((engine.task(1)["state"], engine.task(1)["report"]["verdict"]), ("needs you", "passed"))
        self.assertIn("add(2, 3) gives 6", self.heard[-1]["text"])

    def test_removing_a_wrong_line_takes_it_out_of_the_sample_screen(self) -> None:
        steps, _ = manager.draft_steps(FakeModel(written_steps(goal="Write main()."), written_screen("First: <2>", "Second: <3>", "Total: 6", "Total: 5")).ask, "x", {})
        engine = self.ready(*[answer(PROGRAM)] * 4, steps=steps)
        self.assertEqual(engine.work("calc")["report"]["suspects"], [1])
        engine.drop_check(1, 0)
        self.assertEqual((engine.task(1)["state"], engine.task(1)["report"]["verdict"]), ("needs you", "passed"))
        self.assertTrue(engine.task(1)["goal"].endswith("First: <2>\nSecond: <3>\nTotal: 5"))

    def test_the_player_decides_when_a_step_changes_what_worked_before(self) -> None:
        engine = self.ready(answer(GOOD), steps=[ADD, ADD | {"title": "Add one more", "checks": [{"call": "add(2, 3)", "gives": "6"}]}])
        engine.accept(engine.work("calc")["id"])
        self.model.replies = [answer(MORE)]
        task = engine.work("calc")
        self.assertEqual((task["state"], task["report"]["asks"], task["tries"], self.model.replies), ("stopped", True, 1, []))
        [failure] = (engine.code("calc").root / "failures.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual([json.loads(failure)[key] for key in ("asks", "answer")], [True, answer(MORE)])
        self.assertEqual([(row["was"], row["now"]) for row in task["report"]["checks"]], [(None, None), ("add(2, 3) gives 5", "add(2, 3) gives 6"), ("add(0, 0) gives 0", "add(0, 0) gives 1")])
        engine.replace(2)
        task = engine.task(2)
        self.assertEqual((task["state"], task["report"]["verdict"], [row["replaced"] for row in task["report"]["checks"]]), ("needs you", "passed", [None, 2, 2]))
        self.assertEqual(self.heard[-1]["text"], "You said the new way is right. This step replaces: add(2, 3) gives 5; add(0, 0) gives 0")
        with self.assertRaises(Refused):
            engine.replace(2)
        engine.accept(2)
        self.assertEqual((engine.task(2)["state"], engine.code("calc").files()), ("done", {"calc.py": MORE}))

    def test_a_replaced_check_counts_again_after_an_undo(self) -> None:
        engine = self.ready(answer(GOOD), steps=[ADD, ADD | {"checks": [{"call": "add(2, 3)", "gives": "6"}]}])
        engine.accept(engine.work("calc")["id"])
        self.model.replies = [answer(MORE)]
        engine.work("calc")
        engine.replace(2)
        engine.accept(2)
        later = ADD | {"checks": [{"call": "add(1, 1)", "gives": "3"}]}
        engine.approve_steps("calc", [later])
        self.assertEqual((engine.work("calc")["report"]["verdict"], [row["replaced"] for row in engine.task(3)["report"]["checks"]]), ("passed", [None, 2, 2, None]))
        engine.skip(3)
        engine.undo("calc")
        self.model.replies = [answer(MORE)]
        engine.approve_steps("calc", [later])
        task = engine.work("calc")
        self.assertEqual((task["report"]["asks"], [bool(row["problem"]) for row in task["report"]["checks"]]), (True, [False, True, True]))

    def test_keeping_the_old_way_starts_over_from_the_old_code(self) -> None:
        engine = self.ready(answer(GOOD), steps=[ADD, ADD | {"title": "Double it", "checks": [{"call": "double(2)", "gives": "4"}]}])
        engine.accept(engine.work("calc")["id"])
        double = "\n\ndef double(a):\n    return add(a, a)\n"
        seven, eight, other = (answer(GOOD.replace("a + b", slip) + double) for slip in ("a + b or 7", "a + b or 8", "a + min(a, b)"))
        self.model.replies = [seven, KeyboardInterrupt(), eight, other, answer(GOOD + double)]
        self.assertFalse(engine.work("calc")["report"]["again"])
        engine.again(2)
        self.assertEqual(self.heard[-1]["text"], "You said the old way is right.")
        with self.assertRaises(KeyboardInterrupt):
            engine.work("calc")
        # First the same thing is different again, then something else.
        for changed, again in (("add(0, 0) gives 0", True), ("add(2, 3) gives 5", False)):
            report, request = engine.work("calc")["report"], self.model.asked[-1]["messages"][-1]["content"]
            self.assertIn("- double(2) gives 4\n- add(0, 0) gives 0\n", request)
            self.assertIn(f"```python\n{GOOD}```", request)
            self.assertEqual((report["asks"], report["again"], [row["name"] for row in report["checks"] if row["problem"]]), (True, again, [changed]))
            engine.again(2)
        self.assertEqual(engine.work("calc")["state"], "needs you")

    def test_an_agent_is_not_told_that_a_change_is_a_mistake(self) -> None:
        engine = self.ready(answer(GOOD), steps=[ADD, ADD | {"checks": [{"call": "add(2, 3)", "gives": "6"}]}])
        engine.accept(engine.work("calc")["id"])
        self.model.replies = [answer(MORE.replace("1", "2")), answer(MORE)]
        task = engine.work("calc")
        self.assertEqual((task["state"], task["tries"], task["report"]["asks"]), ("stopped", 2, True))
        self.assertEqual(re.findall(r"add\(.*", self.model.asked[-1]["messages"][-1]["content"]), ["add(2, 3) gave 7, but it should give 6."])

    def test_only_a_finished_answer_can_change_what_worked_before(self) -> None:
        engine = self.ready(answer(GOOD))
        engine.accept(engine.work("calc")["id"])
        engine.queue("calc", **ADD | {"checks": []})
        self.model.replies = [Reply(answer(MORE), cut_off=True), answer(MORE)]
        task = engine.work("calc")
        self.assertEqual((task["state"], task["tries"], task["report"]["asks"]), ("stopped", 2, True))
        engine.replace(2)
        report = engine.task(2)["report"]
        self.assertEqual((engine.task(2)["state"], report["verdict"], report["untested"]), ("needs you", "not tested", ["calc.py: add"]))
        engine.accept(2)
        engine.queue("calc", **ADD | {"checks": [{"call": "add(1, 1)", "gives": "3"}]})
        report = engine.work("calc")["report"]
        self.assertEqual((engine.task(2)["state"], report["verdict"], [row["replaced"] for row in report["checks"]]), ("kept", "passed", [None, 2, 2]))

    def test_the_player_can_retire_a_check_from_an_earlier_step(self) -> None:
        engine = self.ready(answer(GOOD), steps=[ADD, ADD | {"checks": [{"call": "add(2, 3)", "gives": "6"}, {"call": "add(1, 1)", "gives": "9"}]}])
        engine.accept(engine.work("calc")["id"])
        self.model.replies = [answer(MORE)] * 4
        report = engine.work("calc")["report"]
        self.assertEqual(([(row["name"], bool(row["problem"])) for row in report["checks"]], report["asks"]),
                         ([("add(2, 3) gives 6", False), ("add(1, 1) gives 9", True), ("add(2, 3) gives 5", True), ("add(0, 0) gives 0", True)], False))
        with self.assertRaises(Refused):
            engine.replace(2)
        engine.drop_check(2, 2)
        engine.drop_check(2, 3)
        self.assertEqual((engine.task(2)["state"], [check["replaced_by"] for check in engine.task(1)["checks"]]), ("stopped", [2, 2]))
        engine.drop_check(2, 1)
        self.assertEqual(engine.task(2)["state"], "needs you")
        with self.assertRaises(Refused):
            engine.drop_check(2, 0)
        engine.accept(2)
        self.assertEqual(engine.task(2)["state"], "done")

    def test_another_try_carries_on_from_the_last_version(self) -> None:
        engine = self.ready(*[answer(BAD)] * 4, answer(GOOD))
        engine.work("calc")
        engine.again(1)
        self.assertEqual(engine.work("calc")["report"]["verdict"], "passed")
        request = self.model.asked[-1]["messages"][1]["content"]
        self.assertIn(BAD, request)
        self.assertIn("add(2, 3) gave -1", request)

    def test_claims_that_do_not_match_the_change_are_flagged(self) -> None:
        engine = self.ready(answer(GOOD, "I added `add` and updated the `subtract()` function in history.py."))
        self.assertEqual(engine.work("calc")["report"]["false_claims"], ["subtract", "history.py"])

    def test_saying_it_is_done_without_code_is_a_failure(self) -> None:
        engine = self.ready(*["I have added the add function and all checks pass!"] * 2, answer(GOOD))
        self.assertEqual(engine.work("calc")["report"]["fixes"], 2)
        self.assertIn("could not find any code", self.model.asked[2]["messages"][-1]["content"])
        self.assertNotIn("same code as before", self.model.asked[2]["messages"][-1]["content"])

    def test_an_answer_that_was_cut_off_is_never_accepted(self) -> None:
        engine = self.ready(Reply(answer(GOOD), cut_off=True), answer(GOOD))
        self.assertEqual(engine.work("calc")["report"]["fixes"], 1)
        self.assertEqual(self.model.asked[0]["longest"], 1200)

    def test_work_without_checks_says_not_tested(self) -> None:
        engine = self.ready(answer(GOOD))
        engine.accept(engine.work("calc")["id"])
        self.model.replies = [answer(GOOD + "\n\ndef double(a):\n    return a * 2\n")]
        engine.queue("calc", **MAIN | {"checks": []})
        task = engine.work("calc")
        self.assertEqual((task["report"]["verdict"], task["report"]["untested"]), ("not tested", ["calc.py: double"]))
        engine.accept(2)
        self.assertEqual(engine.task(2)["state"], "kept")

    def test_later_work_cannot_break_earlier_work(self) -> None:
        engine = self.ready(answer(GOOD), steps=[ADD, MAIN])
        engine.accept(engine.work("calc")["id"])
        self.model.replies = [answer(PROGRAM.replace("a + b", "a + b + 0 // a")), answer(PROGRAM)]
        task = engine.work("calc")
        self.assertEqual((task["report"]["verdict"], task["report"]["fixes"]), ("passed", 1))
        self.assertRegex(self.model.asked[2]["messages"][-1]["content"], r"(?s)This worked before and is broken now\. .*ZeroDivisionError")

    def test_nobody_is_blamed_for_a_check_that_failed_before(self) -> None:
        engine = self.ready(answer(GOOD), steps=[ADD, MAIN])
        engine.accept(engine.work("calc")["id"])
        by_hand = GOOD.replace("a + b", "a + b or 7")
        (engine.code("calc").root / "calc.py").write_text(by_hand, encoding="utf-8", newline="\n")
        self.model.replies = [answer(PROGRAM.replace(GOOD, by_hand))]
        report = engine.work("calc")["report"]
        self.assertEqual((report["verdict"], report["fixes"]), ("passed", 0))
        self.assertEqual([(row["name"], row["problem"], row["outdated"]) for row in report["checks"][1:]], [("add(2, 3) gives 5", None, False), ("add(0, 0) gives 0", None, True)])
        with redirect_stdout(io.StringIO()) as screen:
            terminal.show_report(engine.task(2))
        self.assertIn("left out: add(0, 0) gives 0  (from an earlier step, and it failed before this change too)", screen.getvalue())
        self.assertIn("pass 1 more from earlier steps", screen.getvalue())

    def test_parts_an_agent_leaves_out_are_kept(self) -> None:
        engine = self.ready(answer(GOOD), answer("def double(a):\n    return add(a, a)\n"), steps=[ADD, ADD | {"checks": [{"call": "double(2)", "gives": "4"}]}])
        engine.accept(engine.work("calc")["id"])
        task = engine.work("calc")
        self.assertEqual((task["report"]["verdict"], task["report"]["fixes"], task["report"]["kept"]), ("passed", 0, ["calc.py: add"]))
        self.assertEqual(task["result"]["calc.py"], GOOD + "\n\ndef double(a):\n    return add(a, a)\n")

    def test_kept_parts_go_back_where_they_were(self) -> None:
        old = "import json\n\nLIMIT = 3\n\n\n# Says hello.\ndef hi(name):\n    return name\n\n\ndef main():\n    print(hi('a'))\n\n\nif __name__ == \"__main__\":\n    main()\n"
        new = "import random\n\n\ndef main():\n    print(hi('b'))\n\n\ndef bye(name):\n    return name\n"
        merged, kept = keep_rest(old, new)
        self.assertEqual(merged, "import random\n" + old.replace("hi('a'))\n", "hi('b'))\n\n\ndef bye(name):\n    return name\n"))
        self.assertEqual(kept, ["import json", "LIMIT", "hi", "__main__"])
        self.assertEqual(keep_rest(old, old.replace("LIMIT = 3", "LIMIT = 4")), (old.replace("LIMIT = 3", "LIMIT = 4"), []))
        self.assertEqual(keep_rest('"""A game."""\nX = 1\n', "import random\n")[0], '"""A game."""\nimport random\nX = 1\n')
        self.assertEqual(keep_rest(old, "def broken(:\n"), ("def broken(:\n", []))

    def test_what_the_wish_renames_or_removes_is_not_put_back(self) -> None:
        prices = "TAX = 0.07\n\n\ndef final_price(price):\n    return price * (1 + TAX)\n"
        for wish, old, kept in (
            ("In `pricing.py`, rename `final_price` to `price_with_tax`.", prices, ["TAX"]), ("Rename the function final_price.", prices, ["TAX"]),
            ("Remove the old function final_price(price).", prices, ["TAX"]), ("Use the new name.", prices, ["TAX", "final_price"]),
            ("Rename `final` to `last`.", prices, ["TAX", "final_price"]), ("Remove the word final_price from the screen.", prices, ["TAX", "final_price"]),
            ("Rename `final_price` to `price_with_tax`.", "from pricing import final_price\n", []), ("Use the new name.", "from pricing import final_price\n", ["from pricing import final_price"]),
        ):
            self.assertEqual(keep_rest(old, "def price_with_tax(price):\n    return price\n", "pricing.py", wish)[1], kept, wish)

    def test_work_that_is_already_done_costs_nothing(self) -> None:
        engine = self.ready(steps=[ADD])
        (engine.code("calc").root / "calc.py").write_text(GOOD, encoding="utf-8")
        task = engine.work("calc")
        self.assertEqual((task["report"]["verdict"], self.model.asked), ("passed", []))
        engine.accept(1)
        self.assertEqual(engine.task(1)["state"], "done")

    def test_only_one_agent_works_at_a_time(self) -> None:
        engine = self.ready(answer(BAD), answer(GOOD), answer(PROGRAM), steps=[ADD, MAIN])
        seen = []

        def watch(event: dict) -> None:
            seen.append(sum(state in BUSY for state in engine.agents("calc").values()))
            if event["state"] == "working":
                for blocked in (lambda: engine.work("calc"), lambda: engine.brainstorm("calc", "more")):
                    with self.assertRaises(Refused):
                        blocked()
        engine.listen = watch
        engine.accept(engine.work("calc")["id"])
        engine.accept(engine.work("calc")["id"])
        self.assertEqual(max(seen), 1)
        self.assertEqual(set(engine.agents("calc").values()), {"idle"})

    def test_agents_belong_to_the_project_that_is_open(self) -> None:
        engine = self.ready()
        engine.start_project("Other")
        self.assertEqual((engine.agents("calc")["builder"], engine.agents("other")["builder"]), ("waiting", "idle"))
        self.assertEqual([event["text"] for event in engine.history("other")], ["Started the project Other."])
        self.assertEqual([event["text"] for event in engine.history("calc", 2)], ["Allowed this project to run code.", "Waiting to start: Add two numbers"])

    def test_a_model_that_stops_answering_leaves_the_task_waiting(self) -> None:
        engine = self.ready(ModelError("Ollama is not answering."))
        with self.assertRaises(ModelError):
            engine.work("calc")
        self.assertEqual(engine.task(1)["state"], "waiting")

    def test_closing_in_the_middle_loses_no_work(self) -> None:
        engine = self.ready(answer(GOOD), KeyboardInterrupt())
        engine.work("calc")
        engine.reject(1, "put b first")
        with self.assertRaises(KeyboardInterrupt):
            engine.work("calc")
        self.assertEqual((engine.task(1)["state"], engine.task(1)["result"]), ("waiting", {"calc.py": GOOD}))
        engine.update("tasks", 1, state="working")
        self.assertEqual(self.open().task(1)["state"], "waiting")

    def test_feedback_from_the_player_reaches_the_agent(self) -> None:
        engine = self.ready(answer(GOOD), answer(GOOD.replace("a + b", "b + a")))
        engine.work("calc")
        engine.reject(1, "put b first")
        task = engine.work("calc")
        for words in ("put b first", GOOD):
            self.assertIn(words, self.model.asked[1]["messages"][1]["content"])
        self.assertEqual(task["result"], {"calc.py": GOOD.replace("a + b", "b + a")})
        engine.reject(1)
        self.assertEqual((engine.task(1)["state"], engine.code("calc").files()), ("rejected", {}))


    def test_the_manager_reads_the_code_before_planning_a_change(self) -> None:
        engine = self.ready(answer(GOOD))
        engine.accept(engine.work("calc")["id"])
        for extra, seen in (("", True), ("# note\n" * 1000, False)):
            (engine.code("calc").root / "calc.py").write_text(GOOD + extra, encoding="utf-8")
            self.model.replies = ["{}", "{}"]
            self.assertTrue(engine.draft("calc", "add subtract")[1])
            request = self.model.asked[-2]["messages"][1]["content"]
            self.assertEqual(("return a + b" in request, "add subtract" in request), (seen, True))


    def test_an_agent_gets_the_line_that_imports_finished_parts(self) -> None:
        files = {"calc.py": GOOD + "\n\nclass Total:\n    pass\n", "main.py": PROGRAM, "notes.py": "x = 1\n", "odd.py": "def ("}
        request = agent.task_messages(ADD | {"files": ["new.py"], "note": ""}, files, [], [])[1]["content"]
        self.assertIn("don't copy anything from them.\n\nImport what you need from them, like this:\nfrom calc import add, Total\n\nFILE: calc.py", request)
        request = agent.task_messages(ADD | {"files": ["new.py"], "note": ""}, {"main.py": PROGRAM}, [], [])[1]["content"]
        self.assertIn("don't copy anything from them.\n\nFILE: main.py", request)

    def test_an_agent_is_told_how_the_computer_has_to_pick(self) -> None:
        check = {"typed": ["2", "3"], "prints": "Total: 5"}
        for checks, told in ((check, (False, False, False)), (check | {"picks": ["40"]}, (True, True, False)), (check | {"picks": [], "prints": ""}, (True, False, True))):
            request = agent.task_messages(MAIN | {"note": "", "checks": [checks]}, {}, [], [])[1]["content"]
            self.assertEqual(("Pick numbers with random.randint" in request, "in the same order" in request, "is only an example" in request), told)

    def test_a_problem_the_player_finds_becomes_a_check(self) -> None:
        engine = self.ready(answer(GOOD))
        engine.work("calc")
        self.model.replies = [written_calls(("add('a', 1)", "a1"), ("add(1, 1)", "2"), ("add(", "2"))]
        checks = engine.checks_for(1, "it breaks when I add a word")
        self.assertEqual([check["call"] for check in checks], ["add('a', 1)"])  # add(1, 1) works already, so it would prove nothing.
        engine.reject(1, "it breaks when I add a word", checks)
        self.model.replies = [answer(GOOD, "I fixed it."), answer("def add(a, b):\n    return a + b if type(a) == type(b) else f'{a}{b}'\n")]
        task = engine.work("calc")
        self.assertEqual((task["report"]["verdict"], task["report"]["fixes"], len(task["checks"])), ("passed", 1, 3))
        self.assertRegex(self.model.asked[-2]["messages"][1]["content"], r"(?s)these fail now:.*TypeError: can only concatenate")

    def test_a_new_check_waits_for_the_player_and_goes_with_the_decision(self) -> None:
        engine = self.ready(answer(GOOD), written_calls(("add(None, 1)", "2")), written_calls(("add(None, 1)", "1")))
        engine.work("calc")
        engine.checks_for(1, "None must count as 0")
        checks = engine.checks_for(1, "None must count as 0", "that makes 1")
        self.assertIn("None must count as 0\nYour last check was wrong: add(None, 1) gives 2. that makes 1", self.model.asked[-1]["messages"][1]["content"])
        self.assertEqual(self.open().task(1)["draft"], {"why": "None must count as 0", "checks": checks})
        engine.reject(1, "None must count as 0", checks)
        self.assertIsNone(engine.task(1)["draft"])

    def test_a_check_that_shows_no_problem_is_tried_once_more(self) -> None:
        engine = self.ready(answer(GOOD), written_calls(("add(1, 1)", "2")), written_calls(("add(None, 1)", "1")))
        engine.work("calc")
        self.assertEqual([check["call"] for check in engine.checks_for(1, "None must count as 0")], ["add(None, 1)"])
        self.assertIn("the code does it already: add(1, 1) gives 2. Use other values.", self.model.asked[-1]["messages"][1]["content"])

    def test_the_player_can_write_the_proof(self) -> None:
        engine = self.ready(answer(GOOD), *[written_calls(("add(1, 1)", "2"))] * 2)
        engine.work("calc")
        with self.assertRaisesRegex(Refused, "Say what is wrong first"):
            engine.prove(1, "add(None, 1) gives 1", False)
        self.assertEqual(engine.checks_for(1, "None must count as 0"), [])
        with self.assertRaisesRegex(Refused, "does all of this already"):
            engine.prove(1, "add(1, 1) gives 2", False)
        checks = [{"call": "add(None, 1)", "gives": "1", "files": ["calc.py"]}]
        self.assertEqual(engine.prove(1, "add(1, 1) gives 2\nadd(None, 1) gives 1", False), checks)
        self.assertEqual(engine.task(1)["draft"], {"why": "None must count as 0", "checks": checks})

    def test_the_player_can_write_the_proof_as_a_screen(self) -> None:
        engine = self.ready(answer(PROGRAM), written_screen(*SHOWS), written_screen(*SHOWS), steps=[MAIN])
        engine.work("calc")
        engine.checks_for(1, "it should thank me")
        self.assertEqual([check["prints"] for check in engine.prove(1, "<2>\n<3>\nTotal: 5\nThanks!", True)], ["Thanks!"])

    def test_a_problem_with_the_program_becomes_a_sample_screen(self) -> None:
        engine = self.ready(answer(PROGRAM), steps=[MAIN])
        engine.work("calc")
        self.model.replies = [written_screen("First: <2>", "Second: <3>", "Total: 5", "Thanks!")]
        self.assertEqual(engine.checks_for(1, "it should thank me"), [{"typed": ["2", "3"], "prints": "Thanks!", "after": "3", "files": ["calc.py"]}])
        self.assertIn(PROGRAM, self.model.asked[-1]["messages"][1]["content"])
        self.assertEqual(json.loads(self.model.asked[-1]["messages"][2]["content"]), {"screen": SHOWS})  # What it really shows, not what was planned.

    def test_a_follow_up_starts_from_the_real_program(self) -> None:
        engine = self.ready(answer(PROGRAM), steps=[MAIN])
        engine.accept(engine.work("calc")["id"])
        for goal in ("Make main() thank me.", "Thank the person at the end."):
            with self.subTest(goal):
                self.model.replies = [written_steps(goal=goal), written_screen(*SHOWS, "Thanks!")]
                steps, problems = engine.draft("calc", "thank me")
                self.assertEqual((steps[0]["checks"][-1]["prints"], problems), ("Thanks!", []))
                self.assertEqual(json.loads(self.model.asked[-1]["messages"][2]["content"]), {"screen": SHOWS})

    def test_the_real_program_corrects_lines_that_no_longer_fit(self) -> None:
        engine = self.ready(answer(PROGRAM), steps=[MAIN])
        engine.accept(engine.work("calc")["id"])
        right = ["<2>", "<7>", "Total: 9", "Lucky!"]
        self.model.replies = [written_steps(goal="Say Lucky! in main() if a number is 7."), written_screen("<2>", "<7>", "Total: 5", "Lucky!"), written_screen(*right)]
        steps, problems = engine.draft("calc", "say Lucky! for a 7")
        self.assertEqual(([check["prints"] for check in steps[0]["checks"]], problems), (["Total: 9", "Lucky!"], []))
        self.assertEqual(json.loads(self.model.asked[-1]["messages"][2]["content"]), {"screen": ["<2>", "<7>", "Total: 9"]})
        # Nothing has to run again if every old line still fits, or if a new question moves the answers.
        for screen in (right, ["Name: <Sam>", *SHOWS, "Lucky!"]):
            self.assertEqual(manager.corrected(screen, ["<2>", "<7>", "Total: 9"], lambda: ["<2>", "<7>", "Total: 9"]), [])

    def test_planning_a_change_runs_no_code_without_permission(self) -> None:
        engine = self.ready(answer(PROGRAM), steps=[MAIN])
        engine.accept(engine.work("calc")["id"])
        engine.update("projects", "calc", allowed=0)
        self.model.replies = [written_steps(goal="Write add(a, b)."), written_calls(("add(2, 3)", "5"))]
        with mock.patch("engine.core.run_checks") as run, mock.patch("engine.core.look") as look:
            engine.draft("calc", "make it faster")
        self.assertEqual((run.call_count, look.call_count), (0, 0))

    def test_a_follow_up_needs_a_check_that_fails_now(self) -> None:
        engine = self.ready(answer(GOOD))
        engine.accept(engine.work("calc")["id"])
        goals = json.dumps({"steps": [{"title": goal, "kind": "fix", "files": ["calc.py"], "goal": goal} for goal in ("Fix add(a, b).", "Clean up add(a, b).")]})
        works, new = written_calls(("add(2, 3)", "5")), written_calls(("add(None, 1)", "1"))
        self.model.replies = [goals, works, new, works, works, works]
        steps, problems = engine.draft("calc", "treat None as 0")
        self.assertEqual(([step["title"] for step in steps], [check["call"] for check in steps[0]["checks"]], problems), (["Fix add(a, b)."], ["add(None, 1)"], []))
        self.assertIn("treat None as 0. Use exactly the case", self.model.asked[-4]["messages"][-1]["content"])
        self.assertIn("also said: treat None as 0", steps[0]["goal"])


class Trying(EngineCase):
    def test_a_change_can_be_tried_before_it_is_accepted(self) -> None:
        engine = self.ready(answer(PROGRAM), steps=[MAIN])
        with self.assertRaisesRegex(Refused, "no program"):
            engine.try_out("calc", [], 1)
        engine.work("calc")
        self.assertEqual(engine.code("calc").files(), {})
        self.assertEqual(engine.try_out("calc", [], 1), {"screen": "", "waiting": True, "problem": None})
        self.assertEqual(engine.try_out("calc", ["2"], 1), {"screen": "<2>\n", "waiting": True, "problem": None})
        self.assertEqual(engine.try_out("calc", ["2", "3"], 1), {"screen": "<2>\n<3>\nTotal: 5\n", "waiting": False, "problem": None})
        self.assertIn("ValueError", engine.try_out("calc", ["two"], 1)["problem"])
        engine.reject(1)
        with self.assertRaisesRegex(Refused, "no program"):
            engine.try_out("calc", [], 1)

    def test_nothing_is_tried_without_permission(self) -> None:
        engine = self.ready(answer(PROGRAM), steps=[MAIN])
        engine.accept(engine.work("calc")["id"])
        engine.update("projects", "calc", allowed=0)
        with mock.patch("engine.review.run_checks") as run, self.assertRaisesRegex(Refused, "Allow"):
            engine.try_out("calc", [], 1)
        run.assert_not_called()

    def test_a_game_of_chance_goes_on_with_the_same_luck(self) -> None:
        code = "import random\n\nprint(random.random())\ninput('Again? ')\nprint(random.random())\n"
        first, second, other = (review.try_program({"game.py": code}, "game.py", typed, seed)["screen"].split("\n") for typed, seed in (([], 1), (["yes"], 1), ([], 2)))
        self.assertEqual(first[0], second[0])
        self.assertNotEqual(first[0], other[0])

    def test_a_program_that_catches_every_error_still_waits(self) -> None:
        code = "while True:\n    try:\n        print('Twice:', int(input('Number: ')) * 2)\n    except:\n        print('Not a number')\n"
        self.assertEqual(review.try_program({"game.py": code}, "game.py", ["4", "x"], 1), {"screen": "Number: <4>\nTwice: 8\nNumber: <x>\nNot a number\nNumber: ", "waiting": True, "problem": None})

    def test_the_newest_program_is_the_one_to_try(self) -> None:
        menu = MAIN | {"title": "Menu", "agent": "builder", "files": ["menu.py"], "checks": [{"typed": [], "prints": "Menu"}]}
        engine = self.ready(answer(PROGRAM), answer("if __name__ == \"__main__\":\n    print('Menu')\n", file="menu.py"), steps=[MAIN, menu])
        engine.accept(engine.work("calc")["id"])
        self.assertEqual(engine.program("calc")[0], "calc.py")
        engine.work("calc")
        self.assertEqual(engine.program("calc")[0], "menu.py")
        self.assertEqual(engine.try_out("calc", [], 1)["screen"], "Menu\n")


class PlayerEdits(EngineCase):
    def test_editing_the_same_file_starts_the_task_again(self) -> None:
        engine = self.ready(answer(GOOD))
        engine.work("calc")
        mine = engine.code("calc").root / "calc.py"
        mine.write_text("# mine\n", encoding="utf-8")
        engine.accept(1)
        self.assertEqual((engine.task(1)["state"], mine.read_text(encoding="utf-8")), ("waiting", "# mine\n"))

    def test_editing_another_file_checks_the_work_again(self) -> None:
        engine = self.ready(answer(GOOD), answer("from calc import add\n\n\ndef double(a):\n    return add(a, a)\n", file="more.py"),
                            steps=[ADD, ADD | {"files": ["more.py"], "checks": [{"call": "double(2)", "gives": "4"}]}])
        engine.accept(engine.work("calc")["id"])
        engine.work("calc")
        (engine.code("calc").root / "calc.py").write_text(BAD, encoding="utf-8")
        engine.accept(2)
        self.assertEqual(engine.task(2)["state"], "waiting")

    def test_undo_takes_back_the_change_and_keeps_player_edits(self) -> None:
        engine = self.ready(answer(GOOD))
        engine.accept(engine.work("calc")["id"])
        project = engine.code("calc")
        (project.root / "mine.py").write_text("x = 1\n", encoding="utf-8")
        self.assertEqual(engine.undo("calc"), "Add two numbers")
        self.assertEqual((project.files(), engine.task(1)["state"]), ({"mine.py": "x = 1\n"}, "undone"))
        self.assertEqual(project.git("status", "--porcelain"), "")
        with self.assertRaises(Refused):
            engine.undo("calc")

    def test_undo_never_loses_edits_to_the_same_lines(self) -> None:
        engine = self.ready(answer(GOOD))
        engine.accept(engine.work("calc")["id"])
        project = engine.code("calc")
        (project.root / "calc.py").write_text(GOOD.replace("a + b", "a + b + 1"), encoding="utf-8")
        with self.assertRaises(Refused):
            engine.undo("calc")
        self.assertIn("a + b + 1", project.files()["calc.py"])
        self.assertEqual((project.git("status", "--porcelain"), engine.task(1)["state"]), ("", "done"))


class Safety(EngineCase):
    def test_paths_outside_the_project_are_refused(self) -> None:
        project = Project(self.folder / "project")
        project.create()
        outside = self.folder / "secret.py"
        outside.write_text("SECRET = 1\n", encoding="utf-8")
        for name in ("../secret.py", str(outside), "sub/calc.py", "..\\secret.py", "C:evil.py", ".git/config", "calc.txt", "calc.py\n", "json.py", ""):
            with self.subTest(name), self.assertRaises(Refused):
                project.apply({name: "x = 1\n"}, "Break out", ("A", "a@localhost"))
        self.assertEqual(outside.read_text(encoding="utf-8"), "SECRET = 1\n")

    @unittest.skipIf(sys.platform == "win32", "Windows needs extra rights to make links")
    def test_links_are_never_followed(self) -> None:
        project = Project(self.folder / "project")
        project.create()
        outside = self.folder / "secret.py"
        outside.write_text("SECRET = 1\n", encoding="utf-8")
        (project.root / "link.py").symlink_to(outside)
        self.assertEqual(project.files(), {})
        with self.assertRaises(Refused):
            project.apply({"link.py": "x = 1\n"}, "Break out", ("A", "a@localhost"))
        self.assertEqual(outside.read_text(encoding="utf-8"), "SECRET = 1\n")

    def test_only_the_files_a_task_names_are_read_from_a_reply(self) -> None:
        reply = answer(GOOD, "Done.") + "\n" + answer("x = 1\n", file="other.py")
        self.assertEqual(read_reply(reply, ["calc.py"]), ({"calc.py": GOOD}, "Done."))

    def test_two_programs_cannot_run_the_same_team(self) -> None:
        code = f"from pathlib import Path\nfrom engine.core import claim\nmine = claim(Path({str(self.folder)!r}))\nprint('open', flush=True)\ninput()"
        other = subprocess.Popen([sys.executable, "-c", code], cwd=Path(manager.__file__).parent.parent, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        with other:
            self.assertEqual(other.stdout.readline(), "open\n")
            with self.assertRaisesRegex(Refused, "another window"):
                claim(self.folder)
            other.kill()  # Even a crash gives it back.
        claim(self.folder).close()

    def test_records_from_an_earlier_version_still_open(self) -> None:
        engine = self.ready(answer(GOOD))
        with engine.database() as db:
            db.execute("ALTER TABLE projects DROP COLUMN draft")
            db.execute("ALTER TABLE tasks DROP COLUMN draft")
        engine = self.open(answer(GOOD))
        self.assertIsNone(engine.project("calc")["draft"])
        engine.accept(engine.work("calc")["id"])
        self.assertEqual(engine.task(1)["state"], "done")

    def test_the_engine_is_separate_and_stays_on_this_computer(self) -> None:
        for path in Path(__file__).parent.glob("*.py"):
            code = path.read_text(encoding="utf-8")
            for node in ast.walk(ast.parse(code)):
                names = [alias.name for alias in node.names] if isinstance(node, ast.Import) else [node.module or ""] if isinstance(node, ast.ImportFrom) else []
                self.assertFalse({name.split(".")[0] for name in names} & {"office", "benchmark"}, path.name)
            if path.name != Path(__file__).name:
                self.assertLessEqual(set(re.findall(r"https?://([\w.-]+)", code)), {"127.0.0.1", "git-scm.com"}, path.name)


class Checks(unittest.TestCase):
    def run_one(self, code: str, **check) -> str | None:
        return review.run_checks({"calc.py": code}, [{"files": ["calc.py"], **check}])[0]["problem"]

    def test_a_program_that_never_ends_is_stopped(self) -> None:
        with mock.patch.object(review, "TIME_LIMIT", 1):
            results = review.run_checks({"calc.py": "def spin(a):\n    while True:\n        pass\n"}, [{"files": ["calc.py"], "call": f"spin({number})", "gives": "1"} for number in range(2)])
        self.assertIn("still running", results[0]["problem"])
        self.assertIn("Not checked", results[1]["problem"])

    def test_a_timer_is_checked_without_waiting(self) -> None:
        count = "import time\nfor left in range(90, 0, -1):\n    print(left)\n    time.sleep(1)\nprint('Time is up!')\n"
        clock = "import time\nend = time.time() + 90\nwhile time.time() < end:\n    time.sleep(0.5)\nprint('Time is up!')\n"
        begin = time.monotonic()
        for code in (count, clock):
            self.assertIsNone(self.run_one(code, typed=[], prints="Time is up!"))
        self.assertLess(time.monotonic() - begin, 10)
        for wrong, problem in (("-1", "ValueError: sleep length must be non-negative"), ("'1'", "TypeError: 'str' object")):
            self.assertIn(problem, self.run_one(f"import time\nprint('Hi')\ntime.sleep({wrong})\n", typed=[], prints="Hi"))

    def test_a_program_that_never_ends_stops_even_if_the_app_is_closed(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            source, work = Path(folder, "project"), Path(folder, "work")
            source.mkdir()
            work.mkdir()
            (source / "calc.py").write_text("while True:\n    pass\n", encoding="utf-8")
            (work / "checks.json").write_text(json.dumps([{"files": ["calc.py"], "typed": [], "prints": "x"}]), encoding="utf-8")
            alone = subprocess.run([sys.executable, "-I", str(review.RUNNER), str(source), str(work), "1"], capture_output=True, timeout=20)
        self.assertNotEqual(alone.returncode, 0)

    def test_problems_are_explained_without_temporary_paths(self) -> None:
        cases = {
            "gave 3": ("def f(a):\n    return a\n", {"call": "f(3)", "gives": "4"}),
            "f is missing from calc.py": ("def g(a):\n    return a\n", {"call": "f(3)", "gives": "4"}),
            "ZeroDivisionError": ("def f(a):\n    return a / 0\n", {"call": "f(3)", "gives": "4"}),
            "SyntaxError": ("def f(a:\n", {"call": "f(3)", "gives": "4"}),
            "as soon as it is imported": ("x = input()\n", {"call": "f(3)", "gives": "4"}),
            "never printed '4'": ("input()\ninput()\n", {"typed": ["1"], "prints": "4"}),
            "never printed '4'. It belongs right after <1> is typed.": ("input()\n", {"typed": ["1"], "prints": "4", "after": "1"}),
            "printed too much": ("while True:\n    print('x' * 100)\n", {"typed": [], "prints": "4"}),
            "stopped suddenly": ("import os\nos._exit(0)\n", {"typed": [], "prints": "4"}),
        }
        for words, (code, check) in cases.items():
            with self.subTest(words):
                problem = self.run_one(code, **check)
                self.assertIn(words, problem)
                self.assertNotIn(tempfile.gettempdir(), problem)

    def test_a_failed_program_check_shows_the_screen_with_what_was_typed(self) -> None:
        code = "name = input('Name: ')\nprint('Hi ' + name)\ninput('Again? ')\n"
        checks = [{"files": ["calc.py"], "typed": ["Sam"], "prints": text} for text in ("Hi Sam", "Bye", "<Sam>", "See you")]
        results = review.run_checks({"calc.py": code}, checks)
        self.assertEqual([bool(result["problem"]) for result in results], [False, True, True, True])  # Typing something is not printing it.
        self.assertEqual(results[1]["screen"], "Name: <Sam>\nHi Sam\nAgain? \n(It asked for more here, but the check types nothing else.)")
        words = review.put_into_words([result | {"earlier": False} for result in results[1:]])
        self.assertEqual(len(words), 1)  # One picture for all three.
        self.assertIn("The program never printed 'Bye'.\nThe program never printed '<Sam>'.\nThe program never printed 'See you'.\n\n", words[0])

    def test_another_answer_is_told_apart_from_a_mistake(self) -> None:
        code = "def half(a):\n    return a / 2\n\n\ndef forever():\n    while True:\n        print('x')\n\n\nif __name__ == '__main__':\n    print(half(int(input())))\n"
        calls = [("half(4)", "2"), ("half(4)", "3"), ("half('a')", "2"), ("third(3)", "1"), ("forever()", "None")]
        checks = [{"call": call, "gives": gives} for call, gives in calls] + [{"typed": [typed], "prints": "3.0"} for typed in ("6", "8", "a")]
        results = review.run_checks({"calc.py": code}, [check | {"files": ["calc.py"]} for check in checks])
        self.assertEqual([bool(result["problem"]) for result in results], [False, True, True, True, True, False, True, True])
        self.assertEqual([result["now"] for result in results], [None, "half(4) gives 2.0", None, None, None, None, "<8>\n4.0", None])

    def test_the_real_screen_of_a_program_is_never_cut(self) -> None:
        code = "if __name__ == '__main__':\n    input('First? ')\n    print('long ' * 400)\n    input('Last? ')\n"
        screen = review.look({"calc.py": code}, {"files": ["calc.py"], "typed": ["yes"], "prints": "x"})
        self.assertEqual((screen[0], screen[-1]), ("First? <yes>", "Last?"))

    def test_a_program_that_keeps_asking_is_noted_once(self) -> None:
        code = "for _ in range(3):\n    try:\n        input()\n    except EOFError:\n        pass\n"
        result = review.run_checks({"calc.py": code}, [{"files": ["calc.py"], "typed": [], "prints": "5"}])[0]
        self.assertEqual(result["screen"].count("asked for more"), 1)

    def test_a_long_screen_keeps_its_end(self) -> None:
        code = "for number in range(500):\n    print('line', number)\n"
        screen = review.run_checks({"calc.py": code}, [{"files": ["calc.py"], "typed": [], "prints": "done"}])[0]["screen"]
        self.assertTrue(screen.startswith("...\nline ") and screen.endswith("line 499"))
        self.assertLess(len(screen), 1300)

    def test_numbers_match_by_value_and_only_whole(self) -> None:
        for expected, printed, fine in (("$30.0", "Each: $30.00", True), ("20", "Tip 20.0%", True), ("28.75", "28.750.", True), ("5", "Total: 25", False),
                                        ("5", "Total: 5.5", False), ("30", "Total: 30.05", False), ("Done 5", "Done 5.", True), ("100", "It is 1.100", False), ("a.b", "axb", False)):
            with self.subTest(expected=expected, printed=printed):
                self.assertEqual(self.run_one(f"print({printed!r})\n", typed=[], prints=expected) is None, fine)

    def test_checks_cannot_change_each_other(self) -> None:
        code = "seen = []\n\n\ndef count(a):\n    seen.append(a)\n    open('saved.txt', 'a').write('x')\n    return len(seen) + len(open('saved.txt').read())\n"
        results = review.run_checks({"calc.py": code}, [{"files": ["calc.py"], "call": "count(1)", "gives": "2"}] * 2)
        self.assertEqual([result["problem"] for result in results], [None, None])

    def test_the_computer_picks_what_the_sample_says(self) -> None:
        programs = {
            "from random import randint\nprint('It was', randint(1, 100))": (["40"], "It was 40"),
            "import random\nprint('It was', random.randrange(10**12))": (["40"], "It was 40"),
            "import random\nprint(random.choice(['Rock', 'Paper']), random.choices('abc', k=2))": (["paper", "c", "a"], "Paper ['c', 'a']"),
            "import random\nitems = [('Two?', 2), ('One?', 1), ('Six?', 6)]\nrandom.shuffle(items)\nprint(items)": (["one?", "Six?", "Two?"], "[('One?', 1), ('Six?', 6), ('Two?', 2)]"),
            "import random\nprint(random.sample(range(9), 2), random.choice([{'word': 'cat'}, {'word': 'dog'}]))": (["7", "3", "dog"], "[7, 3] {'word': 'dog'}"),
            "import random\npassword = [random.choice('abcABC123') for _ in range(4)]\nprint(*password, random.randint(1, 9))": (["b", "A", "3", "b", "7"], "b A 3 b 7"),
            "import secrets\nprint(*[secrets.choice('abcABC123') for _ in range(4)])": (["b", "A", "3", "b"], "b A 3 b"),
        }
        for code, (picks, shows) in programs.items():
            result = review.run_checks({"calc.py": code}, [{"files": ["calc.py"], "typed": [], "prints": shows, "picks": picks}])[0]
            self.assertIsNone(result["problem"], result)
        code = "import random\n\nif input('Guess: ') != str(random.randint(1, 9)):\n    print('Wrong')\n"
        check = {"files": ["calc.py"], "typed": ["3"], "prints": "Wrong", "picks": ["4"]}
        self.assertEqual(review.look({"calc.py": code}, check), ["Guess: <3>", "(The computer picks 4.)", "Wrong"])
        self.assertEqual(review.describe(check), "When the computer picks 4, typing 3 prints 'Wrong'")
        # Someone who tries the program gets real luck, and never sees what the computer picks.
        roll = {"files": ["calc.py"], "typed": [], "prints": "", "look": True}
        decided, tried = review.run_checks({"calc.py": "import random\nprint(random.randint(1, 10**9))\n"}, [roll | {"picks": ["7"]}, roll | {"seed": 1}])
        self.assertEqual(decided["screen"], "(The computer picks 7.)\n7\n")
        self.assertRegex(tried["screen"], r"^\d{5,}\n$")

    def test_a_program_that_is_different_every_time_shows_its_screen(self) -> None:
        check = {"files": ["calc.py"], "typed": ["3"], "prints": "", "picks": []}
        self.assertEqual(review.describe(check), "Typing 3 causes no error")
        code = "import random\nguess = input('Guess: ')\nprint(*random.choices('abc', k=3), random.choice([('Two?', 2)])[1], guess)\n"
        first, second = (review.run_checks({"calc.py": code}, [check])[0] for _ in range(2))
        self.assertRegex(first["screen"], r"^Guess: <3>\n\(The computer picks [abc], [abc], [abc], Two\? 2\.\)\n[abc] [abc] [abc] 2 3$")
        self.assertEqual((first["problem"], first["screen"]), (None, second["screen"]))
        for code, problem in (("print('Hello')\n", "never asked for anything"), ("import random\n\n\ndef main():\n    input('Guess: ')\n", "never asked"), ("print(1 / int(input()) / 0)\n", "ZeroDivisionError")):
            self.assertIn(problem, self.run_one(code, **check))
        self.assertIn("showed nothing", self.run_one("import random\n", **check | {"typed": []}))
        # Only the player can judge it, so nothing is cut from a screen of normal length.
        long = review.run_checks({"calc.py": "for line in range(200):\n    print('This is line', line)\n"}, [check | {"typed": []}, check | {"typed": [], "prints": "nothing"}])
        self.assertEqual([len(result["screen"].split("\n")) > 199 for result in long], [True, False])

    def test_a_change_can_be_checked_line_by_line(self) -> None:
        """A change starts from the real screen. So the same program has to pass the checks that come from it."""
        programs = {
            "deck = [rank + suit for suit in 'HS' for rank in 'A234']\nrandom.shuffle(deck)\nprint('Your cards:', *deck)": "Your cards: ",
            "deck = [(rank, suit) for suit in 'HS' for rank in 'A234']\nprint('Your card:', *random.choice(deck))": "(The computer picks ",
            "print(random.sample(population=[1, 2, 3], k=2), random.choices(population='ab', k=2))": "(The computer picks ",
            "print('Average:', sum(random.randint(1, 6) for _ in range(20_000)) / 20_000)": ", ...)\nAverage: 3.",
            "print('Password:', ''.join(random.choice(',.?!\\'\\\"') for _ in range(9)))": "Password: ",
            "for _ in range(3):\n    print(random.choice(['Knock, knock. Who is there?', 'Why, oh why?\\nBecause.', 'No comma.']))": "(The computer picks Knock knock. Who is there?.)\nKnock, knock.",
            "secret = random.randint(1, 100)\nwhile True:\n    try:\n        print(int(input('Guess: ')) == secret)\n    except Exception:\n        print('Type a number.')": "Guess: \n(It asked for more here, but the check types nothing else.)",
        }
        for code, shows in programs.items():
            files, check = {"calc.py": f"import random\n{code}\n"}, {"files": ["calc.py"], "typed": ["5"] if "input" in code else [], "prints": "", "picks": []}
            result = review.run_checks(files, [check])[0]
            self.assertIsNone(result["problem"], result)
            self.assertIn(shows, result["screen"])
            checks = manager.screen_checks(manager.tidy_screen(review.look(files, check)))
            self.assertEqual([again["problem"] for again in review.run_checks(files, [each | {"files": ["calc.py"]} for each in checks])], [None] * len(checks), checks)
            self.assertNotIn("Your cards: AH 2H 3H", result["screen"])

    def test_a_value_from_outside_a_function_is_explained(self) -> None:
        outside = "LIVES = 6\n\n\ndef play():\n    print(LIVES)\n    LIVES -= 1\n\n\nplay()\n"
        self.assertTrue(self.run_one(outside, typed=[], prints="6").endswith("LIVES gets its value outside this function, but the function changes it. Copy it into a new variable at the start of the function, and use only that one from then on."))
        inside = "def play():\n    if input():\n        lives = 6\n    print(lives)\n\n\nplay()\n"
        self.assertNotIn("outside", self.run_one(inside, typed=[""], prints="6"))

    def test_a_program_that_never_picks_is_told_how(self) -> None:
        check = {"typed": [], "prints": "It was 40", "picks": ["40"]}
        self.assertIn("The computer has to pick 40 in this check, but it never did.", self.run_one("import random\nprint('It was', int(random.random() * 100))\n", **check))
        self.assertNotIn("has to pick", self.run_one("import random\nprint('It is', random.randint(1, 100))\n", **check))
        self.assertIn("TypeError", self.run_one("import random\nprint(random.choices('abc', 3))\n", **check))

    def test_a_random_answer_has_to_be_right_every_time(self) -> None:
        code = "import random\n\n\ndef roll():\n    return random.randint(0, 6)\n"
        self.assertIn("should always give True", self.run_one(code, call="1 <= roll() <= 6", gives="True"))
        self.assertIsNone(self.run_one(code, call="0 <= roll() <= 6", gives="True"))
        slow = "import random, time\n\n\ndef roll():\n    print('Rolling the dice for you. ' * 40)\n    time.sleep(0.05)\n    return random.randint(1, 6)\n"
        self.assertIsNone(self.run_one(slow, call="1 <= roll() <= 6", gives="True"))

    def test_small_rounding_errors_are_forgiven_everywhere(self) -> None:
        code = "def totals():\n    return {'Food': [0.1 + 0.2]}\n"
        self.assertIsNone(self.run_one(code, call="totals()", gives="{'Food': [0.3]}"))
        self.assertIn("gave", self.run_one(code, call="totals()", gives="{'Food': [0.4]}"))
        self.assertIn("gave", self.run_one(code, call="totals()", gives="{'Pets': [0.3]}"))

    def test_saved_files_stay_for_the_next_call_of_the_same_step(self) -> None:
        code = "import os\n\n\ndef save(item):\n    open('a.txt', 'a').write(item + ' ')\n\n\ndef load():\n    return open('a.txt').read().split() if os.path.exists('a.txt') else []\n"
        calls = [("save('pen'); load()", "['pen']", 1), ("save('cup'); load()", "['pen', 'cup']", 1), ("save('cup'); load()", "['cup']", 1), ("load()", "[]", 1), ("load()", "['pen', 'cup', 'cup']", 2), ("load()", "['pen', 'cup', 'cup']", 1)]
        results = review.run_checks({"calc.py": code}, [{"files": ["calc.py"], "call": call, "gives": gives, "step": step} for call, gives, step in calls])
        # The second counts on the first, and the third stands alone. Both are fine. Another step's files don't count.
        self.assertEqual([result["problem"] is None for result in results], [True, True, True, True, False, True])

    def test_a_list_and_a_tuple_are_the_same_answer(self) -> None:
        code = "def load(name):\n    return [(5.0, 'Food'), (2.0, 'Pets')]\n"
        for gives in ("[(5, 'Food'), (2, 'Pets')]", "[[5, 'Food'], [2, 'Pets']]", "[5, 'Food'], [2, 'Pets']"):
            self.assertIsNone(self.run_one(code, call="load('a')", gives=gives))
        self.assertIsNotNone(self.run_one(code, call="load('a')", gives="[(5, 'Food')]"))

    def test_a_check_can_start_the_program_itself(self) -> None:
        start = "import subprocess, sys; subprocess.run([sys.executable, 'calc.py', '%s'], capture_output=True, text=True).stdout"
        self.assertIsNone(self.run_one("import sys\nprint(int(sys.argv[1]) * 2)\n", call=start % 21, gives="'42\\n'"))
        self.assertIsNone(self.run_one("def f():\n    return [1]\n", call="import json; json.dumps(f())", gives="'[1]'"))

    def test_a_check_can_do_something_first(self) -> None:
        code = "def save(name, items):\n    open(name, 'w').write(' '.join(items))\n\n\ndef load(name):\n    return open(name).read().split()\n"
        self.assertIsNone(self.run_one(code, call="save('a.txt', ['pen', 'cup']); load('a.txt')", gives="['pen', 'cup']"))
        self.assertIsNone(self.run_one(code, call="items = ['pen']; save('a.txt', items); [item.upper() for item in load('a.txt')]", gives="['PEN']"))
        self.assertIn("lode is missing from calc.py", self.run_one(code, call="save('a.txt', ['pen']); lode('a.txt')", gives="['pen']"))

    def test_the_file_that_starts_the_program_is_the_one_that_runs(self) -> None:
        files = {"data.py": "NAME = 'Sam'\n", "app.py": "from data import NAME\n\nif __name__ == '__main__':\n    print('Hi', NAME)\n"}
        self.assertIsNone(review.run_checks(files, [{"files": ["data.py", "app.py"], "typed": [], "prints": "Hi Sam"}])[0]["problem"])

    def test_the_change_list_comes_from_the_code(self) -> None:
        changes = review.compare({"a.py": "def f():\n    return 1\n\n\ndef g():\n    return 1\n"}, {"a.py": "def f():\n    return 2\n\n\ndef h():\n    return 1\n", "b.py": "X = 1\n"})
        self.assertEqual([changes[key] for key in ("added", "changed", "removed", "other")], [["a.py: h"], ["a.py: f"], ["a.py: g"], ["b.py is a new file"]])
        self.assertEqual(review.compare({"a.py": "x = 1\n"}, {"a.py": "x = 1  # one\n"})["other"], ["a.py only changed its comments or spacing"])
        self.assertEqual(review.false_claims("I did not change play() and `main` stays the same.", {}, {"a.py": "x = 1\n"}), [])


class OllamaClient(unittest.TestCase):
    def setUp(self) -> None:
        self.requests, ollama.loaded[:] = [], [None, 0]

    def serve(self, status: int, *lines: dict) -> None:
        test = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                test.sent = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                test.requests.append((self.path, test.sent["model"]))
                self.send_response(status)
                self.end_headers()
                self.wfile.write(b"".join(json.dumps(line).encode() + b"\n" for line in lines))

            def log_message(self, *args) -> None:
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        patch = mock.patch.object(ollama, "ADDRESS", f"http://127.0.0.1:{server.server_port}")
        patch.start()
        self.addCleanup(patch.stop)

    def test_an_answer_arrives_piece_by_piece(self) -> None:
        self.serve(200, {"message": {"content": "Hel"}, "done": False}, {"message": {"content": "lo"}, "done": True, "done_reason": "length"})
        pieces = []
        self.assertEqual(ollama.chat("m", [{"role": "user", "content": "hi"}], on_text=pieces.append), Reply("Hello", cut_off=True))
        self.assertEqual((pieces, self.sent["think"], self.sent["options"]["num_ctx"]), (["Hel", "lo"], False, ollama.CONTEXT))

    def test_a_model_is_unloaded_before_it_takes_too_much_memory(self) -> None:
        self.serve(200, {"message": {"content": "Hi"}, "done": True})
        for model in ["m"] * (ollama.MOST_QUESTIONS + 1) + ["other"]:
            ollama.chat(model, [{"role": "user", "content": "hi"}])
        answer, unload = ("/api/chat", "m"), ("/api/generate", "m")
        self.assertEqual(self.requests, [answer] * ollama.MOST_QUESTIONS + [unload, answer, unload, ("/api/chat", "other")])
        self.assertEqual(ollama.loaded, ["other", 1])

    def test_an_answer_that_ends_early_is_an_error(self) -> None:
        self.serve(200, {"message": {"content": "Hel"}, "done": False})
        with self.assertRaisesRegex(ModelError, "before the answer was finished"):
            ollama.chat("m", [{"role": "user", "content": "hi"}])

    def test_errors_are_explained(self) -> None:
        self.serve(404, {"error": "model 'm' not found"})
        with self.assertRaisesRegex(ModelError, "not found"):
            ollama.chat("m", [{"role": "user", "content": "hi"}])
        with mock.patch.object(ollama, "ADDRESS", "http://127.0.0.1:9"), self.assertRaisesRegex(ModelError, "Open the Ollama app"):
            ollama.installed()

    def test_a_missing_model_says_how_to_get_it(self) -> None:
        with mock.patch.object(ollama, "installed", return_value=["other"]):
            ollama.check_ready("other")
            with self.assertRaisesRegex(ModelError, "ollama pull m"):
                ollama.check_ready("m")

    def test_a_prompt_that_would_be_cut_is_refused(self) -> None:
        with self.assertRaisesRegex(ModelError, "too much code"):
            ollama.chat("m", [{"role": "user", "content": "x" * 30_000}])


class Terminal(EngineCase):
    def test_a_slip_while_typing_does_not_end_the_script(self) -> None:
        engine = self.open("Sure, sounds fun!", PLAN)
        with mock.patch("builtins.input", side_effect=["", "Calc", "", "a calculator", "yes", "write it again", "yes"]), redirect_stdout(io.StringIO()) as screen:
            terminal.plan(engine, terminal.choose(engine))
        self.assertTrue(engine.project("calc")["approved"])
        self.assertIn("This plan can't be used yet", screen.getvalue())

    def test_a_step_can_be_left_out(self) -> None:
        goals = json.dumps({"steps": [{"title": goal, "kind": "new", "files": ["calc.py"], "goal": goal} for goal in ("Write add(a, b).", "Write more(a).")]})
        engine = self.open(PLAN, goals, written_calls(("add(2, 3)", "5")), written_calls(("more(1)", "2")))
        engine.start_project("Calc")
        engine.brainstorm("calc", "a calculator")
        engine.approve_plan("calc")
        with mock.patch("builtins.input", side_effect=["drop 2", "yes"]), redirect_stdout(io.StringIO()):
            terminal.steps(engine, "calc")
        self.assertEqual([task["title"] for task in engine.tasks("calc")], ["Write add(a, b)."])

    def test_steps_from_last_time_are_shown_again(self) -> None:
        engine = self.open(PLAN, written_steps(), written_calls(("add(2, 3)", "5")))
        engine.start_project("Calc")
        engine.brainstorm("calc", "a calculator")
        engine.approve_plan("calc")
        engine.draft("calc")
        with mock.patch("builtins.input", side_effect=["yes"]), redirect_stdout(io.StringIO()):
            terminal.steps(engine, "calc")
        self.assertEqual([task["title"] for task in engine.tasks("calc")], ["Add"])

    def test_advice_for_a_stuck_agent_needs_no_new_check(self) -> None:
        engine = self.ready(*[answer(BAD)] * 4)
        stuck = engine.work("calc")
        with mock.patch("builtins.input", return_value="add them"), redirect_stdout(io.StringIO()):
            terminal.decide(engine, stuck)
        task = engine.task(1)
        self.assertEqual((task["state"], task["note"], task["checks"], len(self.model.asked)), ("waiting", "add them", stuck["checks"], 4))

    def test_the_player_is_asked_which_way_is_right(self) -> None:
        engine = self.ready(answer(PROGRAM), steps=[MAIN, MAIN | {"title": "Say it nicely", "checks": [{"typed": ["2", "3"], "prints": "Sum: 5"}]}])
        engine.accept(engine.work("calc")["id"])
        self.model.replies = [answer(PROGRAM.replace("Total", "Sum"))]
        with mock.patch("builtins.input", side_effect=["old"]), redirect_stdout(io.StringIO()) as screen:
            terminal.decide(engine, engine.work("calc"))
        self.assertIn("What it showed before this change.\n         <2>\n         <3>\n         Total: 5\n", screen.getvalue())
        self.assertEqual(engine.task(2)["state"], "waiting")
        self.model.replies = [answer(PROGRAM.replace("Total", "Sum"))]
        with mock.patch("builtins.input", side_effect=["new", "yes"]), redirect_stdout(io.StringIO()) as screen:
            terminal.decide(engine, engine.work("calc"))
            self.assertIn("- Typing 2, 3 prints 'Sum: 5'\n- ... and prints 'Total: 5'\n", self.model.asked[-1]["messages"][1]["content"])
            terminal.decide(engine, engine.task(2))
        self.assertIn("  replaced: Typing 2, 3 prints 'Total: 5'  (from an earlier step)", screen.getvalue())
        self.assertNotIn("more from earlier steps", screen.getvalue())
        self.assertEqual(engine.task(2)["state"], "done")

    def test_a_whole_project_from_idea_to_undo(self) -> None:
        steps = {"steps": [
            {"title": "Add two numbers", "kind": "new", "files": ["calc.py"], "goal": "Write add(a, b)."},
            {"title": "Ask for two numbers", "kind": "change", "files": ["calc.py"], "goal": "Add main()."},
        ]}
        checks = written_calls(("add(2, 3)", "5")), written_screen("Total: 5"), written_screen("First: <2>", "Second: <3>", "Total: 5")
        fixed = GOOD.replace("a + b", "(a or 0) + b")
        engine = self.open(PLAN, json.dumps(steps), *checks, answer(GOOD, "I added subtract()."), written_calls(("add(None, 1)", "1")), answer(fixed), answer(PROGRAM.replace(GOOD, fixed)))
        typed = ["Calc", "a calculator", "yes", "2: ask for both numbers", "yes", "yes", "treat None as 0", "yes", "yes", "yes", "undo", ""]
        with mock.patch("builtins.input", side_effect=typed), redirect_stdout(io.StringIO()) as screen:
            terminal.play(engine)
        shown = screen.getvalue()
        for words in ("not in a sandbox", "WARNING: it says it worked on subtract", "pass 1. Typing 2, 3 prints 'Total: 5'", "pass 2 more from earlier steps", "pass 2. add(None, 1) gives 1", "Undone: Ask for two numbers"):
            self.assertIn(words, shown)
        self.assertNotIn("(from an earlier step)", shown)
        self.assertLess(shown.index("+def add"), shown.index("not verified"))
        self.assertEqual(engine.code("calc").files(), {"calc.py": fixed})


if __name__ == "__main__":
    unittest.main()
