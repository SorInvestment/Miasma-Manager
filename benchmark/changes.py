"""Changes to small web pages. The app's own engine makes them, the same way it does for a player.

The agent sees the checks that the app would use. Whether a change is really right is decided by other ones, which it never sees.

The engine was improved by looking at what went wrong in the first set. The fresh one decided what stays in build 2, and its answers led to
the check for buttons. The third one was written before that check, and its wrong pages led to the sharper checks of build 3. So those
are scored on the fourth one, which was written before them. What passed there by mistake led to the checks for results, which are scored on
the fifth one. These five change two pages, ten times each.

"starts" is different: 15 typical requests for the bank file, the website, and the game, where the Manager makes the steps and picks the checks.
"""
import hashlib
import json
import os
import random
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path

from engine import starts
from engine.agent import keep_rest, read_reply
from engine.core import Engine
from engine.features import NOTHING_THERE, make_check, one_file, page_problem, read_form
from engine.kinds import PLAYERS
from engine.page import use_anywhere
from engine.pages import with_new
from engine.project import PAGE
from engine.review import describe

WEB = Path(__file__).parent / "web"
if os.name != "nt":  # Pages are judged as in New York. On a computer that runs on London time, one that shows the day before in America would count as right.
    os.environ["TZ"] = "America/New_York"
PLACES = {"bank": "Bank file", "website": "Website", "game": "Game", "one": "In one place", "several": "In several places", "looks": "How it looks", "older": "Without breaking an older feature"}
STARTS = starts.STARTS | {"todo": replace(
    starts.STARTS["tracker"], name="todo", folder=WEB, checks=[("order", {"field": "Due", "first": "low"}), ("delete", {}), ("refuse", {"field": "Task", "wrong": ""}), ("keep", {})],
)}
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


def ticked(*tasks: str, done: str = "yes") -> list[dict]:
    return [{"do": "value", "of": "Done", "near": task, "text": done} for task in tasks]


def crossed(text: str, no: bool = False) -> dict:
    return {"do": "look", "text": text, "style": "textDecorationLine", "has": "line-through", "no": no}


@dataclass(frozen=True)
class Change:
    id: str
    places: str
    title: str
    goal: str
    checks: list[tuple[str, dict]] | None  # The kinds the app has. It has none for how something looks. With None, the Manager picks them.
    hidden: list[list[dict]] = field(repr=False)
    replaces: bool = False  # Whether it is meant to change something that the page does already.

    @property
    def page(self) -> str:
        return self.id.partition("-")[0]

    @property
    def start(self) -> dict[str, str]:
        return STARTS[self.page].files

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


FRESH = [
    Change(
        "tracker-biggest", "one", "Show the biggest expense", "The page shows the amount of the biggest expense, such as Biggest: $300.00",
        [("words", {"words": "Biggest", "when": "entries"})],
        [[*gone("Infinity"), spend("40"), spend("300", "Rent"), spend("7.25"), *see("Biggest: $300.00", "40", "7.25"), RELOAD, *see("Biggest: $300.00"), delete("300"), *see("Biggest: $40.00"), *gone("300"), spend("100"), *see("Biggest: $100.00"), delete("100"), delete("40"), delete("7.25"), *gone("Infinity")]],
    ),
    Change(
        "tracker-share", "one", "Share the costs", "Two people share all expenses equally. The page shows what each of them pays, such as Each pays: $30.00",
        [("words", {"words": "Each pays", "when": "entries"})],
        [[spend("40"), spend("21", "Rent"), *see("Each pays: $30.50", "Everything: $61.00"), RELOAD, *see("Each pays: $30.50"), delete("21"), *see("Each pays: $20.00", "40"), spend("300"), *see("Each pays: $170.00")]],
    ),
    Change(
        "tracker-limit", "one", "Refuse very large amounts", "An amount above 1000 is not added. The page says why instead. Exactly 1000 is fine.",
        [("refuse", {"field": "Amount", "wrong": "1500"})],
        [[spend("40"), spend("12"), {"do": "refuse", "texts": ["40", "12"], "entry": spend("1000.50")["entry"], "exact": True}, *see("Everything: $52.00"), {"do": "refuse", "texts": ["40", "12"], "entry": spend("-5")["entry"], "exact": True}, spend("1000"), *see("Everything: $1052.00"), RELOAD, *see("Everything: $1052.00")]],
    ),
    Change(
        "todo-next", "one", "Show what comes next", "The page shows the task that is due first and not done yet, such as Next: Bread. When everything is done, it doesn't show Next.",
        [("words", {"words": "Next", "when": "entries"})],
        [[*THREE, *see("Next: Bread"), tick("Bread"), *see("Next: Milk"), *gone("Next: Bread"), RELOAD, *see("Next: Milk"), delete("Milk"), *see("Next: Eggs", "Bread"), tick("Eggs"), *gone("Next"), *see("Eggs")]],
    ),
    Change(
        "tracker-shop", "several", "Ask for the shop", "The form asks for the shop too, in a field called Shop. Without a shop, the expense is not added, and the page says why. Each expense in the list shows its shop.",
        [("field", {"new": {"name": "Shop", "type": "text"}}), ("refuse", {"field": "Shop", "wrong": ""})],
        [[spend("40", Shop="Corner"), spend("12", Shop="Market"), *see("Corner", "Market"), {"do": "refuse", "texts": ["40", "12"], "entry": spend("5", Shop="")["entry"], "exact": True}, *see("Everything: $52.00"), RELOAD, *see("Corner", "Market"), delete("40"), *gone("Corner"), *see("Market")]],
    ),
    Change(
        "tracker-reset", "several", "Start over", "A button called Start over deletes all expenses.",
        [("words", {"words": "Start over", "when": "entries"})],
        [[spend("40"), spend("12", "Rent"), {"do": "click", "on": "Start over"}, *gone("40", "12", "52"), *see("Everything: $0.00"), RELOAD, *gone("40", "12", "52"), spend("7.25"), *see("Everything: $7.25")]],
    ),
    Change(
        "todo-minutes", "several", "Plan the time", "The form asks how many minutes a task takes, in a field called Minutes. Each task in the list shows its minutes. The page also shows the minutes of all tasks together, such as Together: 75",
        [("field", {"new": {"name": "Minutes", "type": "number"}}), ("total", {"field": "Minutes"})],
        [[plan("Milk", "2026-01-07", Minutes="40"), plan("Bread", "2026-01-05", Minutes="35"), plan("Eggs", "2026-01-09", Minutes="100"), *see("40", "35", "100", "Together: 175"), RELOAD, *see("40", "Together: 175"), delete("Milk"), *see("Together: 135"), *gone("175")]],
    ),
    Change(
        "todo-hide", "several", "Hide what is done", "A button called Hide done hides all tasks that are done. Then the button is called Show done, and a click on it shows them again.",
        [("words", {"words": "Hide done", "when": "entries"})],
        [[*THREE, tick("Milk"), *see("Milk"), {"do": "click", "on": "Hide done"}, *gone("Milk"), *see("Bread", "Eggs"), {"do": "click", "on": "Show done"}, *see("Milk", "Bread", "Eggs", "Hide done"), delete("Milk"), *gone("Milk"), RELOAD, *gone("Milk"), *see("Bread", "Eggs")]],
    ),
    Change(
        "tracker-added", "older", "Say that it worked", "After an expense was added, the message under the form says Added. After a wrong one, it says what is wrong, as before.",
        [("words", {"words": "Added", "when": "entries"})],
        [[spend("40"), *see("Added", "40"), {"do": "refuse", "texts": ["40"], "entry": spend("-5")["entry"], "exact": True}, *gone("Added"), spend("12"), *see("Added", "Everything: $52.00"), *gone("above zero")]],
    ),
    Change(
        "todo-busy", "older", "Warn when there is a lot to do", "The page shows the word Busy while at least 3 tasks are not done yet.",
        [("words", {"words": "Busy", "when": "entries"})],
        [[*THREE[:2], *gone("Busy"), {"do": "refuse", "texts": ["Milk", "Bread"], "entry": plan("", "2026-01-05")["entry"], "exact": True}, THREE[2], *see("Busy"), tick("Milk"), *gone("Busy"), RELOAD, *gone("Busy"), tick("Milk", "no"), *see("Busy"), delete("Eggs"), *gone("Busy"), *see("Milk")]],
    ),
]

