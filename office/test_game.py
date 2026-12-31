import contextlib
import sqlite3
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from . import game

START = game.QUESTS["quiz"]["start"]
FIXED = START.replace("return guess in answer", "return guess == answer")
LAST_LINE = "    return guess in answer\n"


LUNCH_FIXED = game.QUESTS["lunch"]["start"].replace("    return [share] * people\n", """    shares = [share] * people
    for i in range(total % people):
        shares[i] += 1
    return shares
""").replace("    # Money is", "    if people == 0:\n        return []\n    # Money is", 1)

CLASH = "    return starts_inside or ends_inside\n"
ROOMS_FIXED = game.QUESTS["rooms"]["start"].replace(CLASH, "    return start < booked_end and booked_start < end\n")


class QuizQuest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.game = game.Game(Path(folder.name, "office"))
        self.project = self.game.folder / "projects" / "quiz-game"
        self.game.start("quiz")
        self.game.change("quiz", "allowed = 1")

    def quest(self):
        return self.game.status()["quests"][0]

    def failed(self, code):
        review = game.grade(game.QUESTS["quiz"], code)
        return review["error"] or [check["name"] for check in review["checks"] if check["problem"]]

    def git(self, *args):
        return subprocess.run(["git", "-C", self.project, *args], check=True, capture_output=True, text=True).stdout.splitlines()

    def test_the_bug_is_real_and_the_fix_passes(self):
        self.assertEqual(self.failed(START), [
            "Part of the answer is wrong", "An empty answer is wrong", "Every answer blank gives a score of 0",
        ])
        self.assertEqual(self.failed(FIXED), [])

    def test_wrong_fixes_are_caught(self):
        for last_line in (
            "    return answer in guess\n", "    return True\n", "    return False\n", '    return guess == "paris"\n',
            "    return answer.startswith(guess)\n", "    return guess != '' and guess in answer\n", "",
        ):
            with self.subTest(last_line):
                self.assertTrue(self.failed(START.replace(LAST_LINE, last_line)))
        self.assertTrue(self.failed(FIXED.replace(".lower()", "")))
        self.assertTrue(self.failed("QUESTIONS = []\n" + FIXED.split("]\n", 1)[1]))

    def test_code_that_leaves_early_never_passes(self):
        for code in ("import sys\nsys.exit(0)\n", "import os\nos._exit(0)\n", "", "print('{}')\n"):
            with self.subTest(code):
                self.assertTrue(self.failed(code))

    def test_errors_point_at_the_players_line(self):
        for code in ("x = 1\nif x\n", "x = 1\nprint(y)\n"):
            error = self.failed(code)
            self.assertIn('File "quiz.py", line 2', error)
            self.assertNotIn("runner.py", error)

    def test_playing_waits_for_the_next_answer(self):
        first = self.game.run("quiz", None, [])
        self.assertEqual((first["output"], first["waiting"]), ("What is the capital of France? ", True))
        self.assertFalse(self.quest()["played"])
        last = self.game.run("quiz", None, ["a", "é", ""])
        self.assertFalse(last["waiting"])
        self.assertIn("What is the capital of France? a\nCorrect!\nWhich planet do we live on? é\nNot quite.", last["output"])
        self.assertTrue(last["output"].endswith("You got 2 out of 3.\n"))
        self.assertTrue(self.quest()["played"])

    def test_endless_code_is_stopped(self):
        self.assertEqual(self.game.run("quiz", "while True:\n    print('x' * 100)\n", [])["stopped"], "output")
        with patch.object(game, "TIME_LIMIT", 1):
            self.assertEqual(self.game.run("quiz", "while True:\n    pass\n", [])["stopped"], "time")
            self.assertIn("loop that never ends", self.failed("while True:\n    pass\n"))

    def test_nothing_runs_without_permission(self):
        self.game.change("quiz", "allowed = 0")
        with patch.object(game, "execute") as execute:
            for action in (lambda: self.game.run("quiz", None, []), lambda: self.game.review("quiz", None)):
                self.assertRaises(game.Refused, action)
            execute.assert_not_called()

    def test_failing_work_earns_nothing(self):
        review = self.game.review("quiz", None)["review"]
        self.assertEqual((review["approved"], review["earned"]), (False, 0))
        self.assertEqual((self.game.status()["xp"], self.quest()["finished"]), (0, None))
        self.assertFalse(self.project.exists())
        self.game.show("quiz")
        self.assertFalse(self.quest()["shown"])

    def test_xp_is_earned_once(self):
        self.assertEqual(self.game.review("quiz", FIXED)["review"]["earned"], 100)
        self.assertEqual(self.game.review("quiz", None)["review"]["earned"], 0)
        self.game.start("quiz")
        self.game.review("quiz", START)
        self.game.review("quiz", FIXED)
        self.assertEqual(self.game.status()["xp"], 100)
        self.assertEqual(self.quest()["reviews"], 4)

    def test_new_code_clears_the_old_review(self):
        self.game.review("quiz", FIXED)
        self.assertTrue(self.quest()["review"]["approved"])
        self.game.save("quiz", START)
        self.assertIsNone(self.quest()["review"])

    def test_steps_follow_what_really_happened(self):
        states = lambda: [state for _, state in self.quest()["steps"]]
        self.assertEqual(states(), ["Done", "Next", "Later", "Later"])
        self.game.review("quiz", FIXED)
        self.assertEqual(states(), ["Done", "Skipped", "Done", "Next"])
        self.game.run("quiz", None, ["a"])
        self.game.show("quiz")
        self.assertEqual(states(), ["Done"] * 4)

    def test_the_project_stands_on_its_own(self):
        self.assertTrue(self.game.review("quiz", FIXED)["review"]["history"])
        result = subprocess.run(
            [sys.executable, "quiz.py"], cwd=self.project, input="paris\nEar\n7\n", capture_output=True, text=True, check=True)
        self.assertIn("You got 2 out of 3.", result.stdout)
        readme = (self.project / "README.md").read_text(encoding="utf-8")
        self.assertIn("-    return guess in answer\n+    return guess == answer", readme)
        self.assertIn("all 8 checks", readme)
        self.assertEqual(self.git("log", "--format=%s"), ["Fix wrong answers being marked as correct", "Add the starting code from the quest"])
        self.assertEqual(self.git("log", "--format=%an")[1], "Miasma Manager")

    def test_edits_made_outside_the_office_are_kept(self):
        self.game.review("quiz", FIXED)
        (self.project / "quiz.py").write_text("# my own version\n", encoding="utf-8")
        self.game.review("quiz", FIXED + "# more\n")
        self.assertEqual(self.git("log", "--format=%s")[:2], ["Update quiz.py", "Save changes made outside the office"])
        self.assertEqual(self.git("show", "HEAD~1:quiz.py"), ["# my own version"])

    def test_without_git(self):
        with patch.dict("os.environ", PATH=""):
            self.assertFalse(self.game.review("quiz", FIXED)["review"]["history"])
            self.assertEqual((self.project / "quiz.py").read_text(encoding="utf-8"), FIXED)
            self.game.review("quiz", FIXED + "# more\n")
        self.assertEqual((self.project / "quiz.py").read_text(encoding="utf-8"), FIXED)

    def test_no_xp_if_the_project_cannot_be_saved(self):
        with patch.object(game, "save_project", side_effect=OSError("disk full")):
            self.assertRaises(OSError, self.game.review, "quiz", FIXED)
        self.assertEqual(self.game.status()["xp"], 0)


