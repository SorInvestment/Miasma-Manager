import ast
import io
import json
import re
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

from . import __main__ as terminal
from . import manager, ollama, review
from .agent import keep_rest, read_reply
from .core import BUSY, Engine
from .ollama import ModelError, Reply
from .project import Project, Refused

PLAN = "## Goal\nAdd numbers.\n\n## Features\n- Adds\n- Prints\n- Asks\n\n## Done when\n- 2 and 3 give 5\n- 0 works\n- it prints"
GOOD = "def add(a, b):\n    return a + b\n"
BAD = "def add(a, b):\n    return a - b\n"
ADD = {"title": "Add two numbers", "agent": "builder", "files": ["calc.py"], "goal": "Write add(a, b).", "checks": [{"call": "add(2, 3)", "gives": "5"}, {"call": "add(0, 0)", "gives": "0"}]}
MAIN = {"title": "Ask for two numbers", "agent": "upgrader", "files": ["calc.py"], "goal": "Add main().", "checks": [{"typed": ["2", "3"], "prints": "Total: 5"}]}
PROGRAM = GOOD + "\n\nif __name__ == \"__main__\":\n    print(\"Total:\", add(int(input()), int(input())))\n"


def answer(code: str, words: str = "", file: str = "calc.py") -> str:
    return f"FILE: {file}\n```python\n{code}```\n{words}"


