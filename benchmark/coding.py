"""The 16 coding tasks as steps for the app's own engine, the same way it does them for a player.

Each step gets the cases of its practice tests as checks. As in the app, the agent reads them before its first answer.
The hidden tests decide whether the code is really right, and the agent never sees those.
"""
import hashlib
import json
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

from engine.agent import keep_rest, read_reply
from engine.core import Engine
from engine.project import APP

from .grade import grade_code
from .tasks import GROUPS, Task


def run(*words: str, file: str = "", text: str = "", typed: str = "", code: int | None = None) -> str:
    """A check that starts a script with words after its name, such as: python tip.py 50 20 4"""
    lines = ["import subprocess, sys", *([f"open({file!r}, 'w').write({text!r})"] if file else [])]
    call = f"subprocess.run([sys.executable, {', '.join(map(repr, words))}], input={typed!r}, capture_output=True, text=True)"
    if code is None:
        return "; ".join([*lines, f"{call}.stdout"])
    return "; ".join([*lines, f"ended = {call}", f"[ended.returncode, (ended.stdout + ended.stderr).strip()[:{code}]]"])


def raises(call: str) -> str:
    return f"found = None\ntry:\n    {call}\nexcept ValueError:\n    found = 'ValueError'\nfound"


TOP = "date,category,amount\n"
CHECKS = {
    "function/count_vowels": [("count_vowels('banana')", 3), ("count_vowels('IDEA')", 3), ("count_vowels('yes')", 1), ("count_vowels('')", 0), ("count_vowels('sky')", 0)],
    "function/format_duration": [
        ("format_duration(8)", "8s"), ("format_duration(0)", "0s"), ("format_duration(187)", "3m 07s"), ("format_duration(7384)", "2h 03m 04s"), ("format_duration(7200)", "2h 00m 00s"),
        (raises("format_duration(-20)"), "ValueError"),
    ],
    "function/password_problems": [
        ("password_problems('Mountain42')", []), ("password_problems('Cat7')", ["too short"]), ("password_problems('Mountains')", ["no digit"]),
        ("password_problems('mountain42')", ["no uppercase letter"]), ("password_problems('Big Mountain 42')", ["contains a space"]),
    ],
    "function/top_scores": [
        ("top_scores([('Kim', 3), ('Lee', 8), ('Pat', 5)], 2)", [("Lee", 8), ("Pat", 5)]), ("top_scores([('Kim', 7), ('Kim', 2)], 5)", [("Kim", 7)]), ("top_scores([('Sue', 4), ('Dan', 4)], 1)", [("Dan", 4)]),
        ("scores = [('Pat', 1), ('Kim', 6)]; top_scores(scores, 2); scores", [("Pat", 1), ("Kim", 6)]), ("top_scores([('Kim', -9), ('Kim', -4), ('Lee', -6)], 2)", [("Kim", -4), ("Lee", -6)]), ("top_scores([], 2)", []),
    ],
    "bugfix/binary_search": [("find([1, 5, 9], 1)", 0), ("find([1, 5, 9], 5)", 1), ("find([1, 5, 9], 9)", 2), ("find([1, 5, 9], 6)", -1), ("find([], 5)", -1)],
    "bugfix/cold_weather": [("summarize([70, 80])", {"high": 80, "low": 70, "average": 75.0}), ("summarize([-4, -6])", {"high": -4, "low": -6, "average": -5.0}), ("summarize([])", None)],
    "bugfix/shared_list": [("add_item('bread'); add_item('apples')", ["apples"]), ("mine = ['rice']; add_item('beans', mine); mine", ["rice", "beans"])],
    "bugfix/tic_tac_toe": [
        ("winner([[' ', ' ', ' '], [' ', ' ', ' '], [' ', ' ', ' ']])", None), ("winner([[' ', ' ', ' '], ['X', 'X', ' '], ['O', 'O', 'O']])", "O"),
        ("winner([['O', ' ', 'X'], ['O', 'X', ' '], ['X', ' ', ' ']])", "X"), ("winner([['O', 'X', ' '], ['X', 'O', ' '], ['X', ' ', 'O']])", "O"),
    ],
    "script/expenses": [
        (run("expenses.py", "spending.csv", file="spending.csv", text=TOP + "2026-02-01,rent,500\n2026-02-02,fun,20.50\n2026-02-03,fun,9.50\n"), "rent: 500.00\nfun: 30.00\nTOTAL: 530.00\n"),
        (run("expenses.py", "spending.csv", file="spending.csv", text=TOP + "2026-02-01,rent,unknown\n2026-02-02,fun,20\n"), "fun: 20.00\nTOTAL: 20.00\n"),
        (run("expenses.py", "spending.csv", file="spending.csv", text=TOP + '2026-02-01,"snacks, drinks",6\n'), "snacks, drinks: 6.00\nTOTAL: 6.00\n"),
        (run("expenses.py", "spending.csv", file="spending.csv", text=TOP), "TOTAL: 0.00\n"),
    ],
    "script/guessing_game": [
        (run("guess.py", "20", typed="5\n30\n20\n"), "Too low\nToo high\nCorrect! Guesses: 3\n"), (run("guess.py", "20", typed="dog\n20\n"), "Not a number\nCorrect! Guesses: 1\n"),
        (run("guess.py", "20", typed="dog\ncat\n20\n"), "Not a number\nNot a number\nCorrect! Guesses: 1\n"),
    ],
    "script/tip_calculator": [
        (run("tip.py", "80", "25", "2"), "Tip: $20.00\nTotal: $100.00\nEach: $50.00\n"), (run("tip.py", "80", "25", code=6), [1, "Error:"]), (run("tip.py", "80", "25", "0", code=6), [1, "Error:"]),
    ],
    "script/word_count": [
        (run("words.py", "story.txt", file="story.txt", text="Red fish, blue fish! Red FISH; one blue fish?"), "fish: 4\nblue: 2\nred: 2\n"),
        (run("words.py", "story.txt", file="story.txt", text="moon star comet asteroid"), "asteroid: 1\ncomet: 1\nmoon: 1\n"), (run("words.py", "missing.txt", code=14), [1, "File not found"]),
    ],
    "two_file/low_stock": [
        ("Item('lamp', 4).is_low()", True), ("Item('lamp', 7).is_low()", False), ("Item('lamp', 15, 20).is_low()", True), ("stock_report([Item('lamp', 2), Item('mug', 30)])", "lamp: 2 (LOW)\nmug: 30\nLow items: 1"),
        ("stock_report([Item('mug', 30)])", "mug: 30\nLow items: 0"), ("stock_report([])", "Low items: 0"), ("stock_report([Item('lamp', 1)])", "lamp: 1 (LOW)\nLow items: 1"),
    ],
    "two_file/member_discount": [
        ("price_with_tax(200)", 214.0), ("price_with_tax(200, True)", 192.6), ("cart_total([('lamp', 50), ('mug', 10)])", 64.2), ("cart_total([('lamp', 50), ('mug', 10)], member=True)", 57.78),
        ("hasattr(__import__('pricing'), 'final_price')", False), ("cart_total([])", 0), ("cart_total([], member=True)", 0),
    ],
    "two_file/quiz_levels": [
        ("QUESTIONS[0]['level']", "easy"), ("QUESTIONS[2]['level']", "hard"), ("len(get_questions('hard'))", 1), ("len(get_questions())", 3),
        ("grade(['PARIS', ' 4 ', 'canberra'])", "3/3 correct"), ("grade(['perth'], 'hard')", "0/1 correct"),
    ],
    "two_file/todo_remove": [
        ("remove_task(['wash car', 'read book'], 1)", "wash car"), ("tasks = ['wash car', 'read book']; remove_task(tasks, 1); tasks", ["read book"]), (raises("remove_task(['wash car'], 0)"), "ValueError"),
        ("handle('remove 2', ['wash car', 'read book'])", "Removed: read book"), ("handle('remove 5', ['wash car'])", "No such task"), ("handle('remove book', ['wash car'])", "No such task"),
        ("handle('add wash car', [])", "Added: wash car"), (raises("remove_task(['wash car', 'read book'], -2)"), "ValueError"),
    ],
}