class LunchQuest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.game = game.Game(Path(folder.name, "office"))

    def take(self):
        self.game.start("quiz")
        self.game.change("quiz", "allowed = 1")
        self.game.review("quiz", FIXED)
        self.game.start("lunch")
        self.game.change("lunch", "allowed = 1")

    def quest(self):
        return self.game.status()["quests"][1]

    def failed(self, code):
        review = game.grade(game.QUESTS["lunch"], code)
        return review["error"] or [check["name"] for check in review["checks"] if check["problem"]]

    def test_quests_open_in_order(self):
        self.assertEqual([quest["locked"] for quest in self.game.status()["quests"]], [False, True, True])
        self.assertRaises(game.Refused, self.game.start, "lunch")
        self.game.start("quiz")
        self.assertRaises(game.Refused, self.game.start, "lunch")
        self.take()
        self.assertTrue(self.quest()["started"])

    def test_the_starting_code_loses_money_and_the_fix_passes(self):
        self.assertEqual(self.failed(game.QUESTS["lunch"]["start"]), [
            "$10.00 for 3 people adds up", "$11.00 for 3 people is fair", "2 cents between 5 people adds up",
            "Nobody paying means no shares", "Thousands of other bills add up", "The app shows the right amounts",
        ])
        self.assertEqual(self.failed(LUNCH_FIXED), [])

    def test_other_good_answers_pass(self):
        for body in (
            "    return [total // people + (i < total % people) for i in range(people)]\n",
            "    if not people:\n        return []\n    share, left = divmod(total, people)\n    return [share] * (people - left) + [share + 1] * left\n",
            "    shares = []\n    for left in range(people, 0, -1):\n        shares.append(total // left)\n        total -= shares[-1]\n    return shares\n",
        ):
            with self.subTest(body):
                self.assertEqual(self.failed(self.with_split(body)), [])

    def test_wrong_answers_are_caught(self):
        for body in (
            "    return [total / people] * people\n", "    return [round(total / people)] * people\n", "    return []\n",
            "    return [total // people + 1] * people\n", "    return [total] + [0] * (people - 1)\n",
            "    if people == 0:\n        return []\n    return [total // people + total % people] + [total // people] * (people - 1)\n",
            "    if total == 1000:\n        return [334, 333, 333]\n    return [total // people] * people\n", "    pass\n",
        ):
            with self.subTest(body):
                self.assertTrue(self.failed(self.with_split(body)))
        self.assertEqual(self.failed(LUNCH_FIXED.replace("    if people == 0:\n        return []\n", "")), ["Nobody paying means no shares"])

    def test_a_missing_function_is_explained(self):
        review = game.grade(game.QUESTS["lunch"], LUNCH_FIXED.replace("def split", "def divide"))
        self.assertEqual(review["checks"][0]["problem"], "split() is missing from your code.")

    def with_split(self, body):
        return "def split(total, people):\n" + body + "\n\ndef dollars" + LUNCH_FIXED.split("def dollars", 1)[1]

    def test_the_prediction_is_checked_by_running_the_code(self):
        self.take()
        for action in (lambda: self.game.run("lunch", None, []), lambda: self.game.review("lunch", LUNCH_FIXED), lambda: self.game.predict("lunch", " ")):
            self.assertRaises(game.Refused, action)
        self.assertEqual((self.quest()["finished"], self.game.status()["xp"]), (None, 100))
        answer = self.game.predict("lunch", "$10")
        self.assertEqual(answer["prediction"], {"guess": "$10", "actual": "$9.99", "right": False})
        self.assertIn("How much was lunch? $10.00\n", answer["output"])
        self.assertRaises(game.Refused, self.game.predict, "lunch", "9.99")
        self.assertEqual(self.quest()["prediction"]["guess"], "$10")
        self.assertTrue(self.game.run("lunch", None, [])["waiting"])

    def test_predictions_can_be_written_in_different_ways(self):
        for guess in ("9.99", "$9.99", " $ 9.990 "):
            self.assertTrue(game.same(guess, "$9.99"), guess)
        for guess in ("10", "999", "", "$", "nan", "nine"):
            self.assertFalse(game.same(guess, "$9.99"), guess)

    def test_predicting_needs_permission(self):
        self.take()
        self.game.change("lunch", "allowed = 0")
        with patch.object(game, "execute") as execute:
            self.assertRaises(game.Refused, self.game.predict, "lunch", "9.99")
            execute.assert_not_called()

    def test_finishing_adds_to_the_first_quest(self):
        self.take()
        self.game.predict("lunch", "9.99")
        review = self.game.review("lunch", LUNCH_FIXED)["review"]
        self.assertEqual((review["approved"], review["earned"], self.game.status()["xp"]), (True, 150, 250))
        project = self.game.folder / "projects" / "lunch-splitter"
        result = subprocess.run([sys.executable, "lunch.py"], cwd=project, input="10\n3\n", capture_output=True, text=True, check=True)
        self.assertIn("Collected $10.00 of $10.00", result.stdout)
        self.assertIn("I wrote the code that handles both. It passed all 9 checks.", (project / "README.md").read_text(encoding="utf-8"))

    def test_progress_from_the_first_version_is_kept(self):
        self.game.folder.mkdir(parents=True)
        with contextlib.closing(sqlite3.connect(self.game.folder / "progress.db")) as db, db:
            db.execute("""CREATE TABLE progress (
                quest TEXT PRIMARY KEY, code TEXT NOT NULL, allowed INTEGER DEFAULT 0, played INTEGER DEFAULT 0,
                reviews INTEGER DEFAULT 0, review TEXT, approved TEXT, finished TEXT, shown INTEGER DEFAULT 0)""")
            db.execute("INSERT INTO progress VALUES ('quiz', ?, 1, 1, 2, NULL, ?, '2026-12-31', 1)", (FIXED, FIXED))
        status = self.game.status()
        self.assertEqual((status["xp"], status["quests"][0]["reviews"], status["quests"][1]["locked"]), (100, 2, False))
        self.game.start("lunch")
        self.game.change("lunch", "allowed = 1")
        self.assertTrue(self.game.predict("lunch", "9.99")["prediction"]["right"])


