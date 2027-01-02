import contextlib
import io
import itertools
import json
import random
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

from engine.ollama import ModelError, Reply
from engine.page import find_browsers
from engine.review import run_checks
from engine.test_engine import FakeModel

from . import __main__ as command
from . import libraries
from .changes import CHANGES, SETS, WEB, judge, try_change
from .client import read_chip
from .coding import CHECKS, checks_for, coding_report, try_task
from .grade import extract_files, grade
from .memory import Peak, read_tasklist
from .project import IDEA, WISHES, build, project_report
from .report import build_chip_report, build_page_report, build_report, build_retry_report, is_chip_better
from .retry import MAX_FIXES, practice, retry
from .tasks import load_tasks

TASKS = {task.id: task for task in load_tasks()}


class Memory(unittest.TestCase):
    def test_windows_list_of_programs(self):
        listed = '"ollama.exe","101","Console","1","52,000 K"\n"llama-server.exe","102","Console","1","4,500,000 K"\n"chrome.exe","103","Console","1","900,000 K"\n'
        self.assertEqual(read_tasklist(listed), 4_552_000 * 1024)
        self.assertEqual(read_tasklist(listed.replace(",000 K", ".000 K").replace("4,500", "4.500")), 4_552_000 * 1024)
        self.assertEqual(read_tasklist("INFO: No tasks are running.\n"), 0)

    def test_the_most_is_kept(self):
        sizes = iter([1e9, 5.64e9, 2e9])
        with mock.patch("benchmark.memory.taken", lambda: next(sizes, 2e9)), mock.patch("benchmark.memory.SECONDS", 0.01), Peak() as peak:
            time.sleep(0.2)
        self.assertEqual(peak.gb, 5.6)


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


class Retry(unittest.TestCase):
    task = TASKS["function/count_vowels"]
    good = "FILE: vowels.py\n```python\ndef count_vowels(text):\n    return sum(c in 'aeiou' for c in text.lower())\n```"
    bad = "FILE: vowels.py\n```python\ndef count_vowels(text):\n    return 99\n```"

    def go(self, first, *answers):
        self.sent, self.temperatures = [], []
        answers = iter(answers)

        def ask(messages, number, temperature):
            self.sent.append(messages)
            self.temperatures.append(temperature)
            reply = next(answers)
            return reply and {"message": {"content": reply}, "eval_count": 10}

        return retry(self.task, first, ask)

    def test_good_answer_is_left_alone(self):
        result = self.go(self.good)
        self.assertEqual((result["passed"], result["fixes"]), (True, 0))

    def test_fixed_on_second_try(self):
        result = self.go(self.bad, self.bad, self.good)
        self.assertEqual((result["passed"], result["fixes"], result["tokens"]), (True, 2, 20))

    def test_stops_after_limit(self):
        result = self.go(self.bad, *[self.bad] * 10)
        self.assertEqual((result["passed"], result["fixes"]), (False, MAX_FIXES))

    def test_repeated_answer_gets_a_nudge(self):
        self.go(self.bad, self.bad, self.bad.replace("99", "98"), self.bad)
        self.assertEqual(self.temperatures, [0.2, 0.8, 0.2])
        self.assertEqual(["same code as before" in messages[-1]["content"] for messages in self.sent], [False, True, False])

    def test_timeout_and_missing_code(self):
        self.assertEqual(self.go(self.bad, None)["fixes"], 0)
        self.assertTrue(self.go("Sorry, no.", self.good)["passed"])

    def test_wrongly_marked_done(self):
        # Passes the practice words only.
        cheat = "FILE: vowels.py\n```python\ndef count_vowels(text):\n    return {'banana': 3, 'IDEA': 3, 'yes': 1}.get(text, 0)\n```"
        result = self.go(self.bad, cheat)
        self.assertEqual((result["practice_passed"], result["passed"]), (True, False))

    def test_hidden_tests_are_never_sent(self):
        self.go(self.bad, self.bad, self.bad, self.bad)
        sent = str(self.sent)
        self.assertIn("banana", sent)
        self.assertNotIn("Apple Orange", sent)
        self.assertNotIn("test_task", sent)

    def test_fix_can_return_only_one_file(self):
        task = TASKS["two_file/quiz_levels"]
        files = {name: f"FILE: {name}\n```python\n{code}```" for name, code in task.solution.items()}
        first = files["quiz.py"]
        result = retry(task, first, lambda messages, number, temperature: {"message": {"content": files["questions.py"]}})
        self.assertTrue(result["passed"])

    def test_feedback_hides_folder_and_shows_script_crash(self):
        feedback = practice(TASKS["script/tip_calculator"], {"tip.py": "import nothing_here"})
        self.assertIn("nothing_here", feedback)
        self.assertNotIn("/tmp", feedback)

    def test_the_same_mistake_gets_the_same_words(self):
        errors = practice(self.task, {"vowels.py": "def count_vowels(text):\n    return 99\n"})
        self.assertIn("Ran 4 tests", errors)
        self.assertNotRegex(errors, r"\d\.\d+s")

    def test_no_practice_case_is_copied_from_hidden_tests(self):
        for task in TASKS.values():
            if task.group == "plan":
                continue
            cases = [
                {line.strip() for line in (task.path / name).read_text(encoding="utf-8").splitlines() if "assertEqual" in line}
                for name in ("practice_tests.py", "test_task.py")
            ]
            shared = {line for line in cases[0] & cases[1] if "returncode" not in line}
            self.assertFalse(shared, task.id)