THIRD = [
    Change(
        "tracker-average", "one", "Show the average", "The page shows the average amount of all expenses, such as Average: $20.00",
        [("words", {"words": "Average", "when": "entries"})],
        [[*gone("Infinity"), spend("40"), spend("21", "Rent"), *see("Average: $30.50", "Everything: $61.00"), RELOAD, *see("Average: $30.50"), delete("21"), *see("Average: $40.00"), spend("5"), *see("Average: $22.50"), delete("40"), delete("5"), *gone("Infinity")]],
    ),
    Change(
        "todo-progress", "one", "Show the progress", "The page shows how many tasks are done, such as 0 of 3 done.",
        [("words", {"words": "0 of 3 done", "when": "entries"})],
        [[*THREE, *see("0 of 3 done"), tick("Milk"), *see("1 of 3 done", "Milk"), RELOAD, *see("1 of 3 done"), delete("Milk"), *see("0 of 2 done"), tick("Bread"), tick("Eggs"), *see("2 of 2 done")]],
    ),
    Change(
        "todo-late", "one", "Point out late tasks", "A task shows the word Late while its due date is before today and it is not done yet.",
        [("words", {"words": "Late", "when": "entries"})],
        [[plan("Milk", "2026-01-20"), plan("Eggs", "2026-01-15"), *gone("Late"), plan("Bread", "2026-01-10"), *see("Late"), tick("Bread"), *gone("Late"), RELOAD, *gone("Late"), *see("Bread"), tick("Bread", "no"), *see("Late"), delete("Bread"), *gone("Late"), *see("Milk", "Eggs")]],
    ),
    Change(
        "tracker-future", "one", "Refuse days in the future", "An expense with a date after today is not added. The page says why instead. Today is fine.",
        [("refuse", {"field": "Date", "wrong": "2030-01-01"})],
        [[spend("40"), {"do": "refuse", "texts": ["40"], "entry": spend("5", date="2026-01-16")["entry"], "exact": True}, spend("12", date="2026-01-15"), *see("Everything: $52.00"), {"do": "refuse", "texts": ["40", "12"], "entry": spend("-5")["entry"], "exact": True}, RELOAD, *see("Everything: $52.00")]],
    ),
    Change(
        "tracker-copy", "several", "Copy an expense", "Each expense has a button called Copy. It adds the same expense once more.",
        [("words", {"words": "Copy", "when": "entries"})],
        [[spend("40", "Rent"), spend("12"), {"do": "click", "on": "Copy", "near": "40"}, *see("Rent: $80.00", "Everything: $92.00"), RELOAD, *see("Rent: $80.00", "Everything: $92.00"), delete("40"), *see("Rent: $40.00", "Everything: $52.00", "12")]],
    ),
    Change(
        "tracker-undo", "several", "Bring back what was deleted", "The page has a button called Undo. It brings back the expense that was deleted last.",
        [("words", {"words": "Undo", "when": "entries"})],
        [[spend("40"), spend("12", "Rent"), delete("40"), *gone("40"), {"do": "click", "on": "Undo"}, *see("40", "Everything: $52.00"), delete("12"), *gone("12"), {"do": "click", "on": "Undo"}, *see("12", "Everything: $52.00"), RELOAD, *see("40", "12", "Everything: $52.00")]],
    ),
    Change(
        "todo-place", "several", "Say where it has to be done", "The form asks for a place too, in a field called Place. It can stay empty. Each task in the list shows its place.",
        [("field", {"new": {"name": "Place", "type": "text"}})],
        [[plan("Milk", "2026-01-07", Place="Market"), plan("Bread", "2026-01-05", Place=""), *see("Market", "Bread"), {"do": "order", "texts": ["Bread", "Milk"]}, RELOAD, *see("Market"), tick("Milk"), *see("Market"), delete("Milk"), *gone("Market"), *see("Bread")]],
    ),
    Change(
        "todo-later", "several", "Move a task to the next day", "Each task has a button called One day later. It moves the due date of that task by one day.",
        [("words", {"words": "One day later", "when": "entries"})],
        [[*THREE[:2], {"do": "click", "on": "One day later", "near": "Bread"}, *see("2026-01-06", "2026-01-07"), *gone("2026-01-05"), *[{"do": "click", "on": "One day later", "near": "Bread"}] * 2, *see("2026-01-08", "2026-01-07"), {"do": "order", "texts": ["Milk", "Bread"]}, RELOAD, *see("2026-01-08"), plan("Eggs", "2026-01-31"), {"do": "click", "on": "One day later", "near": "Eggs"}, *see("2026-02-01")]],
    ),
    Change(
        "todo-sort", "older", "Sort by name", "A button called Sort by name puts the tasks in order from A to Z. Until someone clicks on it, the task that is due first stays at the top.",
        [("words", {"words": "Sort by name", "when": "entries"})],
        [[*THREE, {"do": "order", "texts": ["Bread", "Milk", "Eggs"]}, {"do": "click", "on": "Sort by name"}, {"do": "order", "texts": ["Bread", "Eggs", "Milk"]}, delete("Eggs"), *gone("Eggs"), *see("Bread", "Milk")]],
    ),
    Change(
        "tracker-careful", "older", "Warn about one big expense", "The page shows the word Careful while at least one expense is above 200.",
        [("words", {"words": "Careful", "when": "entry", "limit": "200"})],
        [[spend("200"), spend("150", "Rent"), *gone("Careful"), spend("200.50", "Travel"), *see("Careful", "Everything: $550.50"), RELOAD, *see("Careful"), delete("200.50"), *gone("Careful"), *see("200", "150", "Everything: $350.00")]],
    ),
]
FOURTH = [
    Change(
        "tracker-month", "one", "Show this month", "The page shows how much was spent this month, such as This month: $40.00",
        [("words", {"words": "This month", "when": "entries"})],
        [[spend("40"), spend("21", "Rent", "2025-12-31"), *see("This month: $40.00", "Everything: $61.00"), spend("5", date="2026-01-31"), *see("This month: $45.00"), RELOAD, *see("This month: $45.00"), delete("40"), *see("This month: $5.00"), spend("9", date="2025-01-10"), *see("This month: $5.00")]],
    ),
    Change(
        "tracker-most", "one", "Show where most of the money goes", "The page shows the category with the highest total, such as Most: Rent. Without any expenses, it doesn't show Most.",
        [("words", {"words": "Most", "when": "entries"})],
        [[*gone("Most"), spend("40"), *see("Most: Food"), spend("50", "Rent"), *see("Most: Rent"), spend("20"), *see("Most: Food"), RELOAD, *see("Most: Food"), delete("40"), *see("Most: Rent"), delete("50"), *see("Most: Food"), delete("20"), *gone("Most")]],
    ),
    Change(
        "todo-today", "one", "Point out what is due today", "A task shows the word Today while it is due today and not done yet.",
        [("words", {"words": "Today", "when": "today"})],
        [[plan("Milk", "2026-01-14"), plan("Eggs", "2026-01-16"), *gone("Today"), plan("Bread", "2026-01-15"), *see("Today"), tick("Bread"), *gone("Today"), RELOAD, *gone("Today"), tick("Bread", "no"), *see("Today"), delete("Bread"), *gone("Today"), *see("Milk", "Eggs")]],
    ),
    Change(
        "todo-past", "one", "Refuse days that are over", "A task that is due before today is not added. The page says why instead. Today is fine.",
        [("refuse", {"field": "Due", "wrong": "2020-01-01"})],
        [[plan("Milk", "2026-01-20"), {"do": "refuse", "texts": ["Milk"], "entry": plan("Eggs", "2026-01-14")["entry"], "exact": True}, plan("Bread", "2026-01-15"), *see("Bread"), {"do": "refuse", "texts": ["Milk", "Bread"], "entry": plan("", "2026-01-20")["entry"], "exact": True}, RELOAD, *see("Milk", "Bread"), *gone("Eggs")]],
    ),
    Change(
        "tracker-only", "several", "Show only the food", "A button called Only Food hides all expenses that are not for Food. Then the button is called Show all, and a click on it shows them again. The totals stay the same.",
        [("button", {"button": "Only Food", "does": "only", "field": "Category", "choice": "Food"})],
        [[spend("40"), spend("50", "Rent"), spend("7.25"), {"do": "click", "on": "Only Food"}, {"do": "only", "texts": ["40", "7.25"], "gone": "2026-01-05 Rent"}, *see("Rent: $50.00", "Everything: $97.25"), {"do": "click", "on": "Show all"}, *see("2026-01-05 Rent", "Only Food"), {"do": "click", "on": "Only Food"}, spend("9"), *see("Food: $56.25"), *gone("2026-01-05 Rent"), delete("40"), *gone("40", "2026-01-05 Rent")]],
    ),
    Change(
        "tracker-oldest", "several", "Turn the order around", "A button called Oldest first puts the oldest expense at the top of the list. Until someone clicks on it, the newest one stays at the top.",
        [("button", {"button": "Oldest first", "does": "sort", "field": "Date", "first": "low"})],
        [[spend("40", date="2026-01-07"), spend("50", "Rent", "2026-01-05"), spend("7.25", date="2026-01-09"), {"do": "order", "texts": ["7.25", "40", "50"]}, {"do": "click", "on": "Oldest first"}, {"do": "order", "texts": ["50", "40", "7.25"]}, delete("40"), *gone("40"), *see("50", "7.25", "Everything: $57.25")]],
    ),
    Change(
        "todo-alldone", "several", "Finish everything at once", "A button called All done marks every task as done.",
        [("button", {"button": "All done", "does": "change"})],
        [[*THREE, tick("Milk"), {"do": "click", "on": "All done"}, *ticked("Milk", "Bread", "Eggs"), RELOAD, *ticked("Milk", "Bread", "Eggs"), plan("Salt", "2026-01-20"), *ticked("Salt", done="no"), {"do": "click", "on": "All done"}, *ticked("Salt", "Milk")]],
    ),
    Change(
        "todo-tomorrow", "several", "Put a task off until tomorrow", "Each task has a button called Tomorrow. It changes the due date of that task to tomorrow.",
        [("button", {"button": "Tomorrow", "does": "change"})],
        [[*THREE[:2], {"do": "click", "on": "Tomorrow", "near": "Bread"}, *see("2026-01-16", "2026-01-07", "Bread"), *gone("2026-01-05"), {"do": "order", "texts": ["Milk", "Bread"]}, RELOAD, *see("2026-01-16", "2026-01-07"), {"do": "click", "on": "Tomorrow", "near": "Bread"}, *see("2026-01-16"), *gone("2026-01-17"), delete("Milk"), *gone("2026-01-07")]],
    ),
    Change(
        "todo-cost", "several", "Add up what it costs", "The form asks what a task costs, in a field called Cost. Each task in the list shows its cost. The page also shows the cost of all tasks together, such as Altogether: 75",
        [("field", {"new": {"name": "Cost", "type": "number"}}), ("total", {"field": "Cost"})],
        [[plan("Milk", "2026-01-07", Cost="40"), plan("Bread", "2026-01-05", Cost="35"), *see("40", "35", "Altogether: 75"), tick("Milk"), *see("Altogether: 75"), RELOAD, *see("40", "Altogether: 75"), delete("Milk"), *see("Altogether: 35"), *gone("75", "40"), plan("Eggs", "2026-01-09", Cost="100"), *see("Altogether: 135")]],
    ),
    Change(
        "tracker-big", "older", "Point out big expenses", "An expense in the list shows the word Big while its amount is above 100.",
        [("words", {"words": "Big", "when": "entry", "limit": "100"})],
        [[spend("100"), spend("40", "Rent"), *gone("Big"), spend("100.50", "Travel"), *see("Big", "Everything: $240.50"), RELOAD, *see("Big"), delete("40"), *see("Big"), delete("100.50"), *gone("Big"), *see("Everything: $100.00")]],
    ),
]

