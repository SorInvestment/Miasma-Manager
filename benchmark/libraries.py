"""Whether the AI can use the libraries at all. Five typical requests for each of the four, with the library and without it.

Both ways start from a page that looks and works the same, and get the same request, the same checks, and the same number of tries. Only one of them
has the library, and the short page that says how to use it. So the difference is what the library is worth.

As in changes.py, an agent sees one check, and whether the page is really right is decided by other ones that it never sees.
"""
import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from statistics import median

from engine import kinds, starts
from engine.agent import keep_rest, read_reply
from engine.features import one_file
from engine.libraries import LIBRARIES
from engine.ollama import ModelError
from engine.page import use_anywhere
from engine.project import PAGE

from . import changes
from .changes import RELOAD, WEB, delete, gone, moved, press, see, spend

FOLDER = WEB / "libraries"
WAYS = ("with", "without")
RUNS = 3
# Written down before the first answer. With 15 tries for each way, two or three more or less can be luck.
MORE_RIGHT, LEAST_RIGHT = 4, 9
RULE = f"A library stays if it gets at least {MORE_RIGHT} more of its 15 tries right than the same requests without it, at least {LEAST_RIGHT} of 15 in total, and no more that are wrong but passed."

# A check for one request, which only says which steps to take. In the app, a real kind of check would take its place.
kinds.MORE["try"] = kinds.Kind("It does what was asked for", "", lambda check, luck: check["steps"], lambda check: check["says"])


@dataclass(frozen=True)
class WithLibrary(starts.Start):
    library: str = ""

    @property
    def files(self) -> dict[str, str]:
        files = super().files
        script = '<script src="script.js">'
        return files | {"index.html": files["index.html"].replace(script, f"{LIBRARIES[self.library].tag}\n  {script}")}


@dataclass(frozen=True)
class Request:
    id: str
    title: str
    goal: str
    says: str  # The check that the agent sees, in words.
    shown: list[dict] = field(repr=False)
    hidden: list[list[dict]] = field(repr=False)
    mistake: tuple[str, str]  # What to change in the right answer with the library, so that it is wrong.
    page: str = "tracker"

    @property
    def library(self) -> str:
        return {"table": "tabulator", "field": "kontra"}.get(kind := self.id.partition("-")[0], kind)

    def start(self, way: str) -> starts.Start:
        if self.page == "field":
            return replace(starts.STARTS["game"], name="field-kontra" if way == "with" else "field", folder=WEB, already=["The player moves with the arrow keys."], checks=[])
        tracker = starts.STARTS["tracker"]
        return WithLibrary(**{name: getattr(tracker, name) for name in starts.Start.__dataclass_fields__}, library=self.library) if way == "with" else tracker

    def checks(self) -> list[dict]:
        return [{"kind": "try", "says": self.says, "steps": self.shown, "luck": 0, "files": PAGE}]

    def reply(self, way: str) -> str:
        """The right answer, written the way an agent replies: only what changes."""
        return (FOLDER / f"{self.id}.{way}.md").read_text(encoding="utf-8")

    def solution(self, way: str, reply: str | None = None) -> dict[str, str]:
        files, _ = read_reply(reply or self.reply(way), PAGE)
        start = self.start(way).files
        return start | {name: keep_rest(start[name], code, name)[0] for name, code in files.items()}


def bars(*values: float, ordered: bool = False) -> list[dict]:
    """A chart may take a moment until it stands still."""
    return [{"do": "wait", "seconds": 2}, {"do": "bars", "values": list(values), "ordered": ordered}]


def line(*values: float) -> list[dict]:
    return [{"do": "wait", "seconds": 2}, {"do": "line", "values": list(values)}]


def pie(**parts: float) -> list[dict]:
    """The slices, and the percentage next to each name."""
    names = ({"do": "beside", "label": name, "texts": [f"{part * 100:g}%"]} for name, part in parts.items())
    return [{"do": "wait", "seconds": 2}, {"do": "pie", "parts": list(parts.values())}, *names]


def table(**what: object) -> dict:
    return {"do": "table", **what}


def type_in(name: str, text: str) -> dict:
    return {"do": "enter", "into": name, "text": text}


def ask(question: str) -> list[dict]:
    return [type_in("Question", question), press("Ask")]


def run(command: str) -> list[dict]:
    return [type_in("Command", command), press("Run")]


def wait(seconds: float) -> dict:
    return {"do": "wait", "seconds": seconds}


def drawn(name: str) -> dict:
    return {"do": "drawn", "part": name}


