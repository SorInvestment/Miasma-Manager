"""Steps that go on without the player, and plans with more than one part."""
import json
import subprocess
import sys
import unittest
from unittest import mock

from . import awake, shift
from .core import Engine
from .features import make_check, read_form
from .project import PAGE, Refused, merge
from .test_pages import START, PageCase

FORM = read_form(START)
SHOW_LIST = START["script.js"][START["script.js"].index("function showList"):START["script.js"].index("function total(")].strip()
SHOW_TOTALS = START["script.js"][START["script.js"].index("function showTotals"):START["script.js"].index("function show()")].strip()
CANT = "I can't do that."
NO_HALF = json.dumps({"title": "", "goal": ""})


def script(code: str) -> str:
    return f"FILE: script.js\n```javascript\n{code}\n```\nDone."


def step(title: str, words: str, when: str = "entries", **more) -> dict:
    return {"title": title, "agent": "upgrader", "files": PAGE, "goal": f"The page says '{words}'.", "checks": [make_check("words", FORM, words=words, when=when, **more)]}


NAME = step("A name", "My coins")
EMPTY = step("An empty list", "Nothing here yet", "empty")
CAREFUL = step("A warning", "Careful", "total", limit="50")
SLOWER = step("A second warning", "Slow down", "total", limit="60") | {"goal": "Next to the word Careful, the page says 'Slow down' above $60."}
NAMED = f"FILE: index.html\n```html\n{START['index.html'].replace('<h1>My expenses', '<h1>My coins')}```\nDone."
EMPTIED = script(SHOW_LIST.replace("makeRow));", "makeRow));\n  if (!entries.length) find('list').textContent = 'Nothing here yet';"))
WARNED = SHOW_TOTALS.replace("makeLine));", "makeLine));\n  if (total(entries) > 50) find('totals').append(makeLine('Careful'));")
WARNS, SLOWS = script(WARNED), script(WARNED.replace("append(makeLine('Careful'))", "append(makeLine('Careful'), makeLine(total(entries) > 60 ? 'Slow down' : ''))"))


class Plans(unittest.TestCase):
    def test_a_big_plan_is_built_in_parts(self) -> None:
        plan = "## Goal\nA page.\n\n## Features\n{}\n\n## Done when\n- It works."
        for count, sizes in ((1, []), (4, []), (5, [2, 3]), (9, [3, 3, 3]), (12, [4, 4, 4])):
            names = [f"Thing {number}" for number in range(count)]
            found = shift.parts(plan.format("\n".join(f"- {name}" for name in names)))
            self.assertEqual([len(part) for part in found], sizes)
            self.assertIn(sum(found, []), (names, []))

    def test_a_list_in_an_idea_becomes_the_features_word_for_word(self) -> None:
        idea = "It should do this:\n- While it is empty, the page shows: Nothing here yet\n2) A button called **Oldest first** that\n  sorts it\nNice to have:\n* A note\nIt also shows a total.\nThanks a lot!"
        wishes = ["While it is empty, the page shows: Nothing here yet", "A button called Oldest first that sorts it", "A note", "It also shows a total."]
        self.assertEqual(shift.listed(idea), wishes)
        self.assertEqual((shift.listed("A list for my bills. It has a total."), shift.listed("Only this:\n- A total")), ([], []))
        plan = shift.with_features("## Goal\nA page.\n\n## Features\n- Sorting\n\n## Done when\n- It works.", wishes)
        self.assertEqual((shift.features(plan), plan[:16], plan[-26:]), (wishes, "## Goal\nA page.\n", "\n\n## Done when\n- It works."))
        self.assertEqual(shift.with_features("No plan.", wishes), "No plan.")

    def test_what_the_plan_leaves_out(self) -> None:
        def lost(*talk: str) -> list[str]:
            return shift.lost([{"content": text} for text in talk])
        idea = "I track what I spend. A button called Oldest first sorts it. It warns me above 1,000 dollars. It says \"well done\" on Sunday."
        plan = "## Goal\nA page.\n\n## Features\n- A button called Oldest first sorts it.\n- A warning above $1000\n- It says well done on Sunday."
        self.assertEqual(lost(idea, plan), [])
        self.assertEqual(lost(idea, plan.replace("Oldest first", "oldest first").replace("1000", "100")), ["A button called Oldest first sorts it.", "It warns me above 1,000 dollars."])
        self.assertEqual(lost(idea, plan, "Call the button Old.", plan.replace("Oldest first", "Old").replace("1000", "")), ["A button called Oldest first sorts it.", "A warning above $1000"])
        self.assertEqual(lost(idea, plan, "Call it Coins.", plan), ["Call it Coins."])
        self.assertEqual(lost(idea, plan, "Leave out the warning about Rent.", plan), [])

    def test_what_a_step_needs(self) -> None:
        first, second = CAREFUL | {"id": 7}, NAME | {"id": 8}
        self.assertEqual((shift.needs(SLOWER, [first, second]), shift.needs(EMPTY, [first, second])), ([7], []))
        shop = step("A shop", "x") | {"id": 9, "checks": [make_check("field", FORM, new={"name": "Shop", "type": "text"})]}
        self.assertEqual((shift.needs(step("Totals", "x") | {"goal": "It adds up each shop."}, [shop]), shift.needs(step("More", "x") | {"goal": "Go shopping."}, [shop])), ([9], []))