FIFTH = [
    Change(
        "tracker-cheapest", "one", "Show the cheapest expense", "The page shows the amount of the cheapest expense, such as Cheapest: $7.25",
        [("result", {"label": "Cheapest", "works": "low", "field": "Amount", "counts": "all"})],
        [[*gone("Infinity"), spend("40"), *see("Cheapest: $40.00"), spend("7.25", "Rent"), spend("300"), *see("Cheapest: $7.25"), RELOAD, *see("Cheapest: $7.25"), delete("7.25"), *see("Cheapest: $40.00", "Everything: $340.00"), *gone("7.25"), delete("40"), *see("Cheapest: $300.00"), delete("300"), *gone("Infinity", "300")]],
    ),
    Change(
        "tracker-today", "one", "Show what was spent today", "The page shows how much was spent today, such as Spent today: $12.00",
        [("result", {"label": "Spent today", "works": "sum", "field": "Amount", "counts": "today"})],
        [[spend("40", date="2026-01-14"), *see("Spent today: $0.00"), spend("12", date="2026-01-15"), *see("Spent today: $12.00", "Everything: $52.00"), spend("5", "Rent", "2026-01-15"), *see("Spent today: $17.00"), RELOAD, *see("Spent today: $17.00"), delete("12"), *see("Spent today: $5.00"), delete("40"), *see("Spent today: $5.00", "Everything: $5.00")]],
    ),
    Change(
        "tracker-part", "one", "Show how much of it is rent", "The page shows what part of all the money went to Rent, as a whole percentage, such as Rent is 40% of everything.",
        [("words", {"words": "of everything", "when": "entries"})],
        [[*gone("NaN"), spend("60"), spend("40", "Rent"), *see("Rent is 40% of everything", "Everything: $100.00"), RELOAD, *see("Rent is 40% of everything"), spend("20", "Rent"), *see("Rent is 50% of everything"), delete("60"), *see("Rent is 100% of everything"), delete("40"), delete("20"), *gone("NaN", "100%")]],
    ),
    Change(
        "todo-overdue", "one", "Count what is late", "The page shows how many tasks are not done yet and were due before today, such as Late: 2",
        [("words", {"words": "Late: 1", "when": "before"})],
        [[plan("Milk", "2026-01-20"), plan("Eggs", "2026-01-15"), *see("Late: 0"), plan("Bread", "2026-01-10"), plan("Salt", "2026-01-14"), *see("Late: 2"), tick("Bread"), *see("Late: 1"), RELOAD, *see("Late: 1"), tick("Bread", "no"), *see("Late: 2"), delete("Salt"), *see("Late: 1", "Milk", "Eggs", "Bread")]],
    ),
    Change(
        "todo-last", "one", "Show what comes last", "The page shows the task with the latest due date, such as Last: Eggs. Without any tasks, it doesn't show Last.",
        [("result", {"label": "Last", "works": "late", "counts": "all"})],
        [[*gone("Last"), plan("Milk", "2026-01-07"), *see("Last: Milk"), plan("Eggs", "2026-01-09"), plan("Bread", "2026-01-05"), *see("Last: Eggs"), RELOAD, *see("Last: Eggs"), delete("Eggs"), *see("Last: Milk"), *gone("Eggs"), delete("Milk"), *see("Last: Bread"), delete("Bread"), *gone("Last")]],
    ),
    Change(
        "todo-again", "several", "Start the list again", "A button called Start again marks every task as not done.",
        [("button", {"button": "Start again", "does": "change"})],
        [[*THREE, tick("Milk"), tick("Eggs"), {"do": "click", "on": "Start again"}, *ticked("Milk", "Bread", "Eggs", done="no"), *see("Milk", "Bread", "Eggs"), RELOAD, *ticked("Milk", "Bread", "Eggs", done="no"), tick("Bread"), *ticked("Bread"), {"do": "click", "on": "Start again"}, *ticked("Bread", done="no")]],
    ),
    Change(
        "tracker-who", "several", "Say who paid", "The form asks who paid, in a field called Paid by, with the choices Me and You. Each expense in the list shows it. The totals also show how much Me paid, and how much You paid.",
        [("field", {"new": {"name": "Paid by", "type": "choice", "choices": ["Me", "You"]}}), ("total", {"field": "Amount", "each": "Paid by"})],
        [[spend("40", Paid_by="Me"), spend("15", Paid_by="You"), spend("8", "Rent", Paid_by="Me"), *see("48", "15", "Food: $55.00", "Everything: $63.00"), spend("6", "Travel", Paid_by="You"), *see("48", "21"), RELOAD, *see("48", "21"), delete("40"), *see("21", "Everything: $29.00"), *gone("48")]],
    ),
    Change(
        "tracker-double", "several", "Change an expense", "Each expense has a button called Double. It makes the amount of that expense twice as high.",
        [("button", {"button": "Double", "does": "change"})],
        [[spend("40", "Rent"), spend("12"), {"do": "click", "on": "Double", "near": "40"}, *see("Rent: $80.00", "Food: $12.00", "Everything: $92.00"), RELOAD, *see("Rent: $80.00", "Everything: $92.00"), {"do": "click", "on": "Double", "near": "12"}, *see("Food: $24.00", "Everything: $104.00"), delete("24"), *see("Everything: $80.00")]],
    ),
    Change(
        "tracker-weekday", "older", "Show the day of the week", "Each expense in the list also shows the day of the week of its date, such as Monday.",
        [("words", {"words": "day", "when": "entries"})],
        [[spend("40"), *see("Monday", "2026-01-05", "40"), spend("12", date="2026-01-06"), *see("Tuesday"), spend("7.25", date="2026-01-11"), *see("Sunday"), {"do": "order", "texts": ["7.25", "12", "40"]}, RELOAD, *see("Monday", "Tuesday", "Sunday"), delete("40"), *gone("Monday"), *see("Everything: $19.25")]],
    ),
    Change(
        "todo-once", "older", "Refuse the same task twice", "A task with the same name as one in the list is not added again. The page says why instead.",
        [("refuse", {"field": "Task", "wrong": "the same again"})],
        [[*THREE[:2], {"do": "refuse", "texts": ["Milk", "Bread"], "entry": plan("Milk", "2026-01-20")["entry"], "exact": True}, *gone("2026-01-20"), {"do": "refuse", "texts": ["Milk", "Bread"], "entry": plan("", "2026-01-20")["entry"], "exact": True}, THREE[2], RELOAD, *see("Milk", "Bread", "Eggs"), delete("Milk"), plan("Milk", "2026-01-20"), *see("2026-01-20")]],
    ),
]