class Coding(unittest.TestCase):
    def go(self, name: str, *replies: str) -> dict:
        replies = list(replies)
        return try_task(TASKS[name], "fake", lambda model, messages, **options: Reply(replies.pop(0), False), 1)

    def test_every_solution_passes_and_no_start_does(self):
        self.assertEqual(set(CHECKS), {name for name, task in TASKS.items() if task.group != "plan"})
        for name, task in TASKS.items():
            if task.group != "plan":
                with self.subTest(name):
                    self.assertEqual([result["problem"] for result in run_checks(task.solution, [check | {"files": list(task.solution)} for check in checks_for(task)]) if result["problem"]], [])
                    if task.start:
                        self.assertTrue(any(result["problem"] for result in run_checks(task.start, [check | {"files": list(task.solution)} for check in checks_for(task)])))

    def test_the_app_can_do_every_task(self):
        """The same way as on the laptop, with the right answer as the reply."""
        for name, task in TASKS.items():
            if task.group != "plan":
                with self.subTest(name):
                    row = self.go(name, "\n".join(f"FILE: {file}\n```python\n{code}```" for file, code in task.solution.items()))
                    self.assertEqual((row["first_passed"], row["passed"], row["fixes"], row["detail"]), (True, True, 0, "passed"))

    def test_a_file_that_stays_the_same_still_counts(self):
        task = TASKS["two_file/member_discount"]
        for name, code in task.solution.items():
            self.assertNotEqual(code, task.start[name])
        half = self.go(task.id, *["\n".join(f"FILE: {name}\n```python\n{code}```" for name, code in task.solution.items() if name == only) for only in task.solution])
        self.assertEqual((half["first_passed"], half["passed"], half["fixes"]), (False, True, 1))

    def test_right_wrong_and_stuck(self):
        reply = "FILE: vowels.py\n```python\ndef count_vowels(text):\n    return %s\n```"
        right, cheat, bad = reply % "sum(c in 'aeiou' for c in text.lower())", reply % "{'banana': 3, 'IDEA': 3, 'yes': 1}.get(text, 0)", reply % 99
        rows = [self.go("function/count_vowels", *replies) for replies in ([right], [bad, right], [cheat], [bad] * 4)]
        self.assertEqual([(row["first_passed"], row["passed"], row["accepted"], row["fixes"]) for row in rows], [(True, True, True, 0), (False, True, True, 1), (False, False, True, 0), (False, False, False, 3)])
        self.assertIn("| fake | 1 of 4 | 2 of 4 | 1 | 1 | 0 |", coding_report(rows))


def library_row(one: libraries.Request, way: str, number: int, passed: bool, accepted: bool = True) -> dict:
    return {"request": one.id, "library": one.library, "way": way, "run": number, "model": "fake", "passed": passed, "accepted": accepted, "fixes": 0, "seconds": 60, "detail": "ok" if passed else "It was wrong.", "corrected": libraries.CORRECTED.get((one.library, way), 1)}


