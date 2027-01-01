"""Ten changes to two small web pages. The app's own engine makes them, the same way it does for a player.

The agent sees the checks that the app would use. Whether a change is really right is decided by other ones, which it never sees.
"""
import hashlib
import json
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from engine.agent import keep_rest, read_reply
from engine.core import Engine
from engine.features import NOTHING_THERE, make_check, one_file, page_problem, read_form
from engine.page import use_anywhere
from engine.pages import START, START_CHECKS, with_new
from engine.project import PAGE

WEB = Path(__file__).parent / "web"
PLACES = {"one": "In one place", "several": "In several places", "looks": "How it looks", "older": "Without breaking an older feature"}
STARTS = {
    "tracker": (START, START_CHECKS),
    "todo": (
        {name: (WEB / "todo" / name).read_text(encoding="utf-8") for name in PAGE},
        [("order", {"field": "Due", "first": "low"}), ("delete", {}), ("refuse", {"field": "Task", "wrong": ""}), ("keep", {})],
    ),
}
RELOAD = {"do": "reload"}


def spend(amount: str, category: str = "Food", date: str = "2026-01-05", **more: str) -> dict:
    return {"do": "add", "entry": {"Amount": amount, "Category": category, "Date": date, **{name.replace("_", " "): text for name, text in more.items()}}, "exact": True}


def plan(task: str, due: str, **more: str) -> dict:
    return {"do": "add", "entry": {"Task": task, "Due": due, **more}, "exact": True}


def see(*texts: str) -> list[dict]:
    return [{"do": "see", "text": text} for text in texts]


def gone(*texts: str) -> list[dict]:
    return [{"do": "gone", "text": text} for text in texts]


def delete(text: str) -> dict:
    return {"do": "remove", "text": text}


def tick(task: str, done: str = "yes") -> dict:
    return {"do": "type", "into": "Done", "text": done, "near": task}


def crossed(text: str, no: bool = False) -> dict:
    return {"do": "look", "text": text, "style": "textDecorationLine", "has": "line-through", "no": no}


@dataclass(frozen=True)
class Change:
    id: str
    places: str
    title: str
    goal: str
    checks: list[tuple[str, dict]]  # The kinds the app has. It has none for how something looks.
    hidden: list[list[dict]] = field(repr=False)

    @property
    def page(self) -> str:
        return self.id.partition("-")[0]

    @property
    def start(self) -> dict[str, str]:
        return STARTS[self.page][0]

    @property
    def solution(self) -> dict[str, str]:
        """The right answer, written the way an agent replies: only what changes."""
        files, _ = read_reply((WEB / "solutions" / f"{self.id}.md").read_text(encoding="utf-8"), PAGE)
        return self.start | {name: keep_rest(self.start[name], code, name)[0] for name, code in files.items()}

    def make_checks(self) -> list[dict]:
        made = []
        for kind, about in self.checks:
            made.append(make_check(kind, with_new(read_form(self.start), [{"checks": made}]), **about) | {"files": PAGE})
        return made