# ---------- five typical requests for each of the other starting points ----------

def load(*rows: str, top: str = "Date,Description,Amount") -> dict:
    return {"do": "load", "text": "\n".join([top, *rows]) + "\n"}


NOVEMBER, DECEMBER = ("11/03/2025,Salary,2100.00", "11/05/2025,Rent for November,-400.10", "11/20/2025,Green Market,-35.20"), ("12/03/2025,Salary,2100.00", "12/05/2025,Rent for December,-400.10", "12/12/2025,Night Market,-150.30")
BEGIN, TABLE = {"do": "begin"}, [["Haircut", "$30"], ["Beard", "$15"], ["Coloring", "$80"]]
SITE_STAYS = [{"do": "menu"}, {"do": "fits"}, {"do": "described"}, *see("555-0100")]


def moved(part: str, way: str, why: str) -> dict:
    return {"do": "moved", "part": part, "way": way, "why": why}


def press(name: str) -> dict:
    return {"do": "press", "on": name}


REQUESTS = [
    Change(
        "bank-group", "bank", "Add up the food", "Payments with the word Market in them belong to Food. The page shows the word Food and how much went out for all of them together.", None,
        [[load(*NOVEMBER, *DECEMBER), *see("Food"), {"do": "see", "text": "$185.50", "other": "-$185.50", "what": "what went out for Food"}, RELOAD, {"do": "see", "text": "$185.50", "other": "-$185.50", "what": "what went out for Food"}, load(*NOVEMBER), *gone("185.50"), *see("$1,664.70", "$435.30")]],
    ),
    Change(
        "bank-over", "bank", "Warn about expensive months", "When more than $500 went out in a month, the page shows the words Too much next to that month.", None,
        [[load(*NOVEMBER), *gone("Too much"), load(*NOVEMBER, *DECEMBER), *see("Too much"), RELOAD, *see("Too much", "$1,549.60"), load("12/05/2025,Rent,-500.00"), *gone("Too much"), load("12/05/2025,Rent,-500.01"), *see("Too much")]],
    ),
    Change(
        "bank-chart", "bank", "Show a bar for each month", "The page shows one bar for each month. The more money went out in a month, the longer its bar is.", None,
        [[load("11/05/2025,Rent,-400.00", "12/05/2025,Rent,-200.00", "01/05/2026,Rent,-300.00", "01/06/2026,Salary,900.00"), {"do": "bars", "values": [400, 200, 300]}, RELOAD, {"do": "bars", "values": [400, 200, 300]}, *see("$600.00")]],
    ),
    Change(
        "bank-loan", "bank", "Work out a loan", "The page has a part for a loan, with the fields Loan, Yearly rate in percent, and Months, and a button that says Work it out. After a click on it, the page shows what the loan costs each month.", None,
        [[*({"do": "enter", "into": into, "text": text} for into, text in (("Loan", "10000"), ("Yearly rate", "6"), ("Months", "24"))), press("Work it out"), *see("$443.21"), {"do": "enter", "into": "Yearly rate", "text": "0"}, press("Work it out"), *see("$416.67"), load(*NOVEMBER), *see("$1,664.70")]],
    ),
    Change(
        "bank-find", "bank", "Find a payment", "There is a field called Search above the payments. While someone types there, the list shows only the payments with these letters in them, and big and small letters are the same.", None,
        [[load(*NOVEMBER, *DECEMBER), {"do": "enter", "into": "Search", "text": "market"}, *see("Green Market", "Night Market"), *gone("Salary", "Rent for November"), {"do": "enter", "into": "Search", "text": "NIGHT"}, *see("Night Market", "$1,549.60"), *gone("Green Market"), {"do": "enter", "into": "Search", "text": ""}, *see("Salary", "Green Market")]],
    ),
    Change(
        "website-prices", "website", "Add a price list", "There is a new part with the title Prices, and the menu leads to it. It shows these prices: Haircut $30, Beard $15, and Coloring $80.", None,
        [[*see("Haircut", "Beard", "Coloring"), {"do": "pairs", "pairs": TABLE}, {"do": "part", "name": "Prices", "texts": ["Haircut", "$80"]}, *SITE_STAYS]],
    ),
    Change(
        "website-hours", "website", "Add opening hours", "The Contact part also shows when I am open: Monday 9 to 5, Friday 9 to 8, and Sunday closed.", None,
        [[{"do": "part", "name": "Contact", "texts": ["Monday", "9 to 8", "Sunday", "555-0100"]}, {"do": "pairs", "pairs": [["Monday", "9 to 5"], ["Friday", "9 to 8"], ["Sunday", "closed"]]}, *SITE_STAYS]],
    ),
    Change(
        "website-gallery", "website", "Add a gallery", "There is a new part with the title Gallery, and the menu leads to it. It shows three pictures: The front door, The garden, and The workshop.", None,
        [[{"do": "pictures", "names": ["The front door", "The garden", "The workshop"]}, {"do": "part", "name": "Gallery", "texts": []}, *SITE_STAYS]],
    ),
    Change(
        "website-question", "website", "Answer a question", "Below the contact details, there is a button that says Do you take cards? After a click on it, the page shows the answer: Yes, all of them.", None,
        [[*gone("Yes, all of them"), press("Do you take cards?"), *see("Yes, all of them"), *SITE_STAYS]],
    ),
    Change(
        "website-slogan", "website", "Name the shop", "The title at the top is Nora's Flowers instead of My website. Right below it, the page says: Fresh flowers every day", None,
        [[*see("Nora's Flowers", "Fresh flowers every day"), *gone("My website"), *SITE_STAYS]],
    ),
    Change(
        "game-computer", "game", "Play against the computer", "The computer plays the right paddle, so that I can play alone. The paddle follows the ball, and the arrow keys do nothing anymore.", None,
        [
            [BEGIN, {"do": "mark"}, {"do": "wait", "seconds": 0.9}, moved("right paddle", "any", "Without any key"), {"do": "turned", "part": "ball", "at": "right paddle", "seconds": 20}],
            [BEGIN, {"do": "mark"}, {"do": "hold", "key": "w", "seconds": 0.3}, moved("left paddle", "up", "With w held down"), press("Stop"), {"do": "mark"}, {"do": "wait", "seconds": 0.5}, moved("right paddle", "still", "After Stop"), press("Restart"), *see("0 : 0")],
        ], replaces=True,
    ),
    Change(
        "game-winner", "game", "Say who won", "The first player with 3 points wins. Then the game stops, and the page shows who won: 'Left wins' or 'Right wins'.", None,
        [[BEGIN, *gone("Left wins", "Right wins"), {"do": "until", "text": "Left wins", "seconds": 60}, *see("3 : 2"), *gone("Right wins"), {"do": "mark"}, {"do": "wait", "seconds": 0.5}, moved("ball", "still", "After someone won"), press("Restart"), *see("0 : 0"), *gone("Left wins"), BEGIN, {"do": "until", "text": "1 : 0", "seconds": 20}]],
    ),
    Change(
        "game-faster", "game", "Make the ball faster", "The ball gets a little faster every time it hits a paddle. After a point, it is as slow as at the start again.", None,
        [
            [BEGIN, {"do": "pace", "part": "ball"}, {"do": "play", "seconds": 15, "sides": PLAYERS}, {"do": "faster", "part": "ball"}],
            [BEGIN, {"do": "play", "seconds": 8, "sides": PLAYERS}, {"do": "until", "text": "1 :", "seconds": 30}, {"do": "pace", "part": "ball"}, {"do": "play", "seconds": 12, "sides": PLAYERS}, {"do": "faster", "part": "ball"}],
        ],
    ),
    Change(
        "game-sound", "game", "Make a sound", "There is a short beep every time the ball hits a paddle.", None,
        [[BEGIN, {"do": "play", "seconds": 5, "sides": PLAYERS}, {"do": "heard", "why": "When the ball hits a paddle"}, *see("0 : 0")]],
    ),
    Change(
        "game-wall", "game", "Add a wall", "The game draws a new part called wall in the left half of the field, 10 wide and 200 high. The ball bounces off it.", None,
        [[BEGIN, {"do": "wait", "seconds": 0.5}, {"do": "drawn", "part": "wall"}, {"do": "turned", "part": "ball", "at": "wall", "seconds": 60}, press("Restart"), *see("0 : 0")]],
    ),
]