class Libraries(unittest.TestCase):
    def go(self, one: libraries.Request, way: str, reply: str) -> dict:
        return libraries.try_request(one, way, "fake", lambda model, messages, **options: Reply(reply, False), 1)

    def test_there_are_five_requests_for_each(self):
        self.assertEqual([one.library for one in libraries.REQUESTS], [name for name in libraries.LIBRARIES for _ in range(5)])
        tries = libraries.order()
        self.assertEqual([(number, one.library) for number, one, _ in tries], [(number, name) for number in (1, 2, 3) for _ in range(5) for name in libraries.LIBRARIES] * 2)
        self.assertEqual([way for _, _, way in tries], ["with"] * 60 + ["without"] * 60)
        self.assertEqual(len({(number, one.id, way) for number, one, way in tries}), 120)

    @unittest.skipUnless(find_browsers(), "This needs Edge, Chrome, or Chromium.")
    def test_a_try_is_the_same_at_any_place_in_the_order(self):
        """What the model reads, its seeds, and the result depend only on the request, the way, and the number of the run."""
        def run(tries: list[tuple]) -> dict:
            found = {}
            for one, way, number in tries:
                asked = []

                def chat(model, messages, **options):
                    asked.append((json.dumps(messages), options))
                    good = one.reply(way)
                    return Reply(good if len(asked) > 2 else good.replace(*one.mistake), False)
                row = libraries.try_request(one, way, "fake", chat, number)
                found[one.id, way, number] = asked, {name: value for name, value in row.items() if name != "seconds"}
            return found
        bars, edit = libraries.REQUESTS[0], next(one for one in libraries.REQUESTS if one.id == "table-edit")
        tries = [(bars, "with", 1), (edit, "with", 1), (bars, "with", 2)]
        first = run(tries)
        self.assertEqual(first, run(tries[::-1]))
        seeds = [[options["seed"] for _, options in asked] for asked, _ in first.values()]
        self.assertEqual([seed + 1000 for seed in seeds[0]], seeds[2])

    def test_the_fresh_requests_are_other_ones(self):
        fresh = (WEB / "libraries" / "FRESH.md").read_text(encoding="utf-8")
        for one in libraries.REQUESTS:
            self.assertNotIn(f"`{one.id}`", fresh)
        self.assertEqual(fresh.count("\n| `"), 20)

    @unittest.skipUnless(find_browsers(), "This needs Edge, Chrome, or Chromium.")
    def test_every_right_answer_gets_through_the_app(self):
        """The same way as on the laptop, with the right answer as the reply."""
        both = [(one, way) for one in libraries.REQUESTS for way in libraries.WAYS]
        with ThreadPoolExecutor(3) as pool:
            for (one, way), row in zip(both, pool.map(lambda pair: self.go(*pair, pair[0].reply(pair[1])), both)):
                with self.subTest(one.id, way=way):
                    self.assertEqual((row["passed"], row["accepted"], row["fixes"], row["detail"]), (True, True, 0, "ok"))

    @unittest.skipUnless(find_browsers(), "This needs Edge, Chrome, or Chromium.")
    def test_this_computer_can_judge_the_answers(self):
        for one in libraries.REQUESTS:
            self.assertIn(one.mistake[0], one.reply("with"))
        for name in libraries.LIBRARIES:
            self.assertEqual(libraries.prove(name), [])

    def test_a_judge_that_sees_nothing_is_noticed(self):
        with mock.patch.object(libraries, "use_anywhere", lambda uses: [{"problem": None, "errors": [], "screen": ""}] * len(uses)):
            self.assertEqual(len(libraries.prove("chart")), 5)
        with mock.patch.object(libraries, "use_anywhere", lambda uses: [{"problem": None, "errors": ["Chart is not defined"], "screen": ""}] * len(uses)):
            self.assertEqual(len(libraries.prove("chart")), 10)

    @unittest.skipUnless(find_browsers(), "This needs Edge, Chrome, or Chromium.")
    def test_no_page_passes_before_anyone_starts(self):
        for one in libraries.REQUESTS:
            for way in libraries.WAYS:
                with self.subTest(one.id, way=way):
                    self.assertIsNotNone(judge(one, one.start(way).files))

    def test_too_much_code_counts_as_stuck(self):
        def chat(*args, **options):
            raise ModelError("This is too much code for the model to read at once. Split the project into smaller files.")
        row = libraries.try_request(libraries.REQUESTS[0], "with", "fake", chat, 1)
        self.assertEqual((row["accepted"], row["passed"], row["request"]), (False, False, "chart-bars"))

    def test_the_rule(self):
        def rows(**right: int) -> list[dict]:
            tries = [(one, number) for number in (1, 2, 3) for one in libraries.REQUESTS[:5]]
            return [library_row(one, way, number, place < right[way], place < right["ends"] or way == "without") for way in libraries.WAYS for place, (one, number) in enumerate(tries)]
        self.assertEqual(libraries.decide(rows(**{"with": 12, "without": 8, "ends": 12}), 3), "stays.")
        self.assertEqual(libraries.decide(rows(**{"with": 12, "without": 9, "ends": 12}), 3), "dropped: only 3 more right than without it.")
        self.assertEqual(libraries.decide(rows(**{"with": 8, "without": 2, "ends": 8}), 3), "dropped: only 8 of 15 right.")
        self.assertEqual(libraries.decide(rows(**{"with": 12, "without": 8, "ends": 12})[:-1], 3), "not decided yet, because some tries are missing.")
        report = libraries.library_report(rows(**{"with": 12, "without": 8, "ends": 13}))
        self.assertIn("| Chart.js 4.6.5 | with | 12 of 15 | 12 | 1 | 2 | 60s | 15 min |", report)
        self.assertIn("| Chart.js 4.6.5 | without | 8 of 15 | 8 | 7 | 0 | 60s | 15 min |", report)
        self.assertIn("- Tabulator 6.7.1: not decided yet", report)

    def tries(self, with_it: str, without: str) -> list[dict]:
        """One letter for each try: right, wrong but passed, or stuck."""
        all_tries = [(one, number) for number in (1, 2, 3) for one in libraries.REQUESTS[:5]]
        return [library_row(one, way, number, letter == "r", letter != "s") for way, letters in (("with", with_it), ("without", without)) for letter, (one, number) in zip(letters, all_tries)]

    def test_when_a_library_is_dropped_for_certain(self):
        for with_it, without, why in (
            ("s" * 6, "", None), ("s" * 7, "", "at most 8 right, and needs 9"),  # 9 can still be right, and then only 8.
            ("r" * 9 + "s" * 6, "r" * 5, None), ("r" * 9 + "s" * 6, "r" * 6, "at most 3 more right"),
            ("s" * 3, "r" * 8, None), ("s" * 3, "r" * 9, "at most 3 more right"), ("s" * 5, "r" * 10, "can't get more right"),
            ("www", "s" * 12, None), ("www", "s" * 13, "3 are wrong but passed, and without it there can be at most 2"),
            ("www", "w" + "s" * 12, None), ("www", "w" + "s" * 13, "3 are wrong but passed, and without it there can be at most 2"),
        ):
            with self.subTest(with_it=with_it, without=without):
                found = libraries.settled(self.tries(with_it, without))
                if why:
                    self.assertIn("dropped for certain", found)
                    self.assertIn(why, found)
                else:
                    self.assertIsNone(found)

    def test_when_a_library_stays_for_certain(self):
        for with_it, without, stays in (
            ("r" * 9 + "s" * 6, "s" * 10, True), ("r" * 9 + "s" * 6, "s" * 9, False),  # 5 more without it can still be right, and then 6.
            ("r" * 9 + "s" * 5, "w" + "s" * 9, True), ("r" * 9 + "s" * 5, "s" * 10, False),  # The missing one can still be wrong but passed.
            ("r" * 8 + "s" * 6, "w" + "s" * 14, False), ("r" * 9 + "ww" + "s" * 4, "ww" + "s" * 8, True), ("r" * 9 + "ww" + "s" * 4, "w" + "s" * 9, False),
        ):
            with self.subTest(with_it=with_it, without=without):
                found = libraries.settled(self.tries(with_it, without))
                self.assertEqual("stays for certain" in (found or ""), stays)

    def test_skipping_never_changes_a_decision(self):
        """Every possible end of a library, in small steps: once it is settled, all ends say the same as the rule, and until then both are possible."""
        luck = random.Random(6)
        for _ in range(400):
            odds = [luck.choice(("rrrs", "rw", "rsw", "s", "ssr", "w")) for _ in libraries.WAYS]
            made = [luck.randint(0, 15) for _ in libraries.WAYS]
            have = ["".join(luck.choice(some) for _ in range(number)) for some, number in zip(odds, made)]
            ends = {libraries.decide(self.tries(*(letters + "".join(end).ljust(15, end[0])[:15 - len(letters)] for letters, end in zip(have, both))), 3)[:4] for both in itertools.product(("r", "w", "s"), repeat=2)}
            found = libraries.settled(self.tries(*have))
            self.assertEqual(len(ends) == 1, found is not None, have)
            if found:
                self.assertEqual({found[:4]}, ends)

    def test_the_report_of_a_library_that_was_stopped_early(self):
        report = libraries.library_report(self.tries("r" + "s" * 7, "s" * 7))
        self.assertIn("- Chart.js 4.6.5: dropped for certain: it can get at most 8 right, and needs 9. 15 tries were made, and 15 were skipped.", report)
        self.assertIn("| Chart.js 4.6.5 | with | 1 of 8 |", report)
        self.assertNotIn("of 15 |", report)
        self.assertIn("- Kontra 10.0.2: not decided yet", report)

    def test_the_command_skips_only_what_is_certain(self):
        asked = []

        def try_request(one, way, model, chat, number):
            asked.append((one.library, way))
            return library_row(one, way, number, one.library != "sql" and way == "with", False)
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(command, "RESULTS", Path(folder)), mock.patch.object(command, "connect"), mock.patch.object(command, "prove_libraries"), \
                mock.patch.object(libraries, "try_request", try_request), contextlib.redirect_stdout(io.StringIO()) as screen:
            command.run_libraries("fake", 3)
            made = list(asked)
            command.run_libraries("fake", 3)
        self.assertEqual(asked, made)  # Going on doesn't bring back what was skipped.
        self.assertEqual([sum(name == library for library, _ in asked) for name in libraries.LIBRARIES], [19, 19, 7, 19])  # With 15 right, 4 misses without the library settle it. With none right, 7 tries do.
        self.assertEqual(screen.getvalue().count("Skipping the rest of A database"), 2)
        self.assertEqual(asked[:8], [(one.library, way) for _, one, way in libraries.order()[:8]])

    def test_tries_from_before_the_correction_are_made_again(self):
        asked = []

        def try_request(one, way, model, chat, number):
            asked.append((one.library, way))
            return library_row(one, way, number, True)
        old = [{name: value for name, value in library_row(one, way, number, False).items() if name != "corrected"} | {"suite": libraries.requests_id()} for number, one, way in libraries.order(1)]
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(command, "RESULTS", Path(folder)), mock.patch.object(command, "connect"), mock.patch.object(command, "prove_libraries"), \
                mock.patch.object(libraries, "try_request", try_request), contextlib.redirect_stdout(io.StringIO()):
            for row in old:
                command.save_row("libraries.jsonl", row)
            command.run_libraries("fake", 1)
            command.run_libraries("fake", 1)
            report = (Path(folder) / "LIBRARIES.md").read_text(encoding="utf-8")
        self.assertEqual(asked, [("kontra", "with")] * 5)
        self.assertIn("| Kontra 10.0.2 | with | 5 of 5 |", report)
        self.assertIn("| Kontra 10.0.2 | without | 0 of 5 |", report)

    def test_it_goes_on_after_a_stop_and_after_a_crash(self):
        asked = []

        def try_request(one, way, model, chat, number):
            asked.append((one.id, way, number))
            if len(asked) == 3:
                raise KeyError("a mistake in the program")
            if len(asked) == 5:
                raise KeyboardInterrupt
            return library_row(one, way, number, True)
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(command, "RESULTS", Path(folder)), mock.patch.object(command, "connect"), mock.patch.object(command, "prove_libraries"), \
                mock.patch.object(libraries, "try_request", try_request), contextlib.redirect_stdout(io.StringIO()) as screen:
            with self.assertRaises(KeyboardInterrupt):
                command.run_libraries("fake", 1)
            self.assertIn("KeyError", (Path(folder) / "libraries-crashes.txt").read_text(encoding="utf-8"))
            self.assertEqual(len(command.read_results(libraries.requests_id(), "libraries.jsonl")), 3)
            command.run_libraries("fake", 1)
            self.assertEqual(len(command.read_results(libraries.requests_id(), "libraries.jsonl")), 40)
            self.assertIn("5 of 5", (Path(folder) / "LIBRARIES.md").read_text(encoding="utf-8"))
        self.assertIn("3 of 40 are done already.", screen.getvalue())
        self.assertEqual((asked[2], asked[4]), (asked[5], asked[6]))

    def test_nothing_starts_if_a_library_does_not_load(self):
        with mock.patch.object(libraries, "prove", lambda name: ["chart-bars, with the library: this right answer fails."] if name == "chart" else []), contextlib.redirect_stdout(io.StringIO()) as screen:
            with self.assertRaisesRegex(SystemExit, "Stopped before the AI did anything.+\n- chart-bars"):
                command.prove_libraries()
        self.assertIn("no  Charts", screen.getvalue())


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

    def test_the_score_with_fixes_decides(self):
        results = [row | {"model": model} for model in "ab" for row in self.rows(80 if model == "a" else 70, 100)]
        coding = sum(not row["task"].startswith("plan/") for row in self.rows(0, 100))
        fixed = [{"model": model, "first_passed": number < 40, "passed": number < passes} for model, passes in (("a", 60), ("b", 70)) for number in range(coding)]
        text = build_report(results, retries=fixed)
        self.assertIn("Best model: b. Of its coding answers, 50% pass at the first try and 88% with up to 3 fixes", text)
        self.assertNotIn("Left out", text)
        # A model whose fixes are not complete can't win with half a score.
        text = build_report(results, retries=fixed[:-1])
        self.assertIn("Best model: a.", text)
        self.assertIn("Left out, because their fixes were not measured with the current practice tests: b.", text)
        self.assertIn("Best model: a at 80%, without any fixes.", build_report(results))

    def test_incomplete(self):
        self.assertIn("No decision yet", build_report(self.rows(20, 20)))

    def test_retry_section(self):
        rows = [
            {"model": "m", "task": "function/a", "first_passed": f, "passed": p, "practice_passed": d, "fixes": x, "seconds": 9}
            for f, p, d, x in ((True, True, True, 0), (False, True, True, 1), (True, False, False, 3), (False, False, True, 2))
        ]
        text = build_retry_report(self.rows(5, 5), rows)
        self.assertIn("| m | 50% | 50% | 1 | 1 | 1 | 9s |", text)
        self.assertIn("4 of 5", text)
        self.assertEqual(build_retry_report([], []), "")