class Merging(unittest.TestCase):
    def test_a_change_moves_to_newer_files(self) -> None:
        base = {"a": "1\n2\n3\n4\n5\n", "b": "x\n"}
        self.assertEqual(merge({"a": "0\n2\n3\n4\n5\n", "b": "y\n"}, base, base | {"a": "1\n2\n3\n4\n6\n"}), {"a": "0\n2\n3\n4\n6\n", "b": "y\n"})
        self.assertEqual(merge(base, base, {"a": "new"}), {"a": "new", "b": "x\n"})
        self.assertIsNone(merge({"a": "0\n"}, {"a": "1\n"}, {"a": "2\n"}))


class Awake(unittest.TestCase):
    def test_the_computer_stays_awake_only_while_the_team_works(self) -> None:
        with awake.awake():
            pass
        if sys.platform == "win32":
            return
        helper = mock.Mock()
        with mock.patch.object(awake.shutil, "which", return_value="/x"), mock.patch.object(subprocess, "Popen", return_value=helper) as popen, self.assertRaises(ZeroDivisionError):
            with awake.awake():
                helper.terminate.assert_not_called()
                1 / 0
        helper.terminate.assert_called_once()
        self.assertEqual(popen.call_args.kwargs["stdin"], subprocess.DEVNULL)