class FakeModel:
    """Gives scripted answers, and remembers what it was asked."""

    def __init__(self, *replies: str | BaseException | Reply) -> None:
        self.replies = list(replies)
        self.asked = []

    def __call__(self, model: str, messages: list[dict], **options) -> Reply:
        self.asked.append({"messages": messages, **options})
        reply = self.replies.pop(0)
        if isinstance(reply, BaseException):
            raise reply
        return reply if isinstance(reply, Reply) else Reply(reply)

    def ask(self, messages: list[dict], **options) -> Reply:
        return self("test-model", messages, **options)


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

    def test_the_worked_example_follows_the_rules(self) -> None:
        steps = [manager.tidy(step) for step in manager.EXAMPLE["steps"]]
        self.assertEqual(manager.step_problems(steps), [])
        code = "def total_pay(hours, rate):\n    return round(sum(hours) * rate, 2)\n\n\nif __name__ == '__main__':\n    print(f'You earned ${total_pay([float(part) for part in input().split()], float(input())):.2f}')\n"
        for step in steps:
            for result in review.run_checks({"pay.py": code}, [{**check, "files": step["files"]} for check in step["checks"]]):
                self.assertIsNone(result["problem"])

    def test_the_manager_gets_one_chance_to_correct_its_steps(self) -> None:
        def steps(gives: str) -> str:
            return json.dumps({"steps": [{"title": "Add", "kind": "change", "files": ["calc.py"], "goal": "Write add.", "calls": [{"call": gives, "gives": "5"}], "runs": []}]})
        engine = self.open(PLAN, steps("add"), steps("add(2, 3)"))
        engine.start_project("Calc")
        engine.brainstorm("calc", "a calculator")
        engine.approve_plan("calc")
        drafted, problems = engine.draft("calc")
        self.assertEqual(problems, [])
        self.assertEqual(drafted[0]["agent"], "builder")  # The file does not exist yet, whatever the model called it.
        self.assertIn("add is not a Python call", self.model.asked[2]["messages"][-1]["content"])
        self.assertEqual(engine.tasks("calc"), [])

    def test_small_slips_in_checks_are_repaired(self) -> None:
        step = manager.tidy({"title": "x", "kind": "new", "files": ["a.py"], "goal": "y", "calls": [{"call": "greet('Sam')", "gives": "Hi Sam"}, {"call": "ok(1)", "gives": "true"}, {"call": "save(1)", "gives": "null"}, {"call": "ok('')", "gives": "None"}],
                             "runs": [{"typed": ["python a.py", "Sam"], "prints": '"Hi Sam"'}]})
        self.assertEqual(step["checks"], [{"call": "greet('Sam')", "gives": "'Hi Sam'"}, {"call": "ok(1)", "gives": "True"}, {"call": "ok('')", "gives": "None"}, {"typed": ["Sam"], "prints": "Hi Sam"}])


    def test_broken_answers_are_told_apart_from_plain_words(self) -> None:
        for text in ("Hi Sam", "[D] Buy milk", "don't stop", "(none)", "$5.00"):
            self.assertEqual(ast.literal_eval(manager.literal(text)), text)
        for text in ('{"tip": 3.75}"}, {', "['Buy milk', 'Get", "[1, 2", '"Hi'):
            self.assertIn("not a Python value", manager.check_problem({"call": "f(1)", "gives": manager.literal(text)}))

    def test_one_bad_check_does_not_waste_a_good_step(self) -> None:
        def steps(*gives: str) -> str:
            return json.dumps({"steps": [{"title": "Add", "kind": "new", "files": ["calc.py"], "goal": "Write add.", "calls": [{"call": "add(2, 3)", "gives": give} for give in gives], "runs": []}]})
        good, bad = manager.draft_steps(FakeModel(*[steps("5", "[5")] * 2).ask, "x", {}), manager.draft_steps(FakeModel(*[steps("[5")] * 2).ask, "x", {})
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
        self.assertIn("add(2, 3) gave -1, but it should give 5.", self.model.asked[1]["messages"][-1]["content"])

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

    def test_the_player_can_retire_a_check_from_an_earlier_step(self) -> None:
        engine = self.ready(answer(GOOD), steps=[ADD, ADD | {"checks": [{"call": "add(2, 3)", "gives": "6"}]}])
        engine.accept(engine.work("calc")["id"])
        self.model.replies = [answer("def add(a, b):\n    return a + b + 1\n")] * 4
        engine.work("calc")
        self.assertEqual([(row["name"], bool(row["problem"])) for row in engine.task(2)["report"]["checks"]], [("add(2, 3) gives 6", False), ("add(2, 3) gives 5", True), ("add(0, 0) gives 0", True)])
        engine.drop_check(2, 1)
        engine.drop_check(2, 1)
        self.assertEqual((engine.task(2)["state"], engine.task(1)["checks"]), ("needs you", []))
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
        self.assertEqual(self.model.asked[0]["longest"], 800)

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
        self.model.replies = [answer(PROGRAM.replace("a + b", "5")), answer(PROGRAM)]
        task = engine.work("calc")
        self.assertEqual((task["report"]["verdict"], task["report"]["fixes"]), ("passed", 1))
        self.assertIn("This worked before and is broken now. add(0, 0) gave 5", self.model.asked[2]["messages"][-1]["content"])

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
            seen.append(sum(state in BUSY for state in engine.agents().values()))
            if event["state"] == "working":
                for blocked in (lambda: engine.work("calc"), lambda: engine.brainstorm("calc", "more")):
                    with self.assertRaises(Refused):
                        blocked()
        engine.listen = watch
        engine.accept(engine.work("calc")["id"])
        engine.accept(engine.work("calc")["id"])
        self.assertEqual(max(seen), 1)
        self.assertEqual(set(engine.agents().values()), {"idle"})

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


    def test_a_problem_the_player_finds_becomes_a_check(self) -> None:
        engine = self.ready(answer(GOOD))
        engine.work("calc")
        self.model.replies = [json.dumps({"calls": [{"call": "add('a', 1)", "gives": "a1"}, {"call": "add(1, 1)", "gives": "2"}, {"call": "add(", "gives": "2"}], "runs": []})]
        checks = engine.checks_for(1, "it breaks when I add a word")
        self.assertEqual([check["call"] for check in checks], ["add('a', 1)"])  # add(1, 1) works already, so it would prove nothing.
        engine.reject(1, "it breaks when I add a word", checks)
        self.model.replies = [answer(GOOD, "I fixed it."), answer("def add(a, b):\n    return a + b if type(a) == type(b) else f'{a}{b}'\n")]
        task = engine.work("calc")
        self.assertEqual((task["report"]["verdict"], task["report"]["fixes"], len(task["checks"])), ("passed", 1, 3))
        self.assertRegex(self.model.asked[-2]["messages"][1]["content"], r"(?s)these fail now:.*TypeError: can only concatenate")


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

    def test_problems_are_explained_without_temporary_paths(self) -> None:
        cases = {
            "gave 3": ("def f(a):\n    return a\n", {"call": "f(3)", "gives": "4"}),
            "f is missing from calc.py": ("def g(a):\n    return a\n", {"call": "f(3)", "gives": "4"}),
            "ZeroDivisionError": ("def f(a):\n    return a / 0\n", {"call": "f(3)", "gives": "4"}),
            "SyntaxError": ("def f(a:\n", {"call": "f(3)", "gives": "4"}),
            "as soon as it is imported": ("x = input()\n", {"call": "f(3)", "gives": "4"}),
            "asked for more typing": ("input()\ninput()\n", {"typed": ["1"], "prints": "4"}),
            "printed too much": ("while True:\n    print('x' * 100)\n", {"typed": [], "prints": "4"}),
            "stopped suddenly": ("import os\nos._exit(0)\n", {"typed": [], "prints": "4"}),
        }
        for words, (code, check) in cases.items():
            with self.subTest(words):
                problem = self.run_one(code, **check)
                self.assertIn(words, problem)
                self.assertNotIn(tempfile.gettempdir(), problem)

    def test_numbers_match_by_value_and_only_whole(self) -> None:
        for expected, printed, fine in (("$30.0", "Each: $30.00", True), ("20", "Tip 20.0%", True), ("28.75", "28.750.", True), ("5", "Total: 25", False),
                                        ("5", "Total: 5.5", False), ("30", "Total: 30.05", False), ("Done 5", "Done 5.", True), ("100", "It is 1.100", False), ("a.b", "axb", False)):
            with self.subTest(expected=expected, printed=printed):
                self.assertEqual(self.run_one(f"print({printed!r})\n", typed=[], prints=expected) is None, fine)

    def test_checks_cannot_change_each_other(self) -> None:
        code = "seen = []\n\n\ndef count(a):\n    seen.append(a)\n    open('saved.txt', 'a').write('x')\n    return len(seen) + len(open('saved.txt').read())\n"
        results = review.run_checks({"calc.py": code}, [{"files": ["calc.py"], "call": "count(1)", "gives": "2"}] * 2)
        self.assertEqual([result["problem"] for result in results], [None, None])

    def test_the_file_that_starts_the_program_is_the_one_that_runs(self) -> None:
        files = {"data.py": "NAME = 'Sam'\n", "app.py": "from data import NAME\n\nif __name__ == '__main__':\n    print('Hi', NAME)\n"}
        self.assertIsNone(review.run_checks(files, [{"files": ["data.py", "app.py"], "typed": [], "prints": "Hi Sam"}])[0]["problem"])

    def test_the_change_list_comes_from_the_code(self) -> None:
        changes = review.compare({"a.py": "def f():\n    return 1\n\n\ndef g():\n    return 1\n"}, {"a.py": "def f():\n    return 2\n\n\ndef h():\n    return 1\n", "b.py": "X = 1\n"})
        self.assertEqual([changes[key] for key in ("added", "changed", "removed", "other")], [["a.py: h"], ["a.py: f"], ["a.py: g"], ["b.py is a new file"]])
        self.assertEqual(review.compare({"a.py": "x = 1\n"}, {"a.py": "x = 1  # one\n"})["other"], ["a.py only changed its comments or spacing"])
        self.assertEqual(review.false_claims("I did not change play() and `main` stays the same.", {}, {"a.py": "x = 1\n"}), [])