# ---------- five more for each, written before the engine was changed because of the first ones ----------

MORE_REQUESTS = [
    Change(
        "bank-coffee", "bank", "Add up the treats", "Payments with the word Coffee in them belong to Treats. The page shows the word Treats and how much went out for all of them together.", None,
        [[load(*NOVEMBER, "11/21/2025,Corner Coffee,-4.50", "12/02/2025,COFFEE TO GO,-3.25"), *see("Treats"), {"do": "see", "text": "$7.75", "other": "-$7.75", "what": "what went out for Treats"}, RELOAD, {"do": "see", "text": "$7.75", "other": "-$7.75", "what": "what went out for Treats"}, load(*NOVEMBER), *gone("7.75"), *see("$1,664.70", "$435.30")]],
    ),
    Change(
        "bank-sort", "bank", "Sort by what it cost", "A button called Biggest first puts the payments in order, so that the one that cost the most stands at the top. Until someone clicks on it, the newest one stays at the top.", None,
        [[load("11/03/2025,Salary,2100.00", "11/05/2025,House,-400.10", "11/20/2025,Green Market,-35.20", "12/12/2025,Night Market,-150.30"), {"do": "order", "texts": ["Night Market", "Green Market", "House"]}, press("Biggest first"), {"do": "order", "texts": ["House", "Night Market", "Green Market"]}, *see("Salary", "$435.30", "$1,664.70")]],
    ),
    Change(
        "bank-average", "bank", "Show an average month", "The page shows how much goes out in an average month, such as Average month: $460.00", None,
        [[*gone("NaN"), load(*NOVEMBER, *DECEMBER), *see("Average month: $492.85"), RELOAD, *see("Average month: $492.85", "$1,664.70"), load(*NOVEMBER), *see("Average month: $435.30")]],
    ),
    Change(
        "bank-expensive", "bank", "Mark expensive months", "A month says Expensive if over $1,000 went out in it.", None,
        [[load(*NOVEMBER, *DECEMBER), *gone("Expensive"), load(*NOVEMBER, "12/05/2025,House,-1000.00"), *gone("Expensive"), load(*NOVEMBER, "12/05/2025,House,-1000.01"), *see("Expensive"), RELOAD, *see("Expensive", "$1,664.70")]],
    ),
    Change(
        "bank-forget", "bank", "Remove all payments", "A button called Forget everything removes all payments. They are also gone when the page is opened again.", None,
        [[load(*NOVEMBER, *DECEMBER), press("Forget everything"), *gone("Salary", "Green Market", "$1,664.70"), RELOAD, *gone("Salary", "Green Market", "$1,664.70"), load(*NOVEMBER), *see("Salary", "$1,664.70"), RELOAD, *see("Salary")]],
    ),
    Change(
        "website-way", "website", "Say how to find me", "There is a new part with the title How to find me, and the menu leads to it. It says: Take bus 12 to Mill Street.", None,
        [[{"do": "part", "name": "How to find me", "texts": ["Take bus 12 to Mill Street"]}, {"do": "part", "name": "Contact", "texts": ["555-0100"]}, *SITE_STAYS]],
    ),
    Change(
        "website-costs", "website", "Say what it costs", "The part What I offer shows what each thing costs: Bread $4, Cake $25, and Cookies $9. They replace the first thing and the second thing.", None,
        [[{"do": "pairs", "pairs": [["Bread", "$4"], ["Cake", "$25"], ["Cookies", "$9"]]}, {"do": "part", "name": "What I offer", "texts": ["Bread", "$25", "Cookies"]}, *gone("The first thing", "The second thing"), *SITE_STAYS]],
    ),
    Change(
        "website-photos", "website", "Add two pictures", "The About part shows two more pictures: Me at work, and My dog.", None,
        [[{"do": "pictures", "names": ["A picture of my place", "Me at work", "My dog"]}, {"do": "part", "name": "About", "texts": ["Welcome!"]}, *SITE_STAYS]],
    ),
    Change(
        "website-more", "website", "Tell more after a click", "In the About part, there is a button that says Read more. After a click on it, the page also shows: I started in 2009.", None,
        [[*gone("I started in 2009"), press("Read more"), *see("I started in 2009", "Welcome!"), *SITE_STAYS]],
    ),
    Change(
        "website-closed", "website", "Say that I am away", "Right below the title at the top, the page says: Closed until January 12.", None,
        [[*see("My website", "Closed until January 12", "Welcome!"), *SITE_STAYS]],
    ),
    Change(
        "game-space", "game", "Pause with the space bar", "The space bar stops the game. Pressed once more, the game goes on from there.", None,
        [[BEGIN, {"do": "wait", "seconds": 0.3}, {"do": "hold", "key": " ", "seconds": 0.05}, {"do": "mark"}, {"do": "wait", "seconds": 0.5}, moved("ball", "still", "After the space bar"), {"do": "hold", "key": " ", "seconds": 0.05}, {"do": "mark"}, {"do": "wait", "seconds": 0.3}, moved("ball", "any", "After the space bar was pressed once more"), press("Stop"), {"do": "mark"}, {"do": "wait", "seconds": 0.5}, moved("ball", "still", "After Stop")]],
    ),
    Change(
        "game-time", "game", "Play for 30 seconds", "After 30 seconds, the game stops, and the page shows: Time is up", None,
        [[*gone("Time is up"), BEGIN, {"do": "wait", "seconds": 24}, *gone("Time is up"), {"do": "until", "text": "Time is up", "seconds": 12}, {"do": "mark"}, {"do": "wait", "seconds": 0.5}, moved("ball", "still", "After the time is up"), press("Restart"), *see("0 : 0"), *gone("Time is up"), BEGIN, {"do": "wait", "seconds": 20}, *gone("Time is up")]],
    ),
    Change(
        "game-point", "game", "Make a sound for a point", "There is a short beep when a player gets a point.", None,
        [[BEGIN, {"do": "until", "text": "1 : 0", "seconds": 20}, {"do": "heard", "why": "When a player gets a point"}, press("Restart"), *see("0 : 0")]],
    ),
    Change(
        "game-second", "game", "Add a second ball", "There is a second ball, called ball 2. It moves and bounces like the first one.", None,
        [[BEGIN, {"do": "wait", "seconds": 0.2}, {"do": "drawn", "part": "ball 2"}, {"do": "mark"}, {"do": "wait", "seconds": 0.3}, moved("ball 2", "any", "After Start"), moved("ball", "any", "After Start"), press("Stop"), {"do": "mark"}, {"do": "wait", "seconds": 0.5}, moved("ball 2", "still", "After Stop"), press("Restart"), *see("0 : 0")]],
    ),
    Change(
        "game-names", "game", "Show the names of the players", "The names stand next to the score, such as Ana 0 : 0 Ben", None,
        [[*see("Ana", "Ben", "0 : 0"), BEGIN, {"do": "until", "text": "1 : 0", "seconds": 20}, *see("Ana", "Ben"), press("Restart"), *see("Ana", "Ben", "0 : 0")]],
    ),
]