def chase(name: str, text: str = "", flat: bool = True, seconds: float = 30) -> dict:
    return {"do": "chase", "part": name, "text": text, "flat": flat, "seconds": seconds}


def hold(key: str, seconds: float = 0.05) -> dict:
    return {"do": "hold", "key": key, "seconds": seconds}


MARK = {"do": "mark"}
SEVEN = [spend(f"{11 + number}", date=f"2026-01-{number:02}") for number in (4, 7, 2, 6, 1, 3, 5)]  # The newest one costs 18, and the oldest one 12.
COINS = [f"coin {number}" for number in range(1, 6)]

REQUESTS = [
    Request(
        "chart-bars", "Show a bar chart", "Below the totals, a bar chart shows how much was spent in each category. Each bar has the name of its category.",
        "Add expenses of 40 for Food, 100 for Rent, and 60 for Travel. The page must show a bar for each of them, as long as these numbers say.",
        [spend("40"), spend("100", "Rent"), spend("60", "Travel"), *bars(40, 100, 60)],
        [[spend("40"), spend("12.5"), spend("150", "Rent"), spend("75", "Travel"), *bars(52.5, 150, 75), RELOAD, *bars(52.5, 150, 75), spend("300", "Other"), *bars(52.5, 150, 75, 300), delete("300"), *bars(52.5, 150, 75), *see("Everything: $277.50")]],
        ("  showChart();\n", "  if (!chart) showChart();\n"),
    ),
    Request(
        "chart-months", "Show a bar for each month", "Below the totals, a bar chart shows how much was spent in each month, the oldest month first. Each bar has its month, such as 2026-01.",
        "Add 100 in November 2025, 40 in December, and 70 in January. The page must show a bar for each month, in this order.",
        [spend("70"), spend("100", date="2025-11-03"), spend("40", "Rent", "2025-12-20"), *bars(100, 40, 70, ordered=True)],
        [[spend("20", date="2026-01-02"), spend("90", "Rent", "2025-12-31"), spend("60", date="2025-10-15"), spend("30", date="2026-01-31"), *bars(60, 90, 50, ordered=True), RELOAD, *bars(60, 90, 50, ordered=True), spend("75", date="2025-08-01"), *bars(75, 60, 90, 50, ordered=True), delete("90"), *bars(75, 60, 50, ordered=True)]],
        (".sort()", ""),
    ),
    Request(
        "chart-line", "Show how it grows", "Below the totals, a line chart shows how the expenses grew. It has one point for each day with expenses, in the order of the dates, and each point is as high as everything that was spent up to that day.",
        "Add 20 on January 3, 50 on January 9, 30 on January 5, and 100 on January 12. The line must go through 20, 50, 100, and 200.",
        [spend("20", date="2026-01-03"), spend("50", "Rent", "2026-01-09"), spend("30", date="2026-01-05"), spend("100", date="2026-01-12"), *line(20, 50, 100, 200)],
        [[spend("80", date="2026-01-08"), spend("10", "Rent", "2026-01-02"), spend("15", date="2026-01-08"), spend("45", date="2025-12-28"), spend("150", date="2026-01-11"), *line(45, 55, 150, 300), RELOAD, *line(45, 55, 150, 300), delete("150"), spend("5", date="2026-01-20"), spend("100", date="2026-01-14"), *line(45, 55, 150, 250, 255)]],
        ("sum += ", "sum = "),
    ),
    Request(
        "chart-pie", "Show the parts of the whole", "Below the totals, a pie chart shows which part of the money went to each category. Next to the name of each category stands its percentage, such as Food 40%.",
        "Add 40 for Food, 100 for Rent, and 60 for Travel. The page must show a round chart with 20%, 50%, and 30%, each next to its name.",
        [spend("40"), spend("100", "Rent"), spend("60", "Travel"), *pie(Food=0.2, Rent=0.5, Travel=0.3)],
        [[spend("30"), spend("15"), spend("45", "Other"), spend("10", "Rent"), *pie(Food=0.45, Other=0.45, Rent=0.1), RELOAD, *pie(Food=0.45, Other=0.45, Rent=0.1), spend("100", "Travel"), *pie(Travel=0.5, Rent=0.05, Food=0.225)[:2], delete("100"), delete("45"), spend("45", "Rent"), *pie(Food=0.45, Rent=0.55)]],
        ("total(entries) * 100", "300 * 100"),
    ),
    Request(
        "chart-pick", "Choose the month of the chart", "Below the totals, there is a bar chart that shows how much was spent in each category in one month. Above it, a field called Month offers every month that has expenses, such as 2026-01, and the chart shows the one that is chosen.",
        "Add expenses in December and January. After December is chosen in the field Month, the page must show one bar for each category in December, and the same for January.",
        [spend("90"), spend("30", "Rent"), spend("60", "Travel"), spend("80", date="2025-12-05"), spend("20", "Rent", "2025-12-06"), spend("50", "Travel", "2025-12-07"), type_in("Month", "2025-12"), *bars(80, 20, 50), type_in("Month", "2026-01"), *bars(90, 30, 60)],
        [[spend("25", date="2025-10-05"), spend("100", "Rent", "2025-10-06"), spend("70", "Other", "2025-10-07"), spend("60"), spend("45", "Other"), type_in("Month", "2025-10"), *bars(25, 100, 70), spend("15", date="2025-10-09"), type_in("Month", "2025-10"), *bars(40, 100, 70), RELOAD, type_in("Month", "2025-10"), *bars(40, 100, 70), type_in("Month", "2026-01"), spend("30", "Rent"), type_in("Month", "2026-01"), *bars(60, 45, 30)]],
        ("entry.date.startsWith(find('month').value)", "entry.date <= `${find('month').value}-31`"),
    ),
    Request(
        "table-sort", "Show a table that sorts", "Below the totals, a table shows all expenses, with the columns Date, Category, and Amount. A click on the title of a column sorts the table by that column.",
        "Add expenses of 45, 100, and 7. The table must show them, and after a click on Amount, they must stand in the order of their amounts.",
        [spend("45", "Rent", "2026-01-07"), spend("100", date="2026-01-03"), spend("7", "Travel", "2026-01-09"), table(row=["45", "Rent"]), {"do": "head", "column": "Amount"}, table(order=["7", "45", "100"], either=True)],
        [
            [spend("45", "Rent", "2026-01-07"), spend("100", "Travel", "2025-12-30"), spend("7", date="2026-01-09"), spend("250", "Other", "2026-01-01"), *(step for column, texts in (("Amount", ["7", "45", "100", "250"]), ("Date", ["100", "250", "45", "7"]), ("Category", ["7", "250", "45", "100"])) for step in ({"do": "head", "column": column}, table(order=texts, either=True)))],
            [spend("45", "Rent"), spend("100"), table(row=["100", "Food"]), delete("45"), table(row=["100", "Food"]), table(no=["45"]), RELOAD, table(row=["100", "Food"]), table(no=["45"]), spend("9.5", "Other"), table(row=["9.5", "Other"])],
        ],
        ("sorter: 'number'", "sorter: 'string'"),
    ),
    Request(
        "table-edit", "Change amounts in a table", "Below the totals, a table shows all expenses, with the columns Date, Category, and Amount. After a click on an amount in the table, a person can type another one and press Enter. The totals change too.",
        "Add expenses of 40 and 15. After a click on 40 in the table, type 25 and press Enter. The table and the totals must show the new amount.",
        [spend("40"), spend("15", "Rent"), {"do": "edit", "row": ["40", "Food"], "text": "25"}, *see("Food: $25.00", "Everything: $40.00"), table(row=["25", "Food"])],
        [[spend("40"), spend("15", "Rent", "2026-01-09"), spend("60", "Travel", "2026-01-02"), {"do": "edit", "row": ["60", "Travel"], "text": "75.5"}, *see("Travel: $75.50", "Food: $40.00", "Everything: $130.50"), RELOAD, *see("Travel: $75.50", "Everything: $130.50"), table(row=["75.5", "Travel"]), {"do": "edit", "row": ["15", "Rent"], "text": "20"}, *see("Rent: $20.00", "Everything: $135.50"), spend("4.5"), *see("Everything: $140.00"), RELOAD, *see("Rent: $20.00", "Everything: $140.00")]],
        ("setTimeout(save)", "setTimeout(show)"),
    ),
    Request(
        "table-search", "Search in a table", "Below the totals, a table shows all expenses, with the columns Date, Category, and Amount. Above it, there is a field called Search. While someone types there, the table shows only the expenses with these letters in their date or category. Big and small letters are the same.",
        "Add expenses for Food, Rent, and Travel. After typing rent into Search, the table must show only the one for Rent.",
        [spend("40"), spend("15", "Rent"), spend("60", "Travel"), table(row=["40", "Food"]), type_in("Search", "rent"), table(row=["15", "Rent"]), table(no=["40", "Food"]), table(no=["60", "Travel"])],
        [[spend("40"), spend("15", "Rent", "2025-12-09"), spend("60", "Travel", "2025-12-30"), type_in("Search", "2025-12"), table(of=["40", "15", "60"], count=2), table(no=["40"]), type_in("Search", "TRAV"), table(row=["60", "Travel"]), table(no=["15"]), type_in("Search", "zebra"), {"do": "gone", "text": "zebra"}, type_in("Search", ""), table(of=["40", "15", "60"], count=3), spend("7", "Other"), type_in("Search", "other"), table(row=["7", "Other"]), table(no=["40"]), *see("Everything: $122.00")]],
        ("`${entry.date} ${entry.category}`.toLowerCase()", "`${entry.date} ${entry.category}`"),
    ),
    Request(
        "table-pages", "Show a table in pages", "Below the totals, a table shows the expenses, with the columns Date, Category, and Amount, the newest one first. It shows only 5 of them at a time. A button called Next shows the ones after that, and a button called Prev goes back.",
        "Add seven expenses. The table must show the five newest ones, and after a click on Next, the other two.",
        [*SEVEN, table(of=["12", "13", "14", "15", "16", "17", "18"], count=5), table(order=["18", "17", "16"]), press("Next"), table(of=["12", "13", "14", "15", "16", "17", "18"], count=2), table(row=["12"])],
        [[*SEVEN, table(order=["18", "17", "16", "15", "14"]), table(no=["13"]), press("Next"), table(order=["13", "12"]), table(no=["14"]), press("Prev"), table(order=["18", "17", "16", "15", "14"]), table(no=["13"]), spend("99", "Rent", "2026-01-12"), table(row=["99", "Rent"]), table(of=["12", "13", "14", "15", "16", "17", "18", "99"], count=5), RELOAD, table(order=["99", "18", "17", "16", "15"]), *see("Everything: $204.00")]],
        ("paginationSize: 5", "paginationSize: 6"),
    ),
    Request(
        "table-sum", "Show one category with its sum", "Below the totals, a table shows the expenses, with the columns Date, Category, and Amount. Above it, a field called Show offers All and every category, and the table shows only the expenses of the chosen one. The last line of the table shows the sum of the expenses in it.",
        "Add expenses of 40 and 35 for Food, and 15 for Rent. With Food chosen in the field Show, the table must show only those two and their sum, 75.",
        [spend("40"), spend("35", date="2026-01-08"), spend("15", "Rent"), table(row=["90"]), type_in("Show", "Food"), table(row=["75"]), table(row=["40", "Food"]), table(no=["15"])],
        [[spend("40"), spend("35", date="2026-01-08"), spend("15", "Rent"), spend("22.5", "Rent", "2026-01-02"), type_in("Show", "Rent"), table(row=["37.5"]), table(no=["40"]), table(no=["112.5"]), type_in("Show", "All"), table(row=["112.5"]), table(row=["40", "Food"]), type_in("Show", "Rent"), spend("10", "Rent"), type_in("Show", "Rent"), table(row=["47.5"]), RELOAD, type_in("Show", "Food"), table(row=["75"]), table(no=["15"])]],
        ("data: shown,", "data: entries,"),
    ),
    Request(
        "sql-ask", "Ask questions in SQL", "There is a field called Question and a button called Ask. In the field, a person writes a question in SQL about the table expenses, which has the columns date, category, and amount, such as SELECT SUM(amount) FROM expenses. After a click on Ask, the page shows the answer.",
        "Add expenses of 40 and 60 for Food, and 15 for Rent. Ask: SELECT SUM(amount) * 3 FROM expenses WHERE category = 'Food'. The page must show 300.",
        [spend("40"), spend("60"), spend("15", "Rent"), *ask("SELECT SUM(amount) * 3 FROM expenses WHERE category = 'Food'"), *see("300")],
        [[spend("40"), spend("60", date="2025-12-01"), spend("15", "Rent"), *ask("SELECT category, COUNT(*) * 1111 FROM expenses GROUP BY category ORDER BY category"), *see("2222", "1111"), spend("7", "Rent"), *ask("SELECT MAX(date), COUNT(*) * 777 FROM expenses"), *see("3108"), *gone("2222"), delete("7"), *ask("SELECT SUM(amount) * 10 FROM expenses WHERE date >= '2026-01-01'"), *see("550"), RELOAD, *ask("SELECT SUM(amount) * 2 FROM expenses"), *see("230")]],
        ("  fillDatabase();\n  const rows", "  const rows"),
    ),
    Request(
        "sql-change", "Change expenses with SQL", "There is a field called Command and a button called Run. In the field, a person writes a command in SQL that changes the table expenses, which has the columns date, category, and amount, such as UPDATE expenses SET amount = 5 WHERE category = 'Food'. After a click on Run, the list and the totals show the change.",
        "Add expenses of 40 for Food and 15 for Rent. Run: UPDATE expenses SET amount = 22 WHERE category = 'Food'. The totals must show $22.00 for Food and $37.00 for everything.",
        [spend("40"), spend("15", "Rent"), *run("UPDATE expenses SET amount = 22 WHERE category = 'Food'"), *see("Food: $22.00", "Everything: $37.00")],
        [[spend("40"), spend("15", "Rent"), spend("30", "Travel", "2025-12-05"), *run("UPDATE expenses SET amount = amount * 2 WHERE date > '2026-01-01'"), *see("Food: $80.00", "Rent: $30.00", "Everything: $140.00"), RELOAD, *see("Everything: $140.00"), *run("DELETE FROM expenses WHERE category = 'Rent'"), *see("Rent: $0.00", "Everything: $110.00"), *run("INSERT INTO expenses (date, category, amount) VALUES ('2026-01-11', 'Other', 9.5)"), *see("Other: $9.50", "Everything: $119.50"), RELOAD, *see("Everything: $119.50"), delete("9.50"), *see("Everything: $110.00")]],
        ("  save();\n", "  show();\n"),
    ),
    Request(
        "sql-months", "Sum up months and categories", "Below the totals, a table has one row for each month and category with expenses. It shows the month, such as 2026-01, the category, how many expenses there are, and how much they cost together.",
        "Add two expenses for Food in January, 40 and 12, and one in December, 7. The table must have a row with 2026-01, Food, 2, and $52.00.",
        [spend("40"), spend("12", date="2026-01-20"), spend("7", date="2025-12-05"), spend("15", "Rent"), table(row=["2026-01", "Food", "2", "52"]), table(row=["2025-12", "Food", "1", "7"])],
        [[*(spend(amount, category, date) for amount, category, date in (("40", "Food", "2026-01-05"), ("12.5", "Food", "2026-01-31"), ("15", "Rent", "2025-12-31"), ("20", "Rent", "2025-12-01"), ("5", "Rent", "2025-12-09"), ("8", "Travel", "2026-01-01"))), table(row=["2026-01", "Food", "2", "52.5"]), table(row=["2025-12", "Rent", "3", "40"]), table(row=["2026-01", "Travel", "1", "8"]), table(no=["2025-12", "Food"]), delete("12.5"), table(row=["2026-01", "Food", "1", "40"]), RELOAD, table(row=["2025-12", "Rent", "3", "40"]), delete("2026-01-01"), table(no=["2026-01", "Travel"])]],
        ("GROUP BY 1, category", "GROUP BY 1"),
    ),
    Request(
        "sql-days", "Show the most expensive days", "Below the totals, the page shows the three days on which the most was spent, the most expensive one first, such as 2026-01-05: $40.00",
        "Add expenses on four days, and two of them on the same day. The page must show the three most expensive days, each with its sum.",
        [spend("40", date="2026-01-03"), spend("35", "Rent", "2026-01-03"), spend("60", date="2026-01-05"), spend("11", date="2026-01-07"), spend("20", date="2026-01-09"), *see("2026-01-03: $75.00", "2026-01-05: $60.00", "2026-01-09: $20.00"), *gone("2026-01-07: $11.00")],
        [[spend("40", date="2026-01-03"), spend("35", "Rent", "2026-01-03"), spend("50", date="2025-12-05"), spend("51", date="2025-12-05"), spend("11", date="2026-01-07"), spend("20", date="2026-01-09"), {"do": "order", "texts": ["2025-12-05: $101.00", "2026-01-03: $75.00", "2026-01-09: $20.00"]}, *gone("2026-01-07: $11.00"), RELOAD, *see("2025-12-05: $101.00"), delete("20"), *see("2026-01-07: $11.00"), *gone("2026-01-09"), delete("51"), {"do": "order", "texts": ["2026-01-03: $75.00", "2025-12-05: $50.00", "2026-01-07: $11.00"]}]],
        ("SUM(amount)", "MAX(amount)"),
    ),
    Request(
        "sql-above", "Find the expensive categories", "Below the totals, the page shows the categories in which an average expense is above $50, such as: Above $50 on average: Rent. If there is none, it shows: Above $50 on average: none",
        "Add 90 and 30 for Rent, and 40 for Food. The page must show: Above $50 on average: Rent. Before that, it must show: Above $50 on average: none",
        [*see("Above $50 on average: none"), spend("40"), spend("90", "Rent"), spend("30", "Rent"), *see("Above $50 on average: Rent"), *gone("Above $50 on average: none")],
        [[*see("Above $50 on average: none"), spend("50"), *see("Above $50 on average: none"), spend("120", "Travel"), *see("Above $50 on average: Travel"), spend("10", "Travel"), *see("Above $50 on average: Travel"), RELOAD, *see("Above $50 on average: Travel"), spend("10", "Travel"), *see("Above $50 on average: none"), delete("50"), spend("51"), *see("Above $50 on average: Food"), delete("51"), *see("Above $50 on average: none")]],
        ("HAVING AVG(amount) > 50", "HAVING SUM(amount) > 50"),
    ),
    Request(
        "field-apples", "Catch apples", "A part called apple falls from the top, each time at another place. When the player touches it, it is gone, the next one falls, and the page shows one point more. At the start, the page shows Points: 0",
        "An apple must fall. When the player catches it, the page must show Points: 1.",
        [*see("Points: 0"), wait(0.3), drawn("apple"), MARK, wait(0.3), moved("apple", "down", "At the start"), chase("apple", "Points: 1")],
        [[*see("Points: 0"), chase("apple", "Points: 1"), *gone("Points: 2"), wait(0.5), drawn("apple"), chase("apple", "Points: 2"), *gone("Points: 3"), hold("ArrowLeft", 3), hold("ArrowDown", 0.5), wait(15), drawn("apple"), chase("apple", "Points: 3", seconds=60), MARK, hold("ArrowLeft", 0.3), hold("ArrowRight", 0.1), moved("player", "any", "With an arrow key held down")]],
        ("    points += 1;\n", "    points += 2;\n"), "field",
    ),
    Request(
        "field-rock", "Dodge a rock", "A part called rock falls from the top again and again, each time at another place. When it touches the player, the game stops, and the page shows Game over. A button called New game starts the game again.",
        "A rock must fall. When it touches the player, the page must show Game over, and the rock must stand still. After a click on New game, it must fall again.",
        [wait(0.3), drawn("rock"), *gone("Game over"), chase("rock", "Game over"), MARK, wait(0.5), moved("rock", "still", "After Game over"), press("New game"), *gone("Game over"), wait(0.3), MARK, wait(0.2), moved("rock", "down", "After New game")],
        [[*gone("Game over"), chase("rock", "Game over"), MARK, hold("ArrowLeft", 0.3), moved("player", "still", "After Game over"), moved("rock", "still", "After Game over"), press("New game"), wait(0.3), *gone("Game over"), MARK, hold("ArrowLeft", 0.2), moved("player", "left", "With the left arrow held down"), chase("rock", "Game over", seconds=60), press("New game"), *gone("Game over"), wait(0.2), drawn("rock"), chase("rock", "Game over", seconds=60)]],
        ("  rock.y = -30;\n  loop.start();", "  loop.start();"), "field",
    ),
    Request(
        "field-shoot", "Shoot at an enemy", "A part called enemy moves from side to side at the top. The space bar shoots: a part called shot flies up from the player. When it hits the enemy, the shot is gone, and the page shows one point more. At the start, the page shows Points: 0",
        "The enemy must move, and a shot must fly up after the space bar. When a shot hits the enemy, the page must show Points: 1.",
        [*see("Points: 0"), wait(0.2), MARK, wait(0.5), moved("enemy", "any", "At the start"), hold(" "), wait(0.1), MARK, wait(0.2), moved("shot", "up", "After the space bar"), {"do": "tap", "key": " ", "text": "Points: 1", "seconds": 60}],
        [[*see("Points: 0"), {"do": "turned", "part": "enemy", "at": "enemy", "seconds": 20}, wait(5), drawn("enemy"), {"do": "tap", "key": " ", "text": "Points: 1", "seconds": 60}, {"do": "tap", "key": " ", "text": "Points: 2", "seconds": 60}, wait(5), {"do": "absent", "part": "shot", "why": "After the last shot"}, MARK, hold("ArrowLeft", 0.3), moved("player", "left", "With the left arrow held down"), hold(" "), wait(0.1), drawn("shot")]],
        (" && !kontra.collides(shot, enemy)", ""), "field",
    ),
    Request(
        "field-coins", "Collect coins", "Five parts called coin 1, coin 2, coin 3, coin 4, and coin 5 lie on the field. When the player touches one, it is gone. When all of them are gone, the page shows You win.",
        "All five coins must be there. When the player has touched each of them, the page must show You win.",
        [wait(0.2), *map(drawn, COINS), *gone("You win"), *(chase(name, flat=False, seconds=15) for name in COINS), wait(0.2), *see("You win")],
        [[wait(0.2), *map(drawn, COINS), chase("coin 4", flat=False, seconds=15), {"do": "absent", "part": "coin 4", "why": "After the player touched it"}, *gone("You win"), *(chase(name, flat=False, seconds=15) | {"last": {"parts": COINS, "text": "You win"}} for name in ("coin 2", "coin 1", "coin 5", "coin 3")), wait(0.2), *see("You win"), wait(1), *({"do": "absent", "part": name, "why": "After the end"} for name in COINS)]],
        ("coins.length === 0", "coins.length < 2"), "field",
    ),
    Request(
        "field-jump", "Let the player jump", "The up arrow key makes the player jump: it goes up, comes down again, and lands where it was. In the air, the key does nothing. The down arrow key does nothing anymore.",
        "After the up arrow key, the player must go up, and then land where it was.",
        [wait(0.2), MARK, hold("ArrowUp"), wait(0.1), moved("player", "up", "After the up arrow key"), wait(4), moved("player", "still", "After a jump")],
        [
            [wait(0.2), MARK, hold("ArrowUp"), wait(0.1), moved("player", "up", "After the up arrow key"), wait(4), moved("player", "still", "After a jump"), hold("ArrowUp"), wait(0.1), moved("player", "up", "After the second jump"), wait(4), moved("player", "still", "After the second jump"), hold("ArrowDown", 0.5), moved("player", "still", "With the down arrow held down"), hold("ArrowLeft", 0.3), moved("player", "left", "With the left arrow held down")],
            [wait(0.2), {"do": "jump"}],
        ],
        (" && player.y === GROUND", ""), "field",
    ),
]