THREE = [plan("Milk", "2026-01-07"), plan("Bread", "2026-01-05"), plan("Eggs", "2026-01-09")]
CHANGES = [
    Change(
        "tracker-count", "one", "Count the expenses", "The page shows how many expenses there are, such as 3 expenses.",
        [("words", {"words": "3 expenses", "when": "entries"})],
        [[spend("40"), spend("7.25", "Rent"), spend("300"), *see("3 expenses", "40", "7.25", "300"), delete("7.25"), *see("2 expenses"), *gone("3 expenses"), RELOAD, *see("2 expenses"), spend("12"), *see("3 expenses")]],
    ),
    Change(
        "tracker-empty", "one", "Say when there is nothing yet", "While there are no expenses, the page shows: Nothing here yet",
        [("words", {"words": "Nothing here yet", "when": "empty"})],
        [[*see("Nothing here yet"), spend("40"), *gone("Nothing here yet"), *see("40"), delete("40"), *see("Nothing here yet"), *gone("40"), spend("12"), *gone("Nothing here yet"), *see("12"), RELOAD, *gone("Nothing here yet"), *see("12")]],
    ),
    Change(
        "tracker-games", "one", "Add Games as a category", "A person can also pick Games as the category, and the list shows it.",
        [("choice", {"field": "Category", "choice": "Games"})],
        [[spend("40", "Games"), spend("12"), spend("5", "Other"), *see("Games: $40.00", "Food: $12.00", "Other: $5.00", "Everything: $57.00"), RELOAD, *see("Games: $40.00"), delete("40"), *see("Games: $0.00"), *gone("40")]],
    ),
    Change(
        "todo-left", "one", "Count what is left", "The page shows how many tasks are not done yet, such as 3 tasks left.",
        [("words", {"words": "3 tasks left", "when": "entries"})],
        [[*THREE, *see("3 tasks left"), tick("Milk"), *see("2 tasks left", "Milk"), *gone("3 tasks left"), RELOAD, *see("2 tasks left"), tick("Milk", "no"), *see("3 tasks left"), delete("Eggs"), *see("2 tasks left"), *gone("Eggs")]],
    ),
    Change(
        "tracker-note", "several", "Add a note to each expense", "The form asks for a note too, in a field called Note. It can stay empty. Each expense in the list shows its note.",
        [("field", {"new": {"name": "Note", "type": "text"}})],
        [[spend("40", Note="Pizza"), spend("12", Note=""), *see("Pizza", "12", "Everything: $52.00"), RELOAD, *see("Pizza"), delete("40"), *gone("Pizza"), *see("12")]],
    ),
    Change(
        "tracker-paid", "several", "Keep track of cash and card",
        "The form asks how it was paid, in a field called Paid with, with the choices Cash and Card. Each expense in the list shows it. The totals also show how much was paid with Cash, and how much with Card.",
        [("field", {"new": {"name": "Paid with", "type": "choice", "choices": ["Cash", "Card"]}}), ("total", {"field": "Amount", "each": "Paid with"})],
        [[spend("40", Paid_with="Cash"), spend("15", Paid_with="Card"), spend("8", "Rent", Paid_with="Cash"), spend("5", "Travel", Paid_with="Card"), *see("48", "20", "Food: $55.00", "Rent: $8.00", "Everything: $68.00"), RELOAD, *see("48", "20"), delete("15"), *see("48", "Everything: $53.00"), *gone("15", "20")]],
    ),
    Change(
        "todo-priority", "several", "Give each task a priority", "The form asks for a priority too, in a field called Priority, with the choices High, Normal, and Low. Each task in the list shows its priority.",
        [("field", {"new": {"name": "Priority", "type": "choice", "choices": ["High", "Normal", "Low"]}})],
        [[plan("Milk", "2026-01-07", Priority="Low"), *see("Low"), *gone("High"), plan("Bread", "2026-01-05", Priority="High"), *see("High"), {"do": "order", "texts": ["Bread", "Milk"]}, tick("Milk"), RELOAD, *see("High", "Low"), delete("Bread"), *gone("High"), *see("Low", "Milk")]],
    ),
    Change(
        "todo-clear", "several", "Delete everything that is done", "A button called Clear done deletes every task that is done. All the others stay.",
        [("words", {"words": "Clear done", "when": "entries"})],
        [[*THREE, tick("Milk"), tick("Eggs"), {"do": "click", "on": "Clear done"}, *gone("Milk", "Eggs"), *see("Bread"), RELOAD, *gone("Milk", "Eggs"), *see("Bread"), {"do": "click", "on": "Clear done"}, *see("Bread"), *THREE[:1], *see("Milk")]],
    ),
    Change(
        "todo-crossed", "looks", "Cross out what is done", "The name of a task that is done is crossed out in the list. The others are not.",
        [],
        [[*THREE[:2], crossed("Milk", no=True), tick("Milk"), crossed("Milk"), crossed("Bread", no=True), RELOAD, crossed("Milk"), tick("Milk", "no"), crossed("Milk", no=True)]],
    ),
    Change(
        "tracker-budget", "older", "Warn about the budget", "The page shows the words Over budget while all expenses together are above 500.",
        [("words", {"words": "Over budget", "when": "total", "limit": "500"})],
        [[spend("300"), spend("200", "Rent"), *gone("Over budget"), spend("1"), *see("Over budget", "300", "200", "Everything: $501.00"), RELOAD, *see("Over budget", "300"), delete("300"), *gone("Over budget", "300"), *see("200", "Everything: $201.00")]],
    ),
]


def changes_id() -> str:
    """Changes whenever a page, a request, or a check does, so old results are never mixed in."""
    parts = [*STARTS.values(), *[(change.id, change.title, change.goal, change.checks, change.hidden) for change in CHANGES]]
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:10]


def judge(change: Change, files: dict[str, str]) -> str | None:
    """Use the finished page in ways that the agent was never told about. Returns the first problem."""
    if problem := page_problem(files):
        return problem
    for result in use_anywhere([{"page": one_file(files), "steps": steps} for steps in change.hidden]):
        if result["problem"] or result["errors"]:
            return "; ".join([*result["errors"], *filter(None, [result["problem"]])])
        if found := NOTHING_THERE.search(result["screen"]):
            return f'The page shows "{found[0]}".'
    return None


def try_change(change: Change, model: str, chat: Callable, number: int, drafts: int = 1, second: str | None = None) -> dict:
    """Let the app's agent make one change in a new project, and judge what the player would get."""
    def ask(name: str, messages: list[dict], seed: int = 0, **options):
        return chat(name, messages, seed=seed + number * 1000, **options)

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        engine = Engine(Path(folder), model, ask)
        engine.drafts, engine.second = drafts, second
        name = engine.start_project("Page")
        engine.update("projects", name, kind="page", approved=1, allowed=1)
        engine.start_page(name, *STARTS[change.page])
        step = engine.queue(name, "upgrader", change.title, change.goal, PAGE, change.make_checks())
        began = time.monotonic()
        task = engine.work(name)
        if task["report"]["asks"]:  # None of these changes is meant to change what the page did before.
            engine.again(step)
            task = engine.work(name)
        seconds, report, answers = time.monotonic() - began, task["report"], engine.answers(step)
        accepted = task["state"] == "needs you"
        problem = judge(change, change.start | (task["result"] or {})) if accepted else engine.briefly(report) if report["problems"] else "Something from before is different now."
    return {
        "change": change.id, "run": number, "model": model, "solved_by": task["model"], "accepted": accepted, "passed": accepted and problem is None, "detail": problem or "ok",
        "fixes": len(answers) - 1, "seconds": round(seconds, 1), "changed": [line for key in ("added", "changed", "removed", "other") for line in report["changes"][key]],
        "answers": [answer["text"] for answer in answers],
    }