SETS = {"first": CHANGES, "fresh": FRESH, "third": THIRD, "fourth": FOURTH, "fifth": FIFTH, "starts": REQUESTS, "starts2": MORE_REQUESTS}
NEWEST = "fifth"  # An engine that is tuned to the answers of a set gets scores there that are too good.


def changes_id(changes: list[Change] = CHANGES) -> str:
    """Changes whenever a page, a request, or a check does, so old results are never mixed in."""
    pages = dict.fromkeys(["tracker", "todo", *(change.page for change in changes)])
    parts = [*[(STARTS[page].files, STARTS[page].checks) for page in pages], *[(change.id, change.title, change.goal, change.checks, change.hidden) for change in changes]]
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:10]


def judge(change: Change, files: dict[str, str]) -> str | None:
    """Use the finished page in ways that the agent was never told about. Returns the first problem."""
    if problem := page_problem(files):
        return problem
    return next(filter(None, map(problem_in, use_anywhere([{"page": one_file(files), "steps": steps} for steps in change.hidden]))), None)


def problem_in(result: dict) -> str | None:
    if result["problem"] or result["errors"]:
        return "; ".join([*result["errors"], *filter(None, [result["problem"]])])
    found = NOTHING_THERE.search(result["screen"])
    return f'The page shows "{found[0]}".' if found else None