# Tries from before a mistake in the measurement was corrected don't count, whatever came out. The other ones never met that mistake.
CORRECTED = {("kontra", "with"): 2}


def still_counts(row: dict) -> bool:
    return row.get("corrected", 1) == CORRECTED.get((row["library"], row["way"]), 1)


def requests_id() -> str:
    """Changes whenever a page, a request, a check, or the page of commands does, so old results are never mixed in."""
    parts = [[one.id, one.goal, one.says, one.shown, one.hidden, *(one.start(way).files for way in WAYS), LIBRARIES[one.library].commands] for one in REQUESTS]
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:10]


def order(runs: int = RUNS) -> list[tuple[int, Request, str]]:
    """First every try with a library, because 7 of them that aren't right already decide. In both halves, every library gets its first tries before any gets its second ones."""
    return [(number, one, way) for way in WAYS for number in range(1, runs + 1) for place in range(5) for one in REQUESTS[place::5]]


def prove(name: str) -> list[str]:
    """Show without the AI that this computer can judge the answers for one library: it loads, every right answer passes, and every planted mistake is found."""
    tries = []
    for one in [one for one in REQUESTS if one.library == name]:
        tries += [(f"{one.id}, {way} the library", True, one.solution(way), [one.shown, *one.hidden]) for way in WAYS]
        tries.append((f"{one.id}, planted mistake", False, one.solution("with", one.reply("with").replace(*one.mistake)), one.hidden))
    results = use_anywhere([{"page": one_file(files), "steps": steps} for _, _, files, checks in tries for steps in checks])
    problems = []
    for what, right, _, checks in tries:
        found = [problem for _, result in zip(checks, results) if (problem := changes.problem_in(result))]
        if right and found:
            problems.append(f"{what}: this right answer fails. {found[0]}")
        elif not right and not found:
            problems.append(f"{what}: nothing noticed it.")
    return problems


