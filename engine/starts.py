"""The pages that a browser project can start from. Each one works already, and brings its own checks."""
import re
from dataclasses import dataclass
from pathlib import Path

from .features import KINDS, empty_check, page_problem, payments_check, stays_check, update_check
from .kinds import BANK, GAME, SITE, Kind
from .project import PAGE


@dataclass(frozen=True)
class Start:
    name: str
    title: str  # What the player reads when they choose one.
    already: list[str]
    checks: list[tuple[str, dict]]
    kinds: dict[str, str]
    example: dict[str, str]  # One step, so the Manager knows what a good one looks like.
    more: dict[str, Kind]  # Empty for the tracker. Its kinds are in features.py, and ask about its form.
    careful: str  # What the player has to know before they choose it.
    folder: Path = Path(__file__).with_name("starts")

    @property
    def files(self) -> dict[str, str]:
        return {name: (self.folder / self.name / name).read_text(encoding="utf-8") for name in PAGE}

    def always(self, before: dict[str, str], earlier: list[dict], replaces: bool = False) -> list[dict]:
        """What no change may break, and no other check can notice: what the player has entered has to survive it, and a page without entries has to be empty."""
        if page_problem(before):
            return []
        stays = [] if replaces else [stays_check(before)]
        if self.name in ("website", "game"):
            return stays
        if self.name == "bank":
            return [payments_check(before), *stays]
        form = next(check["form"] for check in reversed(earlier) if "form" in check)
        return [update_check(before, form), empty_check(form), *stays]


def titles(kinds: dict[str, Kind]) -> dict[str, str]:
    return {name: kind.title for name, kind in kinds.items()}


STARTS = {start.name: start for start in [
    Start("tracker", "a list that you fill in, such as your expenses", [
        "You enter an expense with an amount, a category (Food, Rent, Travel, or Other), and a date.",
        "The list shows the newest date first, and each expense can be deleted.",
        "It shows the total of each category and of everything.",
        "It doesn't accept an amount that is not above zero.",
        "Everything is still there when you open the page again.",
    ], [
        ("total", {"field": "Amount", "each": "Category"}), ("order", {"field": "Date", "first": "high"}), ("delete", {}),
        ("refuse", {"field": "Amount", "wrong": "-5"}), ("keep", {}),
    ], KINDS, {"title": "Add a shop to each expense", "goal": "The form asks for the shop too, in a field called Shop. Each expense in the list shows its shop."}, {},
        "In our tests, 6 of 10 changes to lists like this one worked. 2 more were wrong although the app said that they were done, so try out every change yourself."),
    Start("bank", "a page that reads the file from your bank", [
        "You choose a CSV file from your bank. It never leaves your computer.",
        "It shows for each month what came in, what went out, and what is left, right to the cent.",
        "It lists all payments, the newest first.",
        "It reads files with one column for the amount, or with separate columns for money out and money in.",
        "It says so when it can't read a file, and keeps the payments when you open the page again.",
    ], [("months", {}), ("layouts", {}), ("odd", {}), ("unreadable", {})], titles(BANK),
        {"title": "Warn about expensive months", "goal": "When more than $900 went out in a month, the page shows the words Too much next to that month."}, BANK,
        "In our tests, only 2 of 10 changes to this page worked, and the other 8 got stuck. What it does already is tested, and nothing changes until you accept it."),
    Start("website", "a website with a few parts and a menu", [
        "It has three parts: About, What I offer, and Contact.",
        "The menu at the top leads to each part.",
        "It fits on a phone.",
        "Every picture has a description. Until there is a real one, the page draws a colored one with its name.",
    ], [("menu", {}), ("phone", {}), ("described", {})], titles(SITE),
        {"title": "Add a part about the team", "goal": "The menu has a new item called Team. It leads to a part that shows the names Ada and Lin."}, SITE,
        "In our tests, 7 of 10 changes to this website worked. 2 more were wrong although the app said that they were done, so look at every change yourself."),
    Start("game", "a game with two paddles and a ball", [
        "The left player moves a paddle with W and S, and the right player with the up and down arrows.",
        "The ball bounces off the paddles and off the top and the bottom.",
        "A player gets a point when the other one misses the ball, and the score is at the top.",
        "There are buttons for Start, Stop, and Restart.",
    ], [("keys", {"side": "left"}), ("keys", {"side": "right"}), ("bounce", {}), ("stop", {}), ("restart", {})], titles(GAME),
        {"title": "Add a wall in the middle", "goal": "The game draws a new part called wall in the middle of the field. The ball bounces off it."}, GAME,
        "In our tests, only 2 of 10 changes to this game worked. 6 more were wrong although the app said that they were done. So play it after every change, before you accept it."),
]}
TERMINAL = "terminal"
# Small models call anything with money in it a tracker, even a quiz. These words are right more often, and the player can switch. The first line that fits counts.
SUITS = [(name, re.compile(words, re.IGNORECASE)) for name, words in (
    (TERMINAL, r"\bterminal\b|\bcommand.?line\b|\bconsole\b|\bpython\b|\btext (?:game|adventure)\b|\bquiz|\bguess"),
    ("bank", r"\bbank|\bcsv\b|\bstatements?\b|\bcredit card\b|\btransactions?\b|\bloan\b|\bmortgage\b"),
    ("game", r"\bpong\b|\bpaddles?\b|\bping.?pong\b|\b(?:table )?tennis\b|\bair hockey\b|\barcade\b|\bball\b"),
    ("website", r"\bweb ?(?:site|page)\b|\bhome ?page\b|\bportfolio\b|\blanding page\b|\bopening hours\b|\bonline menu\b"),
    (TERMINAL, r"\bgame\b|\bsplit|\bconvert|\bcalculat"),
    ("tracker", r"expens|\bspen[dt]|\bbudget|\bwhere (?:\w+ )?money goes|\bi (?:buy|bought)\b"),
)]


def suggest(idea: str) -> str:
    """Which page an idea could start from, or the terminal if none fits."""
    return next((name for name, words in SUITS if words.search(idea)), TERMINAL)