class Shifts(PageCase):
    def planned(self, steps: list[dict], *replies) -> Engine:
        engine = self.started(*replies)
        engine.approve_steps("money", steps)
        engine.allow("money")
        engine.start_shift("money")
        return engine

    def now(self, engine: Engine) -> list[str]:
        return [task["state"] for task in engine.tasks("money")[1:]]

    def works(self, engine: Engine) -> None:
        """Every check of every accepted step passes on the real project."""
        files = engine.code("money").files()
        self.assertFalse(engine.fails_on(files)([check for task in engine.finished("money") for check in task["checks"]]))

    def test_a_stuck_step_stops_only_what_needs_it(self) -> None:
        engine = self.planned([NAME, CAREFUL, SLOWER, EMPTY], NAMED, *[CANT] * 4, NO_HALF, EMPTIED)
        engine.go_on("money")
        self.assertEqual(self.now(engine), ["needs you", "stopped", "waiting", "needs you"])
        self.assertEqual((engine.code("money").files(), engine.project("money")["shift"]), (START, 0))
        self.assertIn("2 finished, 1 stuck, and 1 not started", engine.history("money")[0]["text"])
        name, careful, _, empty = [task["id"] for task in engine.tasks("money")[1:]]
        with self.assertRaisesRegex(Refused, "A name"):
            engine.accept(empty)
        engine.accept(name)
        engine.accept(empty)
        self.works(engine)
        # Skipping the stuck one leaves out the step that needs it.
        engine.skip(careful)
        self.assertEqual(self.now(engine), ["done", "skipped", "skipped", "done"])

    def test_rejecting_a_step_takes_out_what_needs_it(self) -> None:
        engine = self.planned([CAREFUL, SLOWER, NAME, EMPTY], WARNS, SLOWS, NAMED, EMPTIED)
        engine.go_on("money")
        self.assertEqual(self.now(engine), ["needs you"] * 4)
        careful, _, name, empty = [task["id"] for task in engine.tasks("money")[1:]]
        engine.reject(careful)
        self.assertEqual(self.now(engine), ["rejected", "skipped", "needs you", "needs you"])
        engine.accept(name)
        engine.accept(empty)
        files = engine.code("money").files()
        self.assertEqual(("Careful" in files["script.js"], "Nothing here yet" in files["script.js"], "My coins" in files["index.html"]), (False, True, True))
        self.works(engine)

    def test_a_step_on_the_same_lines_is_done_again(self) -> None:
        other = step("Another warning", "Stop it", "total", limit="70")
        engine = self.planned([CAREFUL, other], WARNS, script(WARNED.replace("makeLine('Careful')", "makeLine('Careful'), makeLine(total(entries) > 70 ? 'Stop it' : '')")))
        engine.go_on("money")
        engine.reject(engine.tasks("money")[1]["id"])
        self.assertEqual(self.now(engine), ["rejected", "waiting"])
        self.assertIsNone(engine.tasks("money")[2]["result"])

    def test_a_shift_goes_on_after_closing(self) -> None:
        engine = self.planned([NAME, EMPTY], NAMED, KeyboardInterrupt())
        with self.assertRaises(KeyboardInterrupt):
            engine.go_on("money")
        engine = self.open(EMPTIED)
        self.assertEqual((self.now(engine), engine.project("money")["shift"]), (["needs you", "waiting"], 1))
        engine.go_on("money")
        self.assertEqual((self.now(engine), len(self.model.asked)), (["needs you", "needs you"], 1))

    def test_a_stuck_step_is_split_once(self) -> None:
        first = json.dumps({"title": "Say Careful", "goal": "When the total is above $50, the page says 'Careful'."})
        picked = (json.dumps({"kind": "words"}), json.dumps({"words": "Careful", "when": "there are entries in the list"}))
        hard = step("Two warnings", "Slow down", "total", limit="60")
        engine = self.planned([hard, step("After it", "Slow down twice", "total", limit="65") | {"goal": "After 'Slow down' it says 'Slow down twice'."}], *[CANT] * 4, first, *picked, WARNS, *[CANT] * 4)
        engine.go_on("money")
        tasks = engine.tasks("money")[1:]
        self.assertEqual([(task["title"], task["state"]) for task in tasks], [("Say Careful", "needs you"), ("Two warnings", "stopped"), ("After it", "waiting")])
        self.assertEqual((tasks[1]["checks"][0]["words"], tasks[1]["needs"], tasks[2]["needs"]), ("Slow down", [tasks[0]["id"]], [tasks[0]["id"], tasks[1]["id"]]))

    def test_a_stuck_step_is_finished_later_on_newer_files(self) -> None:
        engine = self.planned([CAREFUL, EMPTY], *[script(WARNED.replace("50", "90"))] * 4, NO_HALF, EMPTIED, WARNS)
        engine.go_on("money")
        careful, empty = [task["id"] for task in engine.tasks("money")[1:]]
        engine.accept(empty)
        engine.again(careful)
        engine.go_on("money")
        self.assertIn("Nothing here yet", self.model.asked[-1]["messages"][-1]["content"])
        engine.accept(careful)
        self.works(engine)

    def test_what_a_shift_needs(self) -> None:
        engine = self.started()
        with self.assertRaisesRegex(Refused, "Allow"):
            engine.start_shift("money")
        engine.allow("money")
        with self.assertRaisesRegex(Refused, "No step"):
            engine.start_shift("money")
        for _ in range(3):
            engine.approve_steps("money", [NAME, EMPTY, CAREFUL, SLOWER])
        with self.assertRaisesRegex(Refused, "up to 10"):
            engine.start_shift("money")

    def test_during_the_day_too_the_team_goes_on_without_a_stuck_step(self) -> None:
        engine = self.planned([CAREFUL, EMPTY], *[CANT] * 4, NO_HALF, EMPTIED)
        engine.end_shift("money")
        engine.go_on("money")
        self.assertEqual(self.now(engine), ["stopped", "needs you"])