def try_request(one: Request, way: str, model: str, chat: Callable, number: int) -> dict:
    about = {"request": one.id, "library": one.library, "way": way, "corrected": CORRECTED.get((one.library, way), 1)}
    try:
        row = changes.try_change(Try(one, way), model, chat, number)
    except ModelError as error:
        if "too much code" not in str(error):
            raise
        return about | {"run": number, "model": model, "accepted": False, "passed": False, "detail": str(error), "fixes": 0, "seconds": 0.0}
    return {name: value for name, value in row.items() if name != "change"} | about


class Try:
    """One request in one way, the way changes.py wants it."""
    replaces = False

    def __init__(self, one: Request, way: str) -> None:
        self.id, self.title, self.goal, self.hidden, self.checks = f"{one.id}-{way}", one.title, one.goal, one.hidden, []
        self.begin, self.page, self.make_checks = one.start(way), "game" if one.page == "field" else "tracker", one.checks
        self.start = self.begin.files


def library_report(rows: list[dict], runs: int = RUNS) -> str:
    if not rows:
        return ""
    lines = [
        "", "## Libraries", "", "Five typical requests for each library, with it and without it, made by the app's own engine. A page only counts as right if it also passes checks that the agent never sees.", "",
        "| Library | Way | Right | Right at once | Wrong but passed | Stuck | Median time | Time in all |", "|---|---|---|---|---|---|---|---|",
    ]
    for name, library in LIBRARIES.items():
        for way in WAYS:
            if found := [row for row in rows if row["library"] == name and row["way"] == way]:
                right = [row for row in found if row["passed"]]
                lines.append(
                    f"| {library.version} | {way} | {len(right)} of {len(found)} | {sum(not row['fixes'] for row in right)} | {sum(row['accepted'] and not row['passed'] for row in found)} "
                    f"| {sum(not row['accepted'] for row in found)} | {median(row['seconds'] for row in found):.0f}s | {sum(row['seconds'] for row in found) / 60:.0f} min |"
                )
    lines += ["", f"The rule, written down before the first answer: {RULE}", ""]
    for name, library in LIBRARIES.items():
        lines.append(f"- {library.version}: {decide([row for row in rows if row['library'] == name], runs)}")
    lines += ["", "| Request | With the library | Without it |", "|---|---|---|"]
    for one in REQUESTS:
        cells = []
        for way in WAYS:
            found = [row for row in rows if row["request"] == one.id and row["way"] == way]
            words = [f"{count} {what}" for what, count in (("right", sum(row["passed"] for row in found)), ("wrong but passed", sum(row["accepted"] and not row["passed"] for row in found)), ("stuck", sum(not row["accepted"] for row in found))) if count]
            cells.append(", ".join(words) or "not run")
        lines.append(f"| {one.title} (`{one.id}`) | {' | '.join(cells)} |")
    lines += ["", "What went wrong:", "", *(f"- `{row['request']}`, {row['way']}, try {row['run']}, {'wrong but passed' if row['accepted'] else 'stuck'}: {' '.join(row['detail'].split())[:200]}" for row in rows if not row["passed"])]
    return "\n".join(lines) + "\n"


