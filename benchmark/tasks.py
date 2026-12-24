import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

TASKS_DIR = Path(__file__).parent / "tasks"
GROUPS = {
    "function": "Write a function",
    "bugfix": "Fix a bug",
    "script": "Build a small script",
    "two_file": "Edit across two files",
    "plan": "Turn an idea into a plan",
}

CODE_RULES = """You are a coding assistant for beginners. Use Python 3 and only the standard library.

Reply with the complete contents of every file you create or change. Before each file, write its name on its own line like this:

FILE: example.py
```python
print("hello")
```"""

PLAN_RULES = """You help beginners plan small Python programs that run in the terminal. Do not write any code.

Reply with a short plan in under 300 words, using exactly these three headings:

## Goal
One or two sentences.

## Features
A bullet list of 3 to 8 features.

## Done when
A bullet list of at least 3 checks that prove the program works."""


@dataclass(frozen=True)
class Task:
    id: str
    group: str
    path: Path

    @property
    def start(self) -> dict[str, str]:
        return _read_folder(self.path / "start")

    @property
    def solution(self) -> dict[str, str]:
        return _read_folder(self.path / "solution")

    def messages(self) -> list[dict[str, str]]:
        prompt = (self.path / "prompt.md").read_text(encoding="utf-8")
        for name, code in self.start.items():
            prompt += f"\nFILE: {name}\n```python\n{code}```\n"
        rules = PLAN_RULES if self.group == "plan" else CODE_RULES
        return [{"role": "system", "content": rules}, {"role": "user", "content": prompt}]


def _read_folder(folder: Path) -> dict[str, str]:
    if not folder.is_dir():
        return {}
    return {p.name: p.read_text(encoding="utf-8") for p in sorted(folder.iterdir()) if p.is_file()}


def load_tasks() -> list[Task]:
    return [
        Task(f"{group}/{path.name}", group, path)
        for group in GROUPS
        for path in sorted((TASKS_DIR / group).iterdir())
        if path.is_dir()
    ]


def suite_id(tasks: list[Task]) -> str:
    """Changes whenever a prompt, starting file, or grading rule changes, so old results are never mixed in."""
    digest = hashlib.sha256()
    for task in tasks:
        digest.update(json.dumps(task.messages()).encode())
        for name in ("test_task.py", "checklist.json"):
            if (task.path / name).exists():
                digest.update((task.path / name).read_text(encoding="utf-8").encode())
    digest.update((Path(__file__).parent / "grade.py").read_text(encoding="utf-8").encode())
    return digest.hexdigest()[:10]