def rules_id() -> str:
    return hashlib.sha256(json.dumps(CHECKS).encode()).hexdigest()[:10]


def checks_for(task: Task) -> list[dict]:
    return [{"call": call, "gives": repr(gives)} for call, gives in CHECKS[task.id]]


def try_task(task: Task, model: str, chat: Callable, number: int) -> dict:
    """Let the app's agent do one task as a step of a new project, and grade what the player would get."""
    def ask(name: str, messages: list[dict], seed: int = 0, **options):
        return chat(name, messages, seed=seed + number * 1000, **options)

    names, wish, began = list(task.solution), (task.path / "prompt.md").read_text(encoding="utf-8").strip(), time.monotonic()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        engine = Engine(Path(folder), model, ask)
        name = engine.start_project("Code")
        engine.update("projects", name, approved=1, allowed=1)
        if task.start:
            engine.code(name).apply(task.start, "The code before the change", APP)
        title = task.id.partition("/")[2].replace("_", " ").capitalize()
        engine.queue(name, "upgrader" if task.start else "builder", title, wish, names, checks_for(task))
        done = engine.work(name)
        answers = engine.answers(done["id"])
    accepted, files = done["state"] == "needs you", done["result"] or {}
    first, _ = read_reply(answers[0]["text"], names) if answers else ({}, "")
    first = {name: keep_rest(task.start.get(name, ""), code, name, wish)[0] for name, code in first.items()}  # As the app puts it into the project.
    passed, detail = grade_code(task, files)
    return {
        "task": task.id, "run": number, "model": model, "accepted": accepted, "passed": accepted and passed, "first_passed": grade_code(task, first)[0],
        "detail": detail if accepted else "\n".join(done["report"]["problems"])[:300], "fixes": max(0, len(answers) - 1), "seconds": round(time.monotonic() - began, 1), "answers": [answer["text"] for answer in answers],
    }


def coding_report(rows: list[dict]) -> str:
    lines = []
    for model in dict.fromkeys(row["model"] for row in rows):
        found = [row for row in rows if row["model"] == model]
        right = sum(row["passed"] for row in found)
        lines += [
            "", "## Coding steps through the app's own engine", "",
            "| Model | Right at once | Right with fixes | Wrongly marked done | Got stuck | Right answers broken |", "|---|---|---|---|---|---|",
            f"| {model} | {sum(row['first_passed'] for row in found)} of {len(found)} | {right} of {len(found)} | {sum(row['accepted'] and not row['passed'] for row in found)} "
            f"| {sum(not row['accepted'] for row in found)} | {sum(row['first_passed'] and not row['passed'] for row in found)} |", "",
            "| Task type | Right |", "|---|---|",
        ]
        for group, title in GROUPS.items():
            if same := [row for row in found if row["task"].startswith(f"{group}/")]:
                lines.append(f"| {title} | {sum(row['passed'] for row in same)} of {len(same)} |")
        for row in found:
            if not row["passed"]:
                lines.append(f"\n{row['task']}, run {row['run']}, {'wrongly marked done' if row['accepted'] else 'stuck'}: {row['detail'].splitlines()[0] if row['detail'] else ''}")
    return "\n".join(lines) + "\n"