def count(rows: list[dict]) -> tuple[dict, dict, dict]:
    """For one library, with it and without it: how many tries are right, wrong but passed, and still missing."""
    by_way = {way: [row for row in rows if row["way"] == way] for way in WAYS}
    return tuple({way: number(found) for way, found in by_way.items()} for number in (
        lambda found: sum(row["passed"] for row in found), lambda found: sum(row["accepted"] and not row["passed"] for row in found), lambda found: 5 * RUNS - len(found)))


def settled(rows: list[dict]) -> str | None:
    """What the rule will say about one library, if the missing tries can't change it anymore. Then they don't have to be made.

    The best case for a library: every missing try with it is right, and every one without it is wrong but passed. The worst case is the other way around.
    """
    right, wrong, left = count(rows)
    most, ahead, allowed = right["with"] + left["with"], right["with"] + left["with"] - right["without"], wrong["without"] + left["without"]
    why = [
        *([f"it can get at most {most} right, and needs {LEAST_RIGHT}"] if most < LEAST_RIGHT else []),
        *([f"it can get at most {ahead} more right than without it, and needs {MORE_RIGHT}" if ahead > 0 else f"it can't get more right than without it, and needs {MORE_RIGHT} more"] if ahead < MORE_RIGHT else []),
        *([f"{wrong['with']} are wrong but passed, and without it there can be at most {allowed}"] if wrong["with"] > allowed else []),
    ]
    if why:
        return f"dropped for certain: {', and '.join(why)}."
    ahead = right["with"] - right["without"] - left["without"]
    if right["with"] >= LEAST_RIGHT and ahead >= MORE_RIGHT and wrong["with"] + left["with"] <= wrong["without"]:
        return f"stays for certain: even in the worst case, it gets {right['with']} right, {ahead} more than without it, and no more that are wrong but passed."
    return None


def decide(rows: list[dict], runs: int) -> str:
    """What the rule says about one library."""
    right, wrong, left = count(rows)
    if runs != RUNS:
        return "not decided yet, because some tries are missing."
    if any(left.values()):
        certain = settled(rows)
        return f"{certain} {len(rows)} tries were made, and {sum(left.values())} were skipped." if certain else "not decided yet, because some tries are missing."
    why = [
        *([f"only {right['with'] - right['without']} more right than without it"] if right["with"] - right["without"] < MORE_RIGHT else []),
        *([f"only {right['with']} of 15 right"] if right["with"] < LEAST_RIGHT else []),
        *([f"{wrong['with']} wrong but passed, and {wrong['without']} without it"] if wrong["with"] > wrong["without"] else []),
    ]
    return f"dropped: {', and '.join(why)}." if why else "stays."