class Chip(unittest.TestCase):
    def rows(self, place, seconds, passed=True, count=20):
        chip, layers = ("Intel(R) Iris(R) Xe Graphics", "33/33") if place == "chip" else (None, None)
        return [{"place": place, "task": f"function/{n}", "seconds": seconds, "passed": passed, "tokens_per_second": 60 / seconds, "chip": chip, "layers": layers} for n in range(count)]

    def test_the_log_names_the_chip(self):
        line = 'time=2027-01-01T05:04:56Z level=INFO source=types.go:32 msg="inference compute" id=0 filter_id="" library={} compute="" name=Vulkan0 description={} libdirs=ollama,vulkan driver=0.0 pci_id=0000:00:02.0 type=iGPU total="7.8 GiB" available="7.0 GiB"\n'
        log = line.format("Vulkan", '"Intel(R) Iris(R) Xe Graphics"')
        self.assertEqual(read_chip(log + "load_tensors: offloaded 20/33 layers to GPU\n"), ("Intel(R) Iris(R) Xe Graphics", "20/33"))
        self.assertEqual(read_chip(log), ("Intel(R) Iris(R) Xe Graphics", None))
        self.assertEqual(read_chip(line.format("cpu", "cpu")), (None, None))

    def test_the_chip_has_to_be_faster_and_right(self):
        processor = self.rows("processor", 30, count=5)
        self.assertTrue(is_chip_better(processor + self.rows("chip", 10)))
        self.assertFalse(is_chip_better(processor + self.rows("chip", 29)))
        self.assertFalse(is_chip_better(processor + self.rows("chip", 10, passed=False)))
        self.assertFalse(is_chip_better(processor))

    def test_a_crash_on_the_chip_does_not_end_the_test(self):
        asked = []
        with tempfile.TemporaryDirectory() as folder, mock.patch.multiple(
            command, RESULTS=Path(folder), connect=lambda models: ("1", {"new": {}}), models_folder=lambda model: folder,
            call=lambda path, body=None, timeout=0: {"models": []}, test_chip=mock.Mock(side_effect=ConnectionResetError("gone")),
            own_ollama=lambda log, **settings: contextlib.nullcontext(asked.append(settings["OLLAMA_IGPU_ENABLE"])),
            run=lambda models, runs, timeout: Path(folder, "REPORT.md").write_text("done"), run_retries=mock.Mock(),
        ), contextlib.redirect_stdout(io.StringIO()) as shown:
            command.test_laptop(["new"], 5, 600)
        self.assertEqual(asked, ["0"])
        self.assertIn("Ollama stopped on the graphics chip: gone", shown.getvalue())

    def test_report(self):
        report = build_chip_report(self.rows("processor", 30, count=5) + self.rows("chip", 10))
        self.assertIn("| Processor | 5 of 5 | 150s for 5 | 2.0 | none |", report)
        self.assertIn("| Intel(R) Iris(R) Xe Graphics | 20 of 20 | 50s for 5 | 6.0 | 33/33 |", report)
        self.assertIn("**the chip**", report)
        self.assertEqual(build_chip_report([]), "")
        build_chip_report(self.rows("processor", 30, count=5))


