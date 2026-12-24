import unittest

from .grade import extract_files, grade
from .report import build_report
from .tasks import load_tasks

TASKS = {task.id: task for task in load_tasks()}


class ExtractFiles(unittest.TestCase):
    def test_label_styles(self):
        for reply in (
            "FILE: a.py\n```python\nx = 1\n```",
            "**a.py**\n\n```python\nx = 1\n```",
            "```python a.py\nx = 1\n```",
            "### `a.py`\n```\nx = 1\n```",
        ):
            self.assertEqual(extract_files(reply, ["a.py", "b.py"]), {"a.py": "x = 1\n"}, reply)

    def test_name_in_comment(self):
        self.assertEqual(extract_files("```python\n# b.py\nx = 1\n```", ["a.py", "b.py"]), {"b.py": "# b.py\nx = 1\n"})

    def test_two_files(self):
        reply = "FILE: a.py\n```python\nx = 1\n```\nFILE: b.py\n```python\ny = 2\n```"
        self.assertEqual(extract_files(reply, ["a.py", "b.py"]), {"a.py": "x = 1\n", "b.py": "y = 2\n"})

    def test_single_file_without_label(self):
        self.assertEqual(extract_files("Here:\n```python\nx = 1\n```\nRun it:\n```\nls\n```", ["a.py"]), {"a.py": "x = 1\n"})

    def test_usage_example_does_not_replace_file(self):
        for fence in ("```", "```bash", "```python"):
            reply = f"FILE: a.py\n```python\nx = 1\n```\nSave this as `a.py` and run it like this:\n\n{fence}\npython a.py 5\n```"
            self.assertEqual(extract_files(reply, ["a.py"]), {"a.py": "x = 1\n"}, fence)
            self.assertEqual(extract_files(reply, ["a.py", "b.py"]), {"a.py": "x = 1\n"}, fence)

    def test_file_named_in_sentence(self):
        self.assertEqual(extract_files("Here is the new a.py file:\n```python\nx = 1\n```", ["a.py", "b.py"]), {"a.py": "x = 1\n"})

    def test_ignores_other_files(self):
        self.assertEqual(extract_files("FILE: ../../evil.py\n```python\nx\n```", ["a.py", "b.py"]), {})
        self.assertEqual(extract_files("FILE: data.py\n```python\nx\n```", ["a.py", "b.py"]), {})


class Grading(unittest.TestCase):
    def reply(self, code):
        return grade(TASKS["function/count_vowels"], f"FILE: vowels.py\n```python\n{code}\n```")

    def test_early_exit_is_not_a_pass(self):
        self.assertFalse(self.reply("import sys\nsys.exit(0)")[0])
        self.assertFalse(self.reply("import os\nos._exit(0)")[0])

    def test_failure_reasons(self):
        self.assertIn("AssertionError", self.reply("def count_vowels(text): return 99")[1])
        self.assertIn("SyntaxError", self.reply("def count_vowels(text) return 1")[1])
        self.assertEqual(grade(TASKS["function/count_vowels"], "No code here"), (False, "no usable code in reply"))

    def test_plan_problems(self):
        plan = TASKS["plan/hangman"].solution["plan.md"]
        self.assertTrue(grade(TASKS["plan/hangman"], plan)[0])
        self.assertTrue(grade(TASKS["plan/hangman"], plan.replace("## Goal", "## **Goal:**"))[0])
        self.assertIn("missing heading: goal", grade(TASKS["plan/hangman"], plan.replace("## Goal", ""))[1])
        self.assertIn("code block", grade(TASKS["plan/hangman"], plan + "\n```\nx\n```")[1])


class Report(unittest.TestCase):
    def rows(self, passed, total):
        return [
            {"suite": "s", "model": "m", "task": list(TASKS)[i % 20], "passed": i < passed, "detail": "a | b",
             "seconds": 1, "tokens_per_second": 5.0, "memory_gb": 4.0, "quantization": "Q4"}
            for i in range(total)
        ]

    def test_decisions(self):
        for passed, text in ((60, "Continue to phase 2"), (59, "Narrow"), (40, "Narrow"), (39, "Stop and revisit")):
            self.assertIn(text, build_report(self.rows(passed, 100)))

    def test_incomplete(self):
        self.assertIn("No decision yet", build_report(self.rows(20, 20)))


if __name__ == "__main__":
    unittest.main()