class OllamaClient(unittest.TestCase):
    def serve(self, status: int, *lines: dict) -> None:
        test = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                test.sent = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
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

    def test_a_prompt_that_would_be_cut_is_refused(self) -> None:
        with self.assertRaisesRegex(ModelError, "too much code"):
            ollama.chat("m", [{"role": "user", "content": "x" * 30_000}])


class Terminal(EngineCase):
    def test_a_whole_project_from_idea_to_undo(self) -> None:
        steps = {"steps": [
            {"title": "Add two numbers", "kind": "new", "files": ["calc.py"], "goal": "Write add(a, b).", "calls": [{"call": "add(2, 3)", "gives": "5"}], "runs": []},
            {"title": "Ask for two numbers", "kind": "change", "files": ["calc.py"], "goal": "Add main().", "calls": [], "runs": [{"typed": ["2", "3"], "prints": "Total: 5"}]},
        ]}
        problem = {"calls": [{"call": "add(None, 1)", "gives": "1"}], "runs": []}
        fixed = GOOD.replace("a + b", "(a or 0) + b")
        engine = self.open(PLAN, json.dumps(steps), answer(GOOD, "I added subtract()."), json.dumps(problem), answer(fixed), answer(PROGRAM.replace(GOOD, fixed)))
        typed = ["Calc", "a calculator", "yes", "yes", "yes", "treat None as 0", "yes", "yes", "yes", "undo", ""]
        with mock.patch("builtins.input", side_effect=typed), redirect_stdout(io.StringIO()) as screen:
            terminal.play(engine)
        shown = screen.getvalue()
        for words in ("not in a sandbox", "WARNING: it says it worked on subtract", "pass 1. Typing 2, 3 prints 'Total: 5'", "(from an earlier step)", "pass 2. add(None, 1) gives 1", "Undone: Ask for two numbers"):
            self.assertIn(words, shown)
        self.assertLess(shown.index("+def add"), shown.index("not verified"))
        self.assertEqual(engine.code("calc").files(), {"calc.py": fixed})


if __name__ == "__main__":
    unittest.main()