@unittest.skipUnless(find_browsers(), "This needs Edge, Chrome, or Chromium.")
class Pages(unittest.TestCase):
    CHANGES = {change.id: change for change in CHANGES}

    def made(self, name: str, *replies: str) -> dict:
        replies = list(replies)
        return try_change(self.CHANGES[name], "fake", lambda model, messages, **options: Reply(replies.pop(0), False), 1, drafts=1)

    def test_every_solution_is_right_and_no_start_is(self):
        for change in sum(SETS.values(), []):
            with self.subTest(change.id):
                self.assertIsNone(judge(change, change.solution))
                self.assertIsNotNone(judge(change, change.start))

    def test_mistakes_that_the_app_would_miss(self):
        changes = {change.id: change for change in sum(SETS.values(), [])}
        for name, right, wrong, problem in (
            ("tracker-biggest", "entries.length ? ", "true ? ", "Infinity"), ("tracker-share", " / 2", "", "Each pays: $30.50"), ("tracker-limit", "amount > 1000", "amount >= 1000", "Everything: $1052.00"),
            ("todo-next", "= tasks.filter((task) => !task.done)", "= [...tasks]", "Next: Milk"), ("todo-busy", ".filter((task) => !task.done)", "", "still shows"),
            ("tracker-reset", "entries.length = 0;\n  save();", "entries.length = 0;\n  show();", "still shows"),
            ("tracker-average", "/ entries.length", "/ 2", "Average: $40.00"), ("todo-late", "< new Date()", "<= new Date()", "still shows"), ("tracker-future", "date > new Date()", "date >= new Date()", "Everything: $52.00"),
            ("tracker-undo", "deleted = null;\n  save();", "deleted = null;\n  show();", "doesn't show"), ("todo-later", "getDate() + 1", "getDate() + 2", "2026-01-06"), ("todo-sort", "byName ? ", "!byName ? ", "The order is"),
            ("bank-group", "/market/i", "/green/i", "what went out for Food"),
            ("bank-over", "> 50000", ">= 50000", "still shows"), ("bank-loan", "find('loan').value) * 100", "find('loan').value)", "$443.21"), ("bank-find", "payment.text.toLowerCase()", "payment.text", "Green Market"),
            ("game-computer", "gap)));", "-gap)));", "never hits"), ("game-winner", "  stop();\n", "", "3 : 2"), ("game-faster", "* 1.05", "* 1", "has to be faster"), ("game-wall", "hit(ball.right > 0 ? -1 : 1)", "say('Wall')", "never hits"),
            ("bank-coffee", "/coffee/i", "/Coffee/", "what went out for Treats"), ("bank-sort", "a.cents - b.cents", "b.cents - a.cents", "The order is"), ("bank-average", "went / months", "went / 2", "Average month: $435.30"), ("bank-expensive", "> 100000", ">= 100000", "still shows"),
            ("bank-forget", "value = '';\n  save();", "value = '';\n  show();", "still shows"), ("game-space", "running = !running", "running = false", "once more"), ("game-time", "30 * 60", "20 * 60", "still shows"), ("game-second", "  if (!running) return;\n", "", "After Stop"), ("game-names", " Ben`", "`", "Ben"),
        ):
            with self.subTest(name):
                files = changes[name].solution
                self.assertEqual(files["script.js"].count(right), 1)
                self.assertIn(problem, judge(changes[name], files | {"script.js": files["script.js"].replace(right, wrong)}) or "")

    def test_the_engine_accepts_a_solution(self):
        for name in ("tracker-paid", "todo-crossed"):
            row = self.made(name, (WEB / "solutions" / f"{name}.md").read_text(encoding="utf-8"))
            self.assertEqual((row["accepted"], row["passed"], row["fixes"], row["detail"]), (True, True, 0, "ok"))

    def test_a_wrong_change_that_the_engine_accepts_is_noticed(self):
        # The button is there, so the app's check passes. It also deletes what isn't done.
        solution = (WEB / "solutions" / "todo-clear.md").read_text(encoding="utf-8")
        row = self.made("todo-clear", solution.replace("tasks.filter((task) => !task.done)", "[]"))
        self.assertEqual((row["accepted"], row["passed"]), (True, False))
        self.assertIn('doesn\'t show "Bread"', row["detail"])
        self.assertIn("| fake | x | 0 of 1 | 0 | 1 | 0 |", build_page_report([row | {"way": "x"}], "first"))

    def test_a_request_goes_through_the_manager(self):
        change = {change.id: change for change in SETS["starts"]}["game-sound"]
        step = json.dumps({"steps": [{"title": "Make a sound", "kind": "change", "goal": change.goal}]})
        solution = (WEB / "solutions" / "game-sound.md").read_text(encoding="utf-8")
        for replies, expected in (([step, '{"kind": "sound"}', solution], (True, True, 0, "ok")), ([step, *['{"kind": "bounce"}'] * 3], (False, False, 0, "The Manager found no check"))):
            replies = list(replies)
            row = try_change(change, "fake", lambda model, messages, **options: Reply(replies.pop(0), False), 1, drafts=1)
            self.assertEqual((row["accepted"], row["passed"], row["fixes"]), expected[:3])
            self.assertIn(expected[3], row["detail"])

    def test_the_laptops_false_pass_is_noticed(self):
        broken = "function show() {\n  if (!entries.length) return say('Nothing here yet');\n  showList();\n  showTotals();\n}\n"
        start = self.CHANGES["tracker-empty"].start
        script = start["script.js"].replace("function show() {\n  showList();\n  showTotals();\n}\n", broken)
        self.assertNotEqual(script, start["script.js"])
        self.assertIn("still shows", judge(self.CHANGES["tracker-empty"], start | {"script.js": script}))

    def test_the_same_try_gets_the_same_question(self):
        asked = []
        for number in (1, 1, 2):
            try_change(self.CHANGES["tracker-note"], "fake", lambda model, messages, **options: asked.append(messages) or Reply("No.", False), number, drafts=1)
        self.assertEqual(asked[:4], asked[4:8])
        self.assertNotEqual(asked[:4], asked[8:])

    def test_a_step_that_gets_stuck(self):
        row = self.made("tracker-count", *["I can't do that."] * 4)
        self.assertEqual((row["accepted"], row["passed"], row["fixes"]), (False, False, 3))

    def test_the_report_card_rates_pages(self):
        row = {"suite": "s", "model": "m", "task": "function/a", "run": 1, "passed": True, "detail": "ok", "seconds": 1, "tokens_per_second": 1, "memory_gb": 1, "quantization": "Q4"}
        self.assertIn("| Change a web page | Not measured yet |", build_report([row]))
        pages = [{"model": "m", "passed": passed} for passed in (True, True, False)]
        self.assertIn("| Change a web page | Shaky (67%) |", build_report([row], pages=pages))


