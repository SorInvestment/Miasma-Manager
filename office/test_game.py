import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from . import game

START = game.QUESTS["quiz"]["start"]
FIXED = START.replace("return guess in answer", "return guess == answer")
LAST_LINE = "    return guess in answer\n"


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


if __name__ == "__main__":
    unittest.main()