class Parts(PageCase):
    def test_every_line_of_a_list_gets_a_step(self) -> None:
        plan = "## Goal\nA page.\n\n## Features\n- Something else\n\n## Done when\n- It works."
        steps = [{"title": title, "kind": "change", "goal": "x"} for title in ("One", "Two")]
        words = [json.dumps({"kind": "words"}), json.dumps({"words": "x", "when": "there are entries in the list"})]
        engine = self.open(plan, json.dumps({"steps": steps}), *words, *words)
        engine.start_project("Money")
        wishes = ["The page says 'My coins'.", "While there are no expenses, the page says 'Nothing here yet'."]
        engine.brainstorm("money", "I want to track my expenses:\n" + "\n".join(f"- {wish}" for wish in wishes))
        self.assertEqual((shift.features(engine.project("money")["plan"]), engine.lost("money")), (wishes, []))
        engine.approve_plan("money")
        drafted, _ = engine.draft("money")
        self.assertEqual([step["goal"] for step in drafted], wishes)
        self.assertEqual(self.model.asked[1]["schema"]["properties"]["steps"]["minItems"], 2)

    def test_each_part_is_planned_when_it_is_next(self) -> None:
        names = ["Shops", "Limits", "Notes", "Colors", "Undo"]
        plan = "## Goal\nA page.\n\n## Features\n" + "\n".join(f"- {name}" for name in names) + "\n\n## Done when\n- It works."
        written = lambda goal: json.dumps({"steps": [{"title": "One", "kind": "change", "goal": goal}]})
        picked = (json.dumps({"kind": "words"}), json.dumps({"words": "Shops", "when": "there are entries in the list"}))
        engine = self.open(plan, written("It says 'Shops'."), *picked, written("It says 'Notes'."), *picked, *[written("It says 'Undo'.")], *picked)
        engine.start_project("Money")
        engine.brainstorm("money", "I want to track my expenses. " + "And much more. " * 20)
        self.assertIn("1 to 12 things", self.model.asked[0]["messages"][0]["content"])
        engine.approve_plan("money")
        steps, _ = engine.draft("money")
        asked = self.model.asked[1]["messages"][1]["content"]
        self.assertTrue("- Shops\n- Limits" in asked and "Notes" not in asked)
        self.assertIn("Use 2 steps, one for each line", self.model.asked[1]["messages"][0]["content"])
        engine.approve_steps("money", steps)
        self.assertEqual(engine.next_part("money")["features"], names[2:])
        # The next part can be planned before the first one is built, for a longer shift. Asking again stays with that part.
        for _ in range(2):
            steps, _ = engine.draft("money", part=True)
            self.assertIn("- Notes\n- Colors\n- Undo", self.model.asked[-3]["messages"][1]["content"])
        engine.approve_steps("money", steps)
        self.assertEqual(([part["state"] for part in engine.milestones("money")], [task["milestone"] for task in engine.tasks("money")]), (["planned", "planned"], [None, 1, 2]))
        with self.assertRaisesRegex(Refused, "no other part"):
            engine.skip_part("money")