class RoomsQuest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.game = game.Game(Path(folder.name, "office"))

    def take(self):
        for earlier in ("quiz", "lunch"):
            self.game.start(earlier)
            self.game.change(earlier, "finished = '2026-12-31', shown = 1")
        self.game.start("rooms")
        self.game.change("rooms", "allowed = 1")

    def quest(self):
        return self.game.status()["quests"][2]

    def failed(self, code):
        review = game.grade(game.QUESTS["rooms"], code)
        return review["error"] or [check["name"] for check in review["checks"] if check["problem"]]

    def with_clash(self, line):
        self.assertIn(CLASH, game.QUESTS["rooms"]["start"])
        return game.QUESTS["rooms"]["start"].replace(CLASH, line)

    def test_only_a_real_fix_passes(self):
        wrong = ["A meeting that covers another one is refused", "Thousands of other meetings are right", "The app lists the right meetings"]
        self.assertEqual(self.failed(game.QUESTS["rooms"]["start"]), wrong)
        undone = ["Back-to-back meetings are allowed", *wrong[1:]]
        self.assertEqual(self.failed(game.QUESTS["rooms"]["before"]), undone)
        for line in (
            "    return start < booked_end and booked_start < end\n",
            "    return starts_inside or ends_inside or (start <= booked_start and end >= booked_end)\n",
            "    return starts_inside or booked_start <= start < booked_end or start <= booked_start < end\n",
            "    return bool(set(range(start, end)) & set(range(booked_start, booked_end)))\n",
        ):
            with self.subTest(line):
                self.assertEqual(self.failed(self.with_clash(line)), [])

    def test_wrong_answers_are_caught(self):
        for line in (
            "    return True\n", "    return False\n", "    pass\n", "    return starts_inside and ends_inside\n",
            "    return start <= booked_start and end >= booked_end\n",
            "    return starts_inside or ends_inside or (start == 9 and end == 13)\n",
        ):
            with self.subTest(line):
                self.assertTrue(self.failed(self.with_clash(line)))
        self.assertEqual(self.failed(ROOMS_FIXED.replace("    if not 0 <= start < end <= 24:\n        return False\n", "")), ["Impossible times are refused"])

    def test_a_proof_is_a_meeting_the_app_really_books_twice(self):
        code, checks, app = game.QUESTS["rooms"]["start"], {}, {}
        exec((game.HERE / "quests" / "rooms" / "checks.py").read_text(encoding="utf-8"), checks)
        exec(code, app)
        proofs = set()
        for start in range(-1, 26):
            for end in range(-1, 26):
                typed, printed = iter([str(start), str(end)]), []
                app |= {"input": lambda prompt="": next(typed), "print": lambda line: printed.append(line)}
                app["main"]()
                twice = "Booked." in printed and bool({*range(start, end)} & {10, 11, 14})
                proved, message = checks["proof"](types.SimpleNamespace(can_book=app["can_book"]), [str(start), str(end)])
                self.assertEqual(proved, twice, (start, end))
                self.assertEqual("right to book" in message, "Booked." in printed and not twice, (start, end))
                if proved:
                    proofs.add((start, end))
        self.assertTrue({(9, 13), (13, 16), (0, 24)} <= proofs)
        self.assertFalse({(10, 12), (10, 13), (9, 12), (12, 14)} & proofs)

    def test_break_the_change_then_explain_it_then_fix_it(self):
        self.take()
        self.assertEqual((self.quest()["ready"], self.quest()["steps"][1]), (False, ("Break the change", "Next")))
        for action in (
            lambda: self.game.run("rooms", None, []), lambda: self.game.review("rooms", ROOMS_FIXED),
            lambda: self.game.explain("rooms", "It is wrong"), lambda: self.game.predict("rooms", "1"), lambda: self.game.prove("quiz", ["1"]),
        ):
            self.assertRaises(game.Refused, action)
        for typed in (["12", "14"], ["10", "11"], ["13", "9"], ["nine", "13"], ["9"], []):
            self.assertFalse(self.game.prove("rooms", typed)["proved"], typed)
        self.assertIsNone(self.quest()["proof"])
        answer = self.game.prove("rooms", ["9", "13"])
        self.assertTrue(answer["proved"])
        self.assertIn("Booked.\nMeetings today:\n  9:00 to 13:00\n  10:00 to 12:00\n", answer["output"])
        self.assertEqual((self.quest()["proof"], self.quest()["ready"]), (["9", "13"], False))
        self.assertRaises(game.Refused, self.game.review, "rooms", ROOMS_FIXED)
        self.assertRaises(game.Refused, self.game.explain, "rooms", " \n ")
        self.game.explain("rooms", "Neither end is inside,\nso it slips through.")
        self.assertEqual((self.quest()["ready"], self.quest()["steps"][2][1]), (True, "Next"))
        self.assertRaises(game.Refused, self.game.explain, "rooms", "Again")
        review = self.game.review("rooms", ROOMS_FIXED)["review"]
        self.assertEqual((review["approved"], review["earned"], self.game.status()["xp"]), (True, 200, 450))
        self.assertEqual(self.game.review("rooms", ROOMS_FIXED)["review"]["earned"], 0)

        project = self.game.folder / "projects" / "room-booker"
        readme = (project / "README.md").read_text(encoding="utf-8")
        self.assertIn("in my own words:\n\n> Neither end is inside, so it slips through.\n\nMy change:", readme)
        history = subprocess.run(["git", "log", "--reverse", "--format=%an: %s"], cwd=project, capture_output=True, text=True, check=True).stdout.splitlines()
        self.assertEqual(history[:2], ["Miasma Manager: Add the starting code from the quest", "Miasma Manager: Allow back-to-back meetings"])
        self.assertTrue(history[2].endswith(": Refuse a meeting that covers another one"))
        self.assertEqual(len(history), 3)
        first = subprocess.run(["git", "show", "HEAD~2:rooms.py"], cwd=project, capture_output=True, text=True, check=True).stdout
        self.assertEqual(first, game.QUESTS["rooms"]["before"])
        result = subprocess.run([sys.executable, "rooms.py"], cwd=project, input="9\n13\n", capture_output=True, text=True, check=True)
        self.assertIn("Not booked.", result.stdout)

    def test_testing_the_change_needs_permission(self):
        self.take()
        self.game.change("rooms", "allowed = 0")
        with patch.object(game, "execute") as execute:
            self.assertRaises(game.Refused, self.game.prove, "rooms", ["9", "13"])
            execute.assert_not_called()

    def test_progress_from_the_second_version_is_kept(self):
        self.game.folder.mkdir(parents=True)
        with contextlib.closing(sqlite3.connect(self.game.folder / "progress.db")) as db, db:
            db.execute("""CREATE TABLE progress (
                quest TEXT PRIMARY KEY, code TEXT NOT NULL, allowed INTEGER DEFAULT 0, played INTEGER DEFAULT 0,
                reviews INTEGER DEFAULT 0, review TEXT, approved TEXT, finished TEXT, shown INTEGER DEFAULT 0, prediction TEXT)""")
            for name in ("quiz", "lunch"):
                db.execute("INSERT INTO progress VALUES (?, 'x = 1', 1, 1, 1, NULL, 'x = 1', '2026-12-31', 1, NULL)", (name,))
        self.assertEqual((self.game.status()["xp"], self.quest()["locked"]), (250, False))
        self.game.start("rooms")
        self.game.change("rooms", "allowed = 1")
        self.assertTrue(self.game.prove("rooms", ["13", "16"])["proved"])


if __name__ == "__main__":
    unittest.main()