@unittest.skipUnless(find_browsers(), "needs a browser")
class BigProject(unittest.TestCase):
    PLAN = "## Goal\nA page for your expenses.\n\n## Features\n- A text for an empty list\n- A warning about the budget\n- A note\n- A shop\n- A second list\n\n## Done when\n- You add an expense."

    def steps(self, title: str, goal: str, words: str, when: str) -> list[str]:
        return [json.dumps({"steps": [{"title": title, "kind": "change", "goal": goal}]}), json.dumps({"kind": "words"}), json.dumps({"words": words, "when": when})]

    def test_it_is_built_in_parts_and_goes_on_after_a_stop(self) -> None:
        empty = self.steps("Say when it is empty", "When the list is empty, the page says 'Nothing here yet'.", "Nothing here yet", "the list is empty")
        budget = self.steps("Warn", "When the total is above $500, the page says 'Over budget'.", "Over budget", "there are entries in the list")
        solved = [(WEB / "solutions" / f"tracker-{name}.md").read_text(encoding="utf-8") for name in ("empty", "budget")]
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder, mock.patch("benchmark.project.IDEA", "I want to track my expenses."):
            with self.assertRaises(ModelError):
                build(Path(folder), "test", FakeModel(self.PLAN, *empty, ModelError("Ollama stopped answering.")))
            model = FakeModel(solved[0], *budget, solved[1].replace("  showTotals();", "  showTotals();\n  find('empty').hidden = entries.length > 0;").replace('<p id="budget"', '<p id="empty">Nothing here yet</p>\n  <p id="budget"'))
            result = build(Path(folder), "test", model)
            self.assertEqual(build(Path(folder), "test", FakeModel())["wishes"], result["wishes"])
        self.assertEqual((model.replies, result["parts"], [step["state"] for step in result["steps"]]), ([], 2, ["done", "done"]))
        self.assertEqual([wish for wish, problem in result["wishes"].items() if not problem], ["tracker-empty", "tracker-budget"])
        self.assertIn("| 2 | 2 | 2 | 0 | 0 | 0 | 2 of 12 |", project_report(result))
        result["steps"][1]["changed"], result["steps"][0]["state"], result["without"] = False, "skipped", ["A shop"]
        self.assertIn("| 2 | 2 | 0 | 1 | 1 | 1 | 2 of 12 |", project_report(result))
        self.assertIn("| changed nothing | 0 |", project_report(result))
        self.assertIn("Without a check:\n- A shop", project_report(result))

    def test_the_command_shows_what_happens(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder, contextlib.redirect_stdout(io.StringIO()) as screen:
            with mock.patch.object(command, "FOLDER", Path(folder)), mock.patch.object(command, "connect"), mock.patch.object(command.ollama, "chat", FakeModel(self.PLAN, ModelError("Ollama stopped answering."))):
                with self.assertRaises(ModelError):
                    command.run_project("test", 1)
        self.assertIn("Manager: Started the project Project.", screen.getvalue())

    def test_every_wish_is_in_the_idea(self) -> None:
        self.assertEqual(IDEA.count("\n- "), len(WISHES))


if __name__ == "__main__":
    unittest.main()