def try_request(engine: Engine, name: str, change: Change) -> tuple[bool, str, list[dict]]:
    """Ask for a change the way a player does. The Manager makes the steps and picks the checks, and a step that gets stuck is left out."""
    engine.update("projects", name, plan=f"## Goal\nThe page as it is, with one change.\n\n## Features\n- {change.goal}\n\n## Done when\n- {change.goal}")
    steps, problems = engine.draft(name)
    if problems:
        return False, f"The Manager found no check: {problems[0]}", []
    accepted, trouble, tasks = True, "", []
    engine.approve_steps(name, steps)
    while engine.next_step(name):
        task = engine.work(name)
        number = task["id"]
        if task["report"]["asks"]:  # Answer the way the person who asked for this would.
            (engine.replace if change.replaces else engine.again)(number)
            task = engine.task(number) if change.replaces else engine.work(name)
        tasks.append(task)
        if task["state"] == "needs you":
            engine.accept(number)
        else:
            accepted, trouble = False, engine.briefly(task["report"]) if task["report"]["problems"] else "Something from before is different now."
            engine.skip(number)
    return accepted, trouble, tasks


def try_change(change: Change, model: str, chat: Callable, number: int, drafts: int = 3, second: str | None = None) -> dict:
    """Let the app's agent make one change in a new project, and judge what the player would get."""
    def ask(name: str, messages: list[dict], seed: int = 0, **options):
        return chat(name, messages, seed=seed + number * 1000, **options)

    random.seed(f"{change.id} {number}")  # The checks' entries are random. With the same ones, two ways of working get the same question.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        engine = Engine(Path(folder), model, ask)
        engine.drafts, engine.second = drafts, second
        name = engine.start_project("Page")
        engine.update("projects", name, kind="page", approved=1, allowed=1)
        engine.start_page(name, getattr(change, "begin", None) or STARTS[change.page])
        engine.update("projects", name, start=change.page if change.page in starts.STARTS else "tracker")
        began = time.monotonic()
        if change.checks is not None:
            step = engine.queue(name, "upgrader", change.title, change.goal, PAGE, change.make_checks())
            task = engine.work(name)
            if task["report"]["asks"]:  # None of the changes with a check is meant to change what the page did before.
                engine.again(step)
                task = engine.work(name)
            tasks, accepted, files = [task], task["state"] == "needs you", change.start | (task["result"] or {})
            trouble = engine.briefly(task["report"]) if task["report"]["problems"] else "Something from before is different now."
        else:
            accepted, trouble, tasks = try_request(engine, name, change)
            files = engine.code(name).files()
        seconds, answers = time.monotonic() - began, [answer for task in tasks for answer in engine.answers(task["id"])]
        problem = judge(change, files) if accepted else trouble
    return {
        "change": change.id, "run": number, "model": model, "solved_by": tasks[-1]["model"] if tasks else model, "accepted": accepted, "passed": accepted and problem is None, "detail": problem or "ok",
        "fixes": len(answers) - len(tasks), "seconds": round(seconds, 1), "changed": [line for task in tasks for key in ("added", "changed", "removed", "other") for line in task["report"]["changes"][key]],
        "answers": [answer["text"] for answer in answers], "result": {file: code for file, code in files.items() if code != change.start[file]},
        "checks": [describe(check) for task in tasks for check in task["checks"]],
    }
