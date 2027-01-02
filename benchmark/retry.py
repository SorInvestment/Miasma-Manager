"""Retry mode: show the model its failed practice tests, let it try again, then grade with the hidden tests.

The hidden tests are never shown. This file is separate from grade.py so that adding or changing
retries does not invalidate saved one-attempt results.
"""
import hashlib
import re
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

from .grade import TEST_TIMEOUT, extract_files, grade_code
from .tasks import Task

MAX_FIXES = 3
MAX_FEEDBACK = 1500
NORMAL_TEMPERATURE = 0.2
REPEAT_TEMPERATURE = 0.8
NO_CODE = "I could not find any code in your reply."


def retry_id(tasks: list[Task]) -> str:
    """Changes whenever the practice tests or retry rules change."""
    digest = hashlib.sha256(Path(__file__).read_text(encoding="utf-8").encode())
    for task in tasks:
        if task.group != "plan":
            digest.update((task.path / "practice_tests.py").read_text(encoding="utf-8").encode())
    return digest.hexdigest()[:10]


def practice(task: Task, files: dict[str, str]) -> str | None:
    """Run the practice tests. Return None if they pass, or the errors to show the model."""
    if not files:
        return NO_CODE
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        for name, code in {**task.start, **files}.items():
            Path(folder, name).write_text(code, encoding="utf-8")
        tests = (task.path / "practice_tests.py").read_text(encoding="utf-8")
        Path(folder, "practice_tests.py").write_text(tests, encoding="utf-8")
        try:
            result = subprocess.run(
                [sys.executable, "-m", "unittest", "practice_tests"],
                cwd=folder, stdin=subprocess.DEVNULL, capture_output=True,
                text=True, encoding="utf-8", errors="replace", timeout=TEST_TIMEOUT,
            )
        except subprocess.TimeoutExpired:
            return "The tests never finished. The code may have an endless loop."
        places = {folder, str(Path(folder).resolve())}
    output = result.stderr
    if result.returncode == 0 and re.search(r"^Ran [1-9]\d* tests?.*^OK", output, re.MULTILINE | re.DOTALL):
        return None
    output = re.sub(r"^(Ran \d+ tests?) in .*$", r"\1", output, flags=re.MULTILINE)  # The time is another one in every run, and the same question should get the same answer.
    for place in sorted(places, key=len, reverse=True):
        output = output.replace(place, "").replace('File "/', 'File "').replace('File "\\', 'File "')
    # Keep each failure, without the progress line, separators, and pointer marks.
    lines = [line for line in output.splitlines() if line.strip() and not re.fullmatch(r"[\s.EF=\-~^]+", line)]
    return "\n".join(lines)[:MAX_FEEDBACK] or "The program stopped before the tests could run."


def fix_messages(task: Task, reply: str, errors: str, repeated: bool = False) -> list[dict[str, str]]:
    request = f"I ran some tests on your code and they did not pass:\n\n{errors}\n\n"
    if " != " in errors:
        request += "In each `A != B` line, A is what your code gave and B is the correct answer.\n\n"
    if repeated:
        request += "Your last fix was the same code as before, so it failed the same way. Change your approach.\n\n"
    request += (
        "Find the cause and fix it. Reply with the complete contents of every file you change, in the same format as before."
    )
    # Only the latest answer is kept, so repeated fixes do not overflow the context.
    return [*task.messages(), {"role": "assistant", "content": reply}, {"role": "user", "content": request}]


def retry(task: Task, first_reply: str, ask: Callable[[list[dict], int, float], dict | None]) -> dict:
    """Give the model up to MAX_FIXES chances to pass the practice tests, starting from its saved first answer."""
    expected = list(task.solution)
    reply = first_reply
    files = extract_files(reply, expected)
    errors = practice(task, files)
    replies, tokens, repeated = [], 0, False
    started = time.monotonic()
    while errors and len(replies) < MAX_FIXES:
        # A model that repeats itself needs more randomness to get unstuck.
        temperature = REPEAT_TEMPERATURE if repeated else NORMAL_TEMPERATURE
        response = ask(fix_messages(task, reply, errors, repeated), len(replies) + 1, temperature)
        if response is None:
            break
        reply = response["message"]["content"]
        replies.append(reply)
        tokens += response.get("eval_count", 0)
        # A fix may only include the file that changed.
        updated = {**files, **extract_files(reply, expected)}
        repeated = updated == files
        files = updated
        errors = practice(task, files)
    passed, detail = grade_code(task, files)
    return {
        "passed": passed, "detail": detail, "practice_passed": errors is None, "fixes": len(replies),
        "seconds": round(time.monotonic() - started, 1), "tokens": tokens, "replies": replies,
    }
