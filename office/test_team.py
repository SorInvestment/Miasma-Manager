import contextlib
import json
import tempfile
import threading
import time
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from unittest import mock

from engine import ollama
from engine.manager import SCREEN
from engine.ollama import ModelError
from engine.page import find_browsers
from engine.project import Refused
from engine.test_engine import ADD, BAD, GOOD, PLAN, PROGRAM, FakeModel, answer, written_calls, written_screen
from engine.test_pages import ADDS_NOTE, IDEA, PICKED, STEP

from .team import ANYTIME, IN_TURN, Team, readable

STEPS = json.dumps({"steps": [
    {"title": "Add two numbers", "kind": "new", "files": ["calc.py"], "goal": "Write add(a, b)."},
    {"title": "Ask for two numbers", "kind": "change", "files": ["calc.py"], "goal": "Add main(). It asks for both."},
]})
CHECKS = written_calls(("add(2, 3)", "5")), written_screen("First: <2>", "Second: <3>", "Total: 5")


class TeamCase(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        ready = mock.patch.object(ollama, "check_ready")
        self.check_ready = ready.start()
        self.addCleanup(ready.stop)

    def open(self, *replies) -> Team:
        """An office whose model gives scripted answers, one word at a time. A lock as an answer waits until it is released."""
        self.model = FakeModel(*replies)

        def chat(*args, on_text, **options):
            if isinstance(self.model.replies[0], type(threading.Event())):
                on_text("Thinking about ")
                self.model.replies.pop(0).wait(10)
            reply = self.model(*args, **options)
            for word in reply.text.split(" "):
                on_text(f"{word} ")
            return reply
        self.team = Team(self.folder, chat)
        return self.team

    def do(self, action: str, **body) -> dict | None:
        """Do something for the project that is open, and wait until nobody is working."""
        reply = self.team.do(action, body if action in ("new", "agent") else {"project": self.team.opened, **body})
        self.wait()
        return reply

    def wait(self) -> None:
        end = time.monotonic() + 120  # A step on a page opens the browser several times, and a laptop that does more than that takes long.
        while self.team.job:
            self.assertLess(time.monotonic(), end, "nobody finished")
            time.sleep(0.005)

    @property
    def project(self) -> dict:
        return self.team.status()["open"]

    def states(self) -> list[str]:
        return [task["state"] for task in self.project["tasks"]]

    def built(self, *replies, steps: list[dict] = [ADD]) -> Team:
        """An office with one project that is allowed to run code, and the first step done as far as it goes alone."""
        team = self.open(PLAN, *replies)
        self.do("new", title="Calc", text="a calculator")
        team.engine.approve_plan("calc")
        team.engine.approve_steps("calc", steps)
        self.do("allow")
        return team


class Flow(TeamCase):
    def test_a_whole_project_from_idea_to_undo(self) -> None:
        team = self.open(PLAN, STEPS, *CHECKS, answer(GOOD), answer(PROGRAM))
        self.assertIsNone(team.status()["open"])
        self.do("new", title="Calc", text=" a calculator ")
        self.assertEqual((self.project["plan"], self.project["approved"], self.project["people"]["manager"]), (PLAN, False, "needs you"))
        self.do("approve")
        self.assertEqual(self.project["history"][1]["text"], "Working out how to test step 2 of 2: Ask for two numbers")
        steps = self.project["draft"]["steps"]
        self.assertEqual([step["title"] for step in steps], ["Add two numbers", "Ask for two numbers"])
        self.assertEqual((steps[0]["checks"], steps[0]["screen"]), (["add(2, 3) gives 5"], ""))
        self.assertEqual((steps[1]["goal"], steps[1]["screen"]), ("Add main(). It asks for both.", "First: <2>\nSecond: <3>\nTotal: 5"))
        self.do("build")
        self.assertEqual((self.states(), self.project["draft"], len(self.model.asked)), (["waiting", "waiting"], None, 4))
        self.do("allow")
        task = self.project["tasks"][0]
        self.assertEqual((task["state"], task["report"]["verdict"], self.project["people"]["builder"]), ("needs you", "passed", "needs you"))
        self.do("decide", task=1, choice="accept")  # The next step starts by itself.
        self.assertEqual(self.states(), ["done", "needs you"])
        report = self.project["tasks"][1]["report"]
        self.assertEqual(([check["name"] for check in report["checks"]], report["still"]), (["Typing 2, 3 prints 'Total: 5'"], 1))
        self.assertEqual(self.do("try_out", typed=["4", "5"], seed=1)["tried"]["screen"], "<4>\n<5>\nTotal: 9\n")
        self.do("decide", task=2, choice="accept")
        self.assertEqual((self.states(), self.project["program"], self.project["undo"]), (["done", "done"], "calc.py", "Ask for two numbers"))
        self.assertEqual(set(self.project["people"].values()), {"idle"})
        self.do("undo")
        self.assertEqual((self.states(), self.project["undo"]), (["done", "undone"], "Add two numbers"))
        self.assertEqual(self.project["history"][0]["text"], "You undid: Ask for two numbers")

    def test_the_team_works_alone_until_the_player_is_back(self) -> None:
        team = self.open(PLAN, STEPS, *CHECKS, answer(GOOD), answer(PROGRAM))
        self.do("new", title="Calc", text="a calculator")
        self.do("approve")
        self.do("build", alone=True)
        self.assertEqual((self.states(), self.project["shift"]), (["waiting", "waiting"], False))
        with mock.patch("office.team.awake", wraps=contextlib.nullcontext) as awake:
            self.do("allow", alone=True)
        awake.assert_called_once()
        self.assertEqual((self.states(), self.project["shift"], self.project["current"]), (["needs you", "needs you"], False, 1))
        self.assertEqual(team.engine.code("calc").files(), {})
        self.do("decide", task=1, choice="accept")
        self.assertEqual((self.states(), self.project["current"]), (["done", "needs you"], 2))
        self.do("decide", task=2, choice="accept")
        self.assertEqual(self.states(), ["done", "done"])

    def test_a_shift_that_was_cut_off_goes_on_when_the_office_opens(self) -> None:
        self.open(PLAN, STEPS, *CHECKS, answer(GOOD), ModelError("Ollama stopped answering."))
        self.do("new", title="Calc", text="a calculator")
        self.do("approve")
        self.do("build")
        self.do("allow", alone=True)
        self.assertEqual((self.states(), self.project["shift"], self.team.trouble), (["needs you", "waiting"], True, "Ollama stopped answering."))
        self.open(answer(PROGRAM))
        self.wait()
        self.assertEqual((self.states(), self.project["shift"]), (["needs you", "needs you"], False))

    def test_stopping_ends_a_shift(self) -> None:
        hold = threading.Event()
        team = self.open(PLAN, STEPS, *CHECKS, answer(GOOD), hold, answer(PROGRAM))
        self.do("new", title="Calc", text="a calculator")
        self.do("approve")
        self.do("build")
        team.do("allow", {"project": "calc", "alone": True})
        while self.states() != ["needs you", "working"]:
            time.sleep(0.005)
        team.do("stop", {})
        hold.set()
        self.wait()
        self.assertEqual((self.states(), self.project["shift"]), (["needs you", "waiting"], False))
        self.assertIn("You stopped the shift. 1 finished, 0 stuck, and 1 not started.", [event["text"] for event in self.project["history"]])

    def test_no_code_runs_before_the_player_allows_it(self) -> None:
        self.open(PLAN, STEPS, *CHECKS, answer(GOOD))
        with mock.patch("engine.core.run_checks") as run, mock.patch("engine.review.run_checks") as run_program:
            self.do("new", title="Calc", text="a calculator")
            self.do("approve")
            self.do("build")
            self.do("work")
            with self.assertRaisesRegex(Refused, "Allow"):
                self.do("try_out", typed=[], seed=1)
        run.assert_not_called()
        run_program.assert_not_called()
        self.assertEqual(self.states(), ["waiting", "waiting"])

    def test_steps_can_be_changed_left_out_and_asked_for_again(self) -> None:
        self.open(PLAN, STEPS, *CHECKS, written_screen("First: <2>", "Second: <3>", "Sum: 5"), STEPS, *CHECKS)
        self.do("new", title="Calc", text="a calculator")
        self.do("approve")
        self.do("change", step=2, text="call it Sum")
        self.assertEqual(self.project["draft"]["steps"][1]["screen"], "First: <2>\nSecond: <3>\nSum: 5")
        self.do("rewrite", step=2, text="First: <2>\nSecond: <3>\n2 + 3 = 5")
        self.assertEqual((self.project["draft"]["steps"][1]["screen"], len(self.model.asked)), ("First: <2>\nSecond: <3>\n2 + 3 = 5", 5))
        self.do("drop", step=2)
        self.assertEqual(len(self.project["draft"]["steps"]), 1)
        self.do("steps", text="ask nicely")
        self.assertEqual(len(self.project["draft"]["steps"]), 2)
        self.assertIn("ask nicely", self.model.asked[-3]["messages"][1]["content"])

    def test_a_problem_gets_a_check_before_anyone_fixes_it(self) -> None:
        fixed = GOOD.replace("a + b", "(a or 0) + b")
        self.built(answer(GOOD), written_calls(("add(None, 1)", "2")), written_calls(("add(None, 1)", "1")), answer(fixed))
        with self.assertRaisesRegex(Refused, "Say what is wrong first"):
            self.do("send", task=1, proof=True)
        self.do("problem", task=1, text="None must count as 0")
        self.assertEqual((self.states(), self.project["tasks"][0]["draft"], self.project["people"]["manager"]),
                         (["needs you"], {"why": "None must count as 0", "checks": ["add(None, 1) gives 2"]}, "needs you"))
        self.do("problem", task=1, text="that makes 1")
        self.assertEqual(self.project["tasks"][0]["draft"], {"why": "None must count as 0", "checks": ["add(None, 1) gives 1"]})
        self.do("send", task=1, proof=True)
        task = self.project["tasks"][0]
        self.assertEqual((task["state"], task["note"], task["draft"], len(task["report"]["checks"])), ("needs you", "None must count as 0", None, 3))

    def test_a_problem_without_a_check_is_the_players_choice(self) -> None:
        self.built(answer(GOOD), *[written_calls(("add(1, 1)", "2"))] * 2, answer(GOOD.replace("a + b", "b + a")))
        self.do("problem", task=1, text="make it nicer")
        self.assertEqual((self.project["tasks"][0]["draft"]["checks"], len(self.model.asked)), ([], 4))
        self.do("prove", task=1, text="add('a', 1) gives 'a1'", screen=False)
        self.assertEqual((self.project["tasks"][0]["draft"]["checks"], len(self.model.asked)), (["add('a', 1) gives 'a1'"], 4))
        self.do("send", task=1, proof=False)
        self.assertEqual((self.project["tasks"][0]["note"], len(self.model.asked)), ("make it nicer", 5))

    def test_the_player_reads_what_a_game_really_shows(self) -> None:
        play = {"title": "Play", "agent": "builder", "files": ["calc.py"], "goal": f"Write main().\n\n{SCREEN}\nGuess: <4>\nRight!", "checks": [{"typed": ["4"], "prints": "", "picks": []}]}
        self.built(answer("import random\nprint('Right!' if int(input('Guess: ')) == random.randint(1, 1) else 'Wrong!', input('Again? '))\n"), steps=[play])
        step = readable(play | {"goal": f"Write main().\n\nThe approved plan:\n\n{PLAN}\n\n{SCREEN}\nGuess: <4>\nRight!"}, PLAN)
        self.assertEqual((step["goal"], step["differs"], step["screen"], step["checks"]), ("Write main().", True, "Guess: <4>\nRight!", ["Typing 4 causes no error"]))
        [task] = self.project["tasks"]
        self.assertEqual((task["state"], task["screen"]), ("needs you", "Guess: <4>\n(The computer picks 1.)\nAgain?"))

    def test_a_stuck_agent_can_be_helped(self) -> None:
        wrong = ADD | {"checks": [*ADD["checks"], {"call": "add(1, 1)", "gives": "3"}]}
        team = self.built(*[answer(GOOD)] * 4, answer(BAD), steps=[wrong])
        report = self.project["tasks"][0]["report"]
        self.assertEqual((self.states(), [check["suspect"] for check in report["checks"]]), (["stopped"], [False, False, True]))
        self.assertEqual(self.project["people"]["builder"], "needs you")
        self.do("wrong", task=1, check=report["checks"][2]["number"])
        self.assertEqual((self.states(), len(self.model.asked)), (["needs you"], 5))
        team.engine.update("tasks", 1, state="stopped")
        self.model.replies = [answer(GOOD.replace("a + b", "b + a"))]
        self.do("problem", task=1, text="put b first")
        self.assertEqual((self.states(), self.project["tasks"][0]["note"]), (["needs you"], "put b first"))

    def test_the_player_says_which_way_is_right(self) -> None:
        menu = 'def add(a, b):\n    return a + b\n\n\nif __name__ == "__main__":\n    choice = input("Choose: ")\n    print(add(1, 1) if choice == "1" else f"{choice} is not an option.\\nBye.")\n    input("Press Enter.")\n'
        larger = menu.replace("a + b", "a + b + 1").replace("    print(", '    if choice == "2":\n        choice = input("Which one? ")\n    print(')
        steps = [ADD | {"checks": [*ADD["checks"], *({"typed": ["2"], "prints": line} for line in ("2 is not an option.", "Bye.")), {"typed": ["3"], "prints": "3 is not an option."}]},
                 ADD | {"title": "Ask twice", "checks": [{"typed": ["2", "1"], "prints": "3"}]}]
        self.built(answer(menu), answer(larger), steps=steps)
        self.do("decide", task=1, choice="accept")
        report = self.project["tasks"][1]["report"]
        self.assertEqual((self.states(), report["asks"], report["still"], self.project["people"]["upgrader"]), (["done", "stopped"], True, 1, "needs you"))
        self.assertEqual(report["sides"], [
            {"was": "Choose: <2>\n2 is not an option.\nBye.\nPress Enter.", "now": "Choose: <2>\nWhich one? "},
            {"was": "add(2, 3) gives 5\nadd(0, 0) gives 0", "now": "add(2, 3) gives 6\nadd(0, 0) gives 1"},
        ])
        self.model.replies = [answer(larger)]
        self.do("decide", task=2, choice="again")  # The agent goes on by itself.
        self.assertEqual((self.states(), self.project["tasks"][1]["tries"], self.project["tasks"][1]["report"]["again"]), (["done", "stopped"], 2, True))
        self.do("decide", task=2, choice="replace")
        report = self.project["tasks"][1]["report"]
        self.assertEqual((self.states(), [bool(check["replaced"]) for check in report["checks"]], report["still"], report["sides"]), (["done", "needs you"], [False, True, True, True, True], 1, []))
        self.assertEqual({check["screen"] for check in report["checks"]}, {""})
        self.do("decide", task=2, choice="accept")
        self.team.engine.queue("calc", **ADD | {"checks": [{"call": "add(1, 1)", "gives": "3"}]})
        self.do("work")
        report = self.project["tasks"][2]["report"]
        self.assertEqual(([check["name"] for check in report["checks"]], report["still"]), (["add(1, 1) gives 3"], 2))

    def test_only_real_choices_work(self) -> None:
        team = self.built(answer(GOOD))
        for action, body in (("decide", {"task": 1, "choice": "undo"}), ("run", {}), ("__init__", {}), ("status", {}), ("open", {"project": "other"}), ("change", {"step": 1, "text": "x"})):
            with self.subTest(action), self.assertRaises(Refused):
                team.do(action, {"project": "calc", **body})
        self.assertEqual(team.opened, "calc")
        self.assertTrue(all(callable(getattr(team, name)) for name in ANYTIME + IN_TURN))


@unittest.skipUnless(find_browsers(), "This needs Edge, Chrome, or Chromium.")
class Pages(TeamCase):
    """A project that runs as a page. The browser is real."""

    def test_a_page_from_idea_to_one_file(self) -> None:
        team = self.open(PLAN, PLAN, PLAN, STEP, *PICKED, ADDS_NOTE)
        self.do("new", title="Money", text=IDEA)
        self.assertTrue(self.project["page"])
        self.do("switch", start="terminal")
        self.assertEqual((self.project["page"], "sandbox" in self.project["permission"]), (False, True))
        self.do("switch", start="tracker")
        self.assertIn("locked in", self.project["permission"])
        self.do("approve")
        self.assertEqual(self.states(), ["start"])
        self.assertEqual([field["name"] for field in self.project["form"]], ["Amount", "Category", "Date", "Note"])
        with self.assertRaisesRegex(Refused, "does this already"):
            self.do("pick", step=1, kind="keep", about={})
        with self.assertRaisesRegex(Refused, "limit as a number"):
            self.do("pick", step=1, kind="words", about={"words": "Over", "when": "total", "limit": "a lot"})
        self.do("build")
        self.do("allow")
        self.assertEqual(self.states(), ["start", "needs you"])
        self.assertFalse(self.do("open_page")["opened"]["keeps"])
        team.do("save_page", {"project": "money", "saved": {"entries": "[1]"}})
        self.do("decide", task=2, choice="accept")
        self.assertEqual(self.do("open_page")["opened"]["saved"], {})
        team.do("save_page", {"project": "money", "saved": {"entries": "[2]"}})
        opened = self.do("open_page")["opened"]
        self.assertEqual((opened["keeps"], opened["saved"], "id=\"note\"" in opened["page"]), (True, {"entries": "[2]"}, True))
        self.assertIn("id=\"note\"", Path(self.do("export")["file"]).read_text(encoding="utf-8"))

    def test_the_player_sees_what_the_plan_leaves_out(self) -> None:
        self.open(PLAN, PLAN, PLAN)
        self.do("new", title="Money", text=f"{IDEA} It warns me above 750 dollars.")
        self.assertEqual(self.project["lost"], ["It warns me above 750 dollars."])
        self.do("switch", start="terminal")
        self.assertEqual(self.project["lost"], [])

    def test_a_mistake_on_the_page_becomes_a_step_for_the_fixer(self) -> None:
        self.open(PLAN, STEP, *PICKED, ADDS_NOTE)
        self.do("new", title="Money", text=IDEA)
        self.do("approve")
        self.do("build")
        self.do("allow")
        self.do("decide", task=2, choice="accept")
        with self.assertRaisesRegex(Refused, "fewer steps"):
            self.do("show_wrong", saved={}, now=0, steps=[{"do": "see", "text": "x"}], words="x", shown=True)
        asked = len(self.model.asked)
        self.do("show_wrong", saved={}, now=1_800_000_000_000, steps=[{"do": "reload"}], words="Nothing here yet", shown=True)
        [step] = self.project["draft"]["steps"]
        self.assertEqual((step["agent"], len(step["checks"]), len(self.model.asked)), ("fixer", 1, asked))


class Background(TeamCase):
    def test_the_player_can_read_along_and_stop(self) -> None:
        gate = threading.Event()
        team = self.built(answer(GOOD))
        self.do("decide", task=1, choice="accept")
        team.engine.approve_steps("calc", [ADD | {"title": "Again", "checks": [{"call": "add(1, 1)", "gives": "3"}]}])
        self.model.replies = [gate, answer(GOOD)]
        team.do("work", {"project": "calc"})
        while not team.job["text"]:
            time.sleep(0.005)
        busy = team.status()
        self.assertEqual((busy["busy"]["text"], busy["busy"]["stopping"]), ("Thinking about ", False))
        self.assertEqual(busy["open"]["people"], {"builder": "idle", "fixer": "idle", "upgrader": "working", "manager": "idle", "reviewer": "idle"})
        for action in IN_TURN:
            with self.subTest(action), self.assertRaisesRegex(Refused, "take turns"):
                team.do(action, {"project": "calc"})
        team.do("stop", {})
        self.assertTrue(team.status()["busy"]["stopping"])
        gate.set()
        self.wait()
        self.assertEqual(self.states(), ["done", "waiting"])
        self.assertIn("You stopped it", team.trouble)
        team.do("stop", {})  # Nobody is working, so there is nothing to stop.

    def test_trouble_is_shown_until_the_next_try(self) -> None:
        team = self.open(ModelError("Ollama stopped answering."), PLAN)
        self.do("new", title="Calc", text="a calculator")
        self.assertEqual((team.status()["trouble"], self.project["plan"], self.project["people"]["manager"]), ("Ollama stopped answering.", None, "idle"))
        self.do("plan", text="a calculator")
        self.assertEqual((team.status()["trouble"], self.project["plan"]), ("", PLAN))

    def test_a_crash_never_leaves_the_team_looking_busy(self) -> None:
        team = self.open(ZeroDivisionError())
        with redirect_stderr(StringIO()) as printed:
            self.do("new", title="Calc", text="a calculator")
        self.assertIn("ZeroDivisionError", printed.getvalue())
        self.assertIn("terminal window", team.status()["trouble"])

    def test_nothing_is_lost_if_the_model_is_missing(self) -> None:
        team = self.open()
        self.check_ready.side_effect = ModelError("Download the AI model first.")
        with self.assertRaisesRegex(ModelError, "Download"):
            self.do("new", title="Calc", text="a calculator")
        self.assertEqual(team.engine.projects(), [])
        with self.assertRaisesRegex(Refused, "Type something"):
            self.do("new", title="Calc", text="  ")

    def test_closing_the_office_keeps_everything(self) -> None:
        self.open(PLAN, STEPS, *CHECKS)
        self.do("new", title="Calc", text="a calculator")
        self.do("approve")
        before = self.project
        self.open(answer(GOOD))
        self.assertEqual(self.project, before)
        self.do("build")
        self.do("allow")
        self.assertEqual(self.states(), ["needs you", "waiting"])

    def test_the_record_holds_every_word(self) -> None:
        team = self.built(answer(BAD, "I added add()."), answer(GOOD))
        (task,) = team.do("agent", {"agent": "builder"})["record"]
        self.assertEqual((task["title"], task["project"], task["tries"], task["state"]), ("Add two numbers", "Calc", 2, "needs you"))
        self.assertEqual([reply["text"] for reply in task["answers"]], [answer(BAD, "I added add()."), answer(GOOD)])
        self.assertEqual(team.do("agent", {"agent": "fixer"})["record"], [])


if __name__ == "__main__":
    unittest.main()
