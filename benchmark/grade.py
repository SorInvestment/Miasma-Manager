import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from .tasks import Task

TEST_TIMEOUT = 30
BLOCK = re.compile(r"^[ \t]*```([^\n]*)\n(.*?)^[ \t]*```[ \t]*$", re.MULTILINE | re.DOTALL)
HEADINGS = ("goal", "features", "done when")


def extract_files(reply: str, expected: list[str]) -> dict[str, str]:
    """Match code blocks to the expected file names. Any other file name is ignored."""
    labeled, mentioned, unnamed = {}, {}, []
    previous_end = 0
    for match in BLOCK.finditer(reply):
        info, code = match.groups()
        before = reply[previous_end:match.start()].strip().splitlines()[-1:]
        first_line = [line for line in code.lstrip().splitlines()[:1] if line.startswith("#")]
        previous_end = match.end()

        def find(labels: list[str]) -> str | None:
            return next((n for label in labels for n in expected if re.search(rf"(?<![\w.]){re.escape(n)}\b", label)), None)

        # A line holding only a file name is a label. A sentence that mentions one may just explain how to run it.
        titles = [line for line in before if re.fullmatch(r"[\W_]*(file(name)?\b)?[\W_]*[\w.]+\.py[\W_]*", line, re.IGNORECASE)]
        language = info.strip().split(" ")[0].lower()
        if name := find([info, *titles, *first_line]):
            labeled[name] = code
        elif language not in ("", "python", "python3", "py"):
            continue
        elif name := find(before):
            mentioned.setdefault(name, code)
        else:
            unnamed.append(code)
    files = {**mentioned, **labeled}
    if not files and len(expected) == 1 and unnamed:
        files[expected[0]] = max(unnamed, key=len)
    return files


def grade_code(task: Task, files: dict[str, str]) -> tuple[bool, str]:
    if not files:
        return False, "no usable code in reply"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        for name, code in {**task.start, **files}.items():
            Path(folder, name).write_text(code, encoding="utf-8")
        tests = (task.path / "test_task.py").read_text(encoding="utf-8")
        Path(folder, "test_task.py").write_text(tests, encoding="utf-8")
        try:
            result = subprocess.run(
                [sys.executable, "-m", "unittest", "test_task"],
                cwd=folder, stdin=subprocess.DEVNULL, capture_output=True,
                text=True, encoding="utf-8", errors="replace", timeout=TEST_TIMEOUT,
            )
        except subprocess.TimeoutExpired:
            return False, "tests timed out"
    # Exit code alone is not enough: code that calls sys.exit(0) on import would look like a pass.
    if result.returncode == 0 and re.search(r"^Ran [1-9]\d* tests?.*^OK", result.stderr, re.MULTILINE | re.DOTALL):
        return True, "passed"
    lines = result.stderr.strip().splitlines()
    errors = [line for line in lines if re.match(r"\w*(Error|Exception|Exit)\b", line)]
    return False, (errors or lines or ["tests did not run"])[0][:300]


def grade_plan(task: Task, reply: str) -> tuple[bool, str]:
    sections, current = {}, None
    for line in reply.splitlines():
        heading = re.match(r"#+\s*(.+?)[\s:]*$", line.replace("*", "") if line.startswith("#") else "")
        if heading:
            current = heading.group(1).lower()
            sections[current] = []
        elif current:
            sections[current].append(line)

    def bullets(name: str) -> int:
        return sum(bool(re.match(r"([-*]|\d+[.)])\s+\S", line)) for line in sections.get(name, []))

    problems = [f"missing heading: {name}" for name in HEADINGS if name not in sections]
    if not "".join(sections.get("goal", [])).strip():
        problems.append("goal is empty")
    if not 3 <= bullets("features") <= 8:
        problems.append(f"{bullets('features')} features, expected 3 to 8")
    if bullets("done when") < 3:
        problems.append(f"{bullets('done when')} checks, expected at least 3")
    if "```" in reply:
        problems.append("contains a code block")
    if len(reply.split()) > 300:
        problems.append("over 300 words")
    topics = json.loads((task.path / "checklist.json").read_text(encoding="utf-8"))["topics"]
    text = reply.lower()
    problems += [f"does not mention: {words[0]}" for words in topics if not any(word in text for word in words)]
    return not problems, "; ".join(problems) or "passed"


def grade(task: Task, reply: str) -> tuple[bool, str]:
    reply = re.sub(r"<think>.*?</think>", "", reply, flags=re.DOTALL)
    if task.group == "plan":
        return grade_plan(task, reply)
    return grade_code(task, extract_files(reply, list(task.solution)))
