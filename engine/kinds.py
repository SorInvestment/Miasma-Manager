"""The kinds of checks for a bank file, a website, and a game. No AI is involved.

Each kind says what it asks for, what to do on the page, and how to put it into words. The Manager, the office, and the terminal all ask the same questions.
"""
import random
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from .project import Refused

SHOPS = "Bakery Cinema Dentist Florist Garage Hotel Museum Pharmacy Plumber School Tailor Train".split()
PAYS = "Salary Refund Interest Bonus Gift Dividend".split()
LAYOUTS = ("one column for the amount", "separate columns for money out and money in", "a summary above the column names")
WAYS = ("up", "down", "left", "right")
PLAYERS = [{"part": "left paddle", "up": "w", "down": "s"}, {"part": "right paddle", "up": "ArrowUp", "down": "ArrowDown"}]
MONTHS = ("2025-11", "2025-12", "2026-01")
# A small model picks the nearest kind, even if nothing fits. So a kind is offered only if the wish has one of these words. The last kind of each page has none.
NEEDS = {kind: rf"\b(?:{words})\b" for kind, words in {
    "months": r"months?|monthly", "layouts": r"banks?|columns?|files?|formats?|layouts?", "odd": r"lines?|rows?|empty|missing|without|broken", "unreadable": r"read|opens?|wrong|empty|files?",
    "group": r"belongs?|groups?|grouped|categor(?:y|ies)|counts? (?:as|for|towards?)|goes (?:to|into|under)|together|in total|all of them",
    "over": r"(?:more than|over|above)\W+\d\S*|limits?|exceeds?|too much|at most|budget", "loan": r"loans?|mortgages?|borrow\w*|credit",
    "find": r"search\w*|finds?|look\w* (?:for|up)|types?|typing|filters?", "sorted": r"sort\w*|order\w*|top|first", "bars": r"bars?|charts?|graphs?|diagrams?",
    "menu": r"menu|links?|leads?", "phone": r"phones?|mobile|small screens?", "described": r"descri\w+|blind|alt|screen readers?", "section": r"parts?|sections?|areas?|chapters?|menu",
    "pairs": r"\S*\d\S*|prices?|costs?|hours|next to", "gallery": r"pictures?|photos?|images?|gallery", "opens": r"click\w*|press\w*|taps?|opens?|buttons?|questions?|unfolds?",
    "keys": r"keys?|keyboard|press\w*|arrows?|letters?", "bounce": r"bounc\w+|comes? back|hits?", "stop": r"stops?|pauses?|paused", "restart": r"restarts?|again|starts? over|new game|resets?",
    "alone": r"computer|alone|by itself|on its own", "faster": r"fast\w*|speed\w*|quick\w*|slow\w*", "sound": r"sounds?|beeps?|hear|noises?|music|clicks?|pings?",
    "part": r"draws?|called|named|new|more|another|extra|second|adds?|walls?",
}.items()}
NEVER = {
    "sound": r"\b(?:points?|scores?|miss(?:es)?|wins?|loses?)\b",  # It only listens when the ball hits a paddle.
    "part": r"\b(?:words?|says?)\b",
}
ALWAYS = {"file words", "says", "later"}  # They look for a text on the page, so they stay for every wish.
LINES, NUMBER, WORDS = "lines", "number", "words"  # What an answer is. A list of words means that it is one of them.


@dataclass(frozen=True)
class Kind:
    title: str
    means: str
    steps: Callable[[dict, random.Random], list[dict]]
    says: Callable[[dict], str]
    asks: dict[str, tuple[str, str | list[str]]] = field(default_factory=dict)
    optional: tuple[str, ...] = ()
    width: int = 1000


# ---------- a bank file ----------

def dollars(cents: int) -> str:
    return f"{'-' if cents < 0 else ''}${abs(cents) / 100:,.2f}"


def make_payments(luck: random.Random, months: int = 2) -> list[dict]:
    """In each month, one payment that came in and two that went out. Adding these up as numbers with a point gives a result like 0.30000000000000004."""
    shops, pays, payments = luck.sample(SHOPS, months * 2), luck.sample(PAYS, months), []
    for place, month in enumerate(MONTHS[-months:]):
        days = sorted(luck.sample(range(1, 15), 3))
        cents = (luck.randint(1100, 1900) * 100 + 10, -luck.randint(210, 490) * 100 - 20, -luck.randint(33, 90) * 100 - 5)
        names = (pays[place], *shops[place * 2:place * 2 + 2])
        payments += [{"date": f"{month}-{day:02}", "text": name, "cents": amount} for day, name, amount in zip(days, names, cents)]
    sums = [cents for came, went in month_sums(payments).values() for cents in (came, went, came - went)]
    different = len({abs(cents) for cents in (*sums, *(one["cents"] for one in payments if one["cents"] < 0))}) == months * 5
    return payments if different else make_payments(luck, months)  # Otherwise, a wrong number could look right.


def write_file(payments: list[dict], layout: int = 0) -> str:
    """The file that a bank would offer for these payments. Banks write them in these three ways."""
    def day(date: str) -> str:
        return f"{date[5:7]}/{date[8:]}/{date[:4]}"

    def amount(cents: int) -> str:
        return f"{cents / 100:.2f}"

    if layout == 1:
        rows = [f"{one['date']},{one['text']},{amount(-one['cents']) if one['cents'] < 0 else ''},{amount(one['cents']) if one['cents'] > 0 else ''}" for one in payments]
        return "\n".join(["Transaction Date,Description,Debit,Credit", *rows]) + "\n"
    if layout == 2:
        rows = [f'{day(one["date"])},"{one["text"]}, Main Street","{one["cents"] / 100:,.2f}","9,{100 + place}.00"' for place, one in enumerate(payments)]
        return "\r\n".join(["Description,,Summary Amt.", 'Beginning balance as of 11/01/2025,,"9,000.00"', 'Total credits,,"5,000.00"', "", "Date,Description,Amount,Running Bal.", *rows]) + "\r\n"
    return "\n".join(["Date,Description,Amount", *(f"{day(one['date'])},{one['text']},{amount(one['cents'])}" for one in payments)]) + "\n"


def load(payments: list[dict], layout: int = 0) -> dict:
    return {"do": "load", "text": write_file(payments, layout)}


def month_sums(payments: list[dict]) -> dict[str, tuple[int, int]]:
    """What came in and what went out in each month, in cents."""
    months = sorted({one["date"][:7] for one in payments})
    return {month: tuple(abs(sum(one["cents"] for one in payments if one["date"].startswith(month) and (one["cents"] > 0) == came)) for came in (True, False)) for month in months}


def see(text: str, what: str, **more: str) -> dict:
    return {"do": "see", "text": text, "what": what, **more}


def see_months(payments: list[dict]) -> list[dict]:
    return [see(dollars(cents), f"what {name} in {month}") for month, (came, went) in month_sums(payments).items() for name, cents in (("came in", came), ("went out", went), ("is left", came - went))]


def check_months(about: dict, luck: random.Random) -> list[dict]:
    first, second = make_payments(luck), make_payments(luck)
    return [load(first), *see_months(first), {"do": "reload"}, *see_months(first), load(second), *see_months(second)]


def check_layouts(about: dict, luck: random.Random) -> list[dict]:
    steps = []
    for layout in range(3):
        payments = make_payments(luck)
        steps += [{"do": "restart"}] * bool(steps) + [load(payments, layout), *see_months(payments), *(see(one["text"], "a payment") for one in payments)]
    return steps


def check_odd(about: dict, luck: random.Random) -> list[dict]:
    """A file with lines that are no payments: one without a day, one without an amount, and an empty one."""
    payments = make_payments(luck)
    lines = write_file(payments).splitlines()
    text = "\n".join([*lines[:3], "", "01/09/2026,Pending,", *lines[3:], ",Total,99999.00"]) + "\n"
    return [{"do": "load", "text": text}, *see_months(payments), {"do": "gone", "text": "99999", "what": "a line that is no payment"}]


def check_unreadable(about: dict, luck: random.Random) -> list[dict]:
    """A file that is no bank file, and an empty one. The page has to say so, and keep what it has."""
    payments = make_payments(luck)
    return [load(payments), *(step for text in ("Name,Phone\nAda,555-0100\n", "") for step in ({"do": "notice"}, {"do": "load", "text": text}, {"do": "told", "why": "After a file without any payments"}, *see_months(payments)[:3], load(payments)))]


def check_group(about: dict, luck: random.Random) -> list[dict]:
    payments = make_payments(luck)
    for place in (1, 5):  # One in each month, so it is no number that the page shows already.
        payments[place]["text"] = f"{payments[place]['text']} {about['word']}"
    whole = abs(payments[1]["cents"] + payments[5]["cents"])
    shows = see(dollars(whole), f"what went out for {about['group']}", other=dollars(-whole))
    return [load(payments), see(about["group"], "the name of the group"), shows, {"do": "reload"}, shows]


def check_over(about: dict, luck: random.Random) -> list[dict]:
    """In the first file, both months together go above the limit, but neither does alone. In the second one, a month does."""
    limit, payments = int(Decimal(about["limit"]) * 100), make_payments(luck)
    out = [one for one in payments if one["cents"] < 0]

    def spend(*parts: str) -> list[dict]:
        cents = iter(-int(limit * Decimal(part)) for part in parts)
        return [one | {"cents": next(cents)} if one in out else one for one in payments]
    words = {"text": about["words"]}
    return [load(spend("0.3", "0.4", "0.5", "0.2")), {"do": "gone", **words}, load(spend("0.3", "0.4", "0.5", "0.6")), {"do": "see", **words}, {"do": "reload"}, {"do": "see", **words}, load(spend("0.3", "0.4", "0.5", "0.2")), {"do": "gone", **words}]


def monthly_payment(amount: str, yearly_rate: str, months: str) -> str:
    rate, count = Decimal(yearly_rate) / 1200, int(months)
    each = Decimal(amount) * rate / (1 - (1 + rate) ** -count) if rate else Decimal(amount) / count
    return f"{each.quantize(Decimal('0.01'), ROUND_HALF_UP)}"


def press(about: dict) -> list[dict]:
    return [{"do": "press", "on": about["button"]}] if about.get("button") else []


def check_loan(about: dict, luck: random.Random) -> list[dict]:
    steps = []
    for _ in range(2):
        loan = (f"{luck.randint(50, 250) * 100}", f"{luck.randint(8, 20) / 2:g}", f"{luck.randint(2, 6) * 12}")
        steps += [{"do": "enter", "into": about[name], "text": text} for name, text in zip(("amount", "rate", "months"), loan)]
        steps += [*press(about), see(monthly_payment(*loan), "the payment for each month")]
    return steps


def check_find(about: dict, luck: random.Random) -> list[dict]:
    payments = make_payments(luck)
    texts = [one["text"] for one in payments]
    steps = [load(payments), {"do": "enter", "into": about["into"], "text": texts[2].lower()}, *({"do": "gone", "text": text, "what": "a payment without these words"} for text in texts if text != texts[2])]
    return [*steps, see(texts[2], "the payment with these words"), {"do": "enter", "into": about["into"], "text": ""}, *(see(text, "a payment after the search is empty again") for text in texts)]


def check_sorted(about: dict, luck: random.Random) -> list[dict]:
    payments = make_payments(luck)
    low = [one["text"] for one in sorted(payments, key=lambda one: one["cents"])]
    return [load(payments), *press(about), {"do": "order", "texts": low if about["first"] == "money that went out" else low[::-1]}]


def check_bars(about: dict, luck: random.Random) -> list[dict]:
    payments = make_payments(luck, 3)
    return [load(payments), {"do": "bars", "values": [sums[about["of"] == "what went out"] / 100 for sums in month_sums(payments).values()]}]


def check_file_words(about: dict, luck: random.Random) -> list[dict]:
    payments = make_payments(luck)
    return [{"do": "gone", "text": about["words"]}, load(payments), {"do": "see", "text": about["words"]}, {"do": "reload"}, {"do": "see", "text": about["words"]}]


BANK = {
    "months": Kind("It adds up each month", "the page shows for each month what came in, what went out, and what is left", check_months,
        lambda check: "Open a bank file with two months. The page must show what came in, what went out, and what is left in each, right to the cent, and still after it is opened again."),
    "layouts": Kind("It reads the files of different banks", "the page reads a file with other columns", check_layouts,
        lambda check: f"Open three bank files: with {LAYOUTS[0]}, with {LAYOUTS[1]}, and with {LAYOUTS[2]}. Each one must give the right payments."),
    "odd": Kind("It leaves out lines that are no payments", "the page leaves out lines without a date or an amount", check_odd,
        lambda check: "Open a bank file with an empty line, a line without a date, and one without an amount. The others must be added up right."),
    "unreadable": Kind("It says when it can't read a file", "the page says that it can't read a wrong or empty file", check_unreadable,
        lambda check: "Open a file without any payments, and an empty one. The page must say that it can't read them, and keep the payments it has."),
    "group": Kind("It puts payments into a group", "payments with a certain word belong to a category, and the page adds up that category", check_group,
        lambda check: f"Open a bank file where two payments say {check['word']}. The page must show {check['group']} and what both cost together.",
        {"group": ("What is the group called, such as Food?", WORDS), "word": ("Which word in a payment puts it there, such as Market?", WORDS)}),
    "over": Kind("It warns when a month costs too much", "the page shows certain words when more than a limit went out in a month", check_over,
        lambda check: f"Open a bank file. Only if more than ${check['limit']} went out in one month, the page must show {check['words']!r}.",
        {"words": ("Which words does it show then?", WORDS), "limit": ("Above how many dollars in one month?", NUMBER)}),
    "loan": Kind("It works out the payment for a loan", "the page asks for a loan and shows what it costs each month", check_loan,
        lambda check: f"Enter a loan into {check['amount']}, {check['rate']}, and {check['months']}{', click ' + check['button'] if check.get('button') else ''}. The page must show the payment for each month, right to the cent.",
        {"amount": ("What is the field for the amount called?", WORDS), "rate": ("What is the field for the yearly interest in percent called?", WORDS), "months": ("What is the field for the number of months called?", WORDS), "button": ("Which button shows the result? Leave this empty if it shows right away", WORDS)}, ("button",)),
    "find": Kind("It finds payments by their words", "the person types words into a search field, and the list shows only payments with them", check_find,
        lambda check: f"Open a bank file, and type part of a payment into {check['into']}. Only that payment must be left, and all of them again when it is empty.",
        {"into": ("What is the search field called?", WORDS)}),
    "sorted": Kind("It sorts the payments by amount", "the payments are sorted by their amount", check_sorted,
        lambda check: f"Open a bank file{' and click ' + check['button'] if check.get('button') else ''}. The list must start with the most {check['first']}.",
        {"first": ("What stands at the top?", ["money that went out", "money that came in"]), "button": ("Which button sorts them? Leave this empty if they are always sorted", WORDS)}, ("button",)),
    "bars": Kind("It shows the months as bars", "a chart with one bar for each month", check_bars,
        lambda check: f"Open a bank file with three months. The page must show a bar for each, as long as {check['of']}.",
        {"of": ("What do the bars show?", ["what went out", "what came in"])}),
    "file words": Kind("It shows certain words after a file is opened", "anything else. The page shows certain words after a file was opened", check_file_words,
        lambda check: f"Open a bank file. The page must show {check['words']!r} then, and not before.",
        {"words": ("Which words?", WORDS)}),
}


# ---------- a website ----------

def split_pair(line: str) -> tuple[str, str]:
    """Two things that belong together: 'Haircut: $30' or 'Monday = 9 to 5'."""
    one, _, two = re.sub(r"\s+[-=]\s+", ":", line, count=1).partition(":")
    return one.strip(), two.strip()


SITE = {
    "menu": Kind("The menu leads somewhere", "every item in the menu leads to a part of the page", lambda check, luck: [{"do": "menu"}],
        lambda check: "Click every item in the menu. Each must lead to a part of the page that shows something."),
    "phone": Kind("It fits on a phone", "the page fits on a small screen", lambda check, luck: [{"do": "fits"}],
        lambda check: "Open the page on a phone. Nothing may stick out on the side.", width=375),
    "described": Kind("Every picture has a description", "every picture can be shown and says what it shows", lambda check, luck: [{"do": "described"}],
        lambda check: "Look at every picture. Each must be there and have a description."),
    "section": Kind("It has one more part, with a menu item", "a new section on the page that the menu leads to", lambda check, luck: [{"do": "part", "name": check["item"], "texts": check["texts"]}],
        lambda check: f"Click {check['item']} in the menu. That part of the page must show {', '.join(check['texts'])}.",
        {"item": ("What is the new menu item called?", WORDS), "texts": ("Which words does that part show? Take a few that matter, separated by commas", LINES)}),
    "pairs": Kind("It shows things next to each other, such as prices", "a list of prices or opening hours", lambda check, luck: [{"do": "pairs", "pairs": [split_pair(line) for line in check["pairs"]]}],
        lambda check: f"The page must show these next to each other: {', '.join(check['pairs'])}.",
        {"pairs": ("Which ones? Write each pair with a colon, separated by commas", LINES)}),
    "gallery": Kind("It has more pictures", "the page shows new pictures", lambda check, luck: [{"do": "pictures", "names": check["names"]}, {"do": "described"}],
        lambda check: f"The page must show pictures with these descriptions: {', '.join(check['names'])}.",
        {"names": ("What do the pictures show? Separate them by commas", LINES)}),
    "opens": Kind("A click shows more", "a button or a question shows something only after a click on it",
        lambda check, luck: [{"do": "gone", "text": check["words"]}, {"do": "press", "on": check["button"]}, {"do": "see", "text": check["words"]}],
        lambda check: f"Click {check['button']}. Only then, the page must show {check['words']!r}.",
        {"button": ("What is on the button?", WORDS), "words": ("Which words does it show after the click?", WORDS)}),
    "says": Kind("It says certain words", "anything else. The page shows certain words", lambda check, luck: [{"do": "see", "text": check["words"]}],
        lambda check: f"The page must show {check['words']!r}.", {"words": ("Which words?", WORDS)}),
}


# ---------- a game ----------

BEGIN = {"do": "begin"}
GOES_ON, STOPS, BOUNCES = "it goes on", "it stops", "it bounces off"


def moves(part: str, way: str, why: str) -> dict:
    return {"do": "moved", "part": part, "way": way, "why": why}


def check_keys(about: dict, luck: random.Random) -> list[dict]:
    """Both keys of one player move that paddle, and it never leaves the field. The other one can move too, because the computer could play it."""
    me = PLAYERS[about["side"] == "right"]
    steps = [BEGIN]
    for way in ("up", "down"):
        steps += [{"do": "mark"}, {"do": "hold", "key": me[way], "seconds": 0.2}, moves(me["part"], way, f"With {me[way]} held down")]
    held = {"do": "hold", "key": me["up"], "seconds": 3}
    return [*steps, held, {"do": "mark"}, held | {"seconds": 0.5}, moves(me["part"], "still", f"At the edge of the field, with {me['up']} held down")]


def check_restart(about: dict, luck: random.Random) -> list[dict]:
    down = {"do": "hold", "key": "s", "seconds": 0.3}
    return [{"do": "mark"}, BEGIN, see("0 : 0", "the score at the start"), down, {"do": "until", "text": "0 : 0", "no": True, "seconds": 30}, {"do": "press", "on": "Restart"}, see("0 : 0", "the score after Restart"), moves("left paddle", "still", "After Restart, back at its place")]


def check_stop(about: dict, luck: random.Random) -> list[dict]:
    return [BEGIN, {"do": "mark"}, {"do": "wait", "seconds": 0.2}, moves("ball", "any", "After Start"), {"do": "press", "on": "Stop"}, {"do": "mark"}, {"do": "wait", "seconds": 0.5}, moves("ball", "still", "After Stop")]


def check_alone(about: dict, luck: random.Random) -> list[dict]:
    """Nobody holds a key, and it still follows the ball. Most balls come back, so the right player loses fewer points than without it."""
    return [BEGIN, {"do": "mark"}, {"do": "wait", "seconds": 0.9}, moves(about["part"], "any", "Without any key"), {"do": "turned", "part": "ball", "at": about["part"], "seconds": 20}]


def check_later(about: dict, luck: random.Random) -> list[dict]:
    words = {"text": about["words"]}
    stops = [{"do": "mark"}, {"do": "wait", "seconds": 0.5}, moves("ball", "still", f"When the page shows {about['words']!r}")] if about.get("then") == STOPS else []
    return [{"do": "gone", **words}, BEGIN, {"do": "gone", **words}, {"do": "until", **words, "seconds": 120}, *stops, {"do": "press", "on": "Restart"}, {"do": "gone", **words, "what": "these words after Restart"}]


def check_part(about: dict, luck: random.Random) -> list[dict]:
    bounces = [{"do": "turned", "part": "ball", "at": about["part"], "seconds": 60}] if about.get("ball") == BOUNCES else []
    return [BEGIN, {"do": "wait", "seconds": 0.5}, {"do": "drawn", "part": about["part"]}, *bounces]


GAME = {
    "keys": Kind("A player's keys move the right part", "the keys of a player move their paddle", check_keys,
        lambda check: f"Hold {'W and S' if check['side'] == 'left' else 'the up and down arrows'}. The {check['side']} paddle must move up and down, and stay on the field.",
        {"side": ("Which player?", ["left", "right"])}),
    "bounce": Kind("The ball bounces off the paddles", "the ball comes back from a paddle", lambda check, luck: [BEGIN, {"do": "play", "seconds": 8, "sides": PLAYERS}, see("0 : 0", "the score while both players hit every ball")],
        lambda check: "Play for 8 seconds and hit every ball. Nobody may get a point."),
    "stop": Kind("Start and Stop work", "the game can be stopped", check_stop,
        lambda check: "Click Start, and the ball must move. Click Stop, and it must stand still."),
    "restart": Kind("Restart clears everything", "the game starts over", check_restart,
        lambda check: "Play until someone has a point, and click Restart. The score must be 0 : 0, and the paddles must be back at their places."),
    "alone": Kind("The computer plays a part", "the computer moves a paddle, so one person can play alone", check_alone,
        lambda check: f"Start the game without any key. The {check['part']} must move by itself and hit the ball.",
        {"part": ("Which part does the computer play?", ["right paddle", "left paddle"])}),
    "faster": Kind("It gets faster", "the ball gets faster during the game", lambda check, luck: [BEGIN, {"do": "pace", "part": "ball"}, {"do": "play", "seconds": 20, "sides": PLAYERS}, {"do": "faster", "part": "ball"}],
        lambda check: "Play for 20 seconds and hit every ball. The ball must be faster than at the start."),
    "sound": Kind("It makes a sound", "the game makes a sound when the ball hits a paddle", lambda check, luck: [BEGIN, {"do": "play", "seconds": 5, "sides": PLAYERS}, {"do": "heard", "why": "When the ball hits a paddle"}],
        lambda check: "Play for 5 seconds and hit the ball. There must be a sound."),
    "part": Kind("It has one more part", "the game draws something new, such as a wall", check_part,
        lambda check: f"Start the game. It must draw a part called {check['part']!r}{', and the ball must bounce off it' if check.get('ball') == BOUNCES else ''}.",
        {"part": ("What is the new part called?", WORDS), "ball": ("What does the ball do when it gets there?", [GOES_ON, BOUNCES])}, ("ball",)),
    "later": Kind("It shows certain words during the game", "the game says who won, or shows a level", check_later,
        lambda check: f"Play until the page shows {check['words']!r}. {'The ball must stand still then. ' if check.get('then') == STOPS else ''}It must not show that at the start or after Restart.",
        {"words": ("Which words?", WORDS), "then": ("What does the game do then?", [GOES_ON, STOPS])}, ("then",)),
}
MORE = BANK | SITE | GAME


# ---------- what every kind has in common ----------

def fits(kind: str, wish: str) -> bool:
    """Whether a wish can mean this kind at all."""
    return bool(re.search(NEEDS.get(kind, ""), wish, re.IGNORECASE)) and not (kind in NEVER and re.search(NEVER[kind], wish, re.IGNORECASE))


def make_more(kind: str, luck: random.Random, about: dict) -> dict:
    """Turn the choice of one of these kinds into a check. Answers that it doesn't ask for are left out."""
    more, given = MORE[kind], {}
    for name, (question, answer) in more.asks.items():
        text = about.get(name) or ([] if answer == LINES else "")
        if answer == LINES:
            text = [line.strip() for line in (re.split(r",(?!\d{3})|\n", text) if isinstance(text, str) else text) if line.strip()]
        else:
            text = text.strip()
        if not text and name not in more.optional:
            raise Refused(f"Answer this first: {question}")
        if text and isinstance(answer, list) and text not in answer:
            raise Refused(f"Choose one of these: {', '.join(answer)}.")
        if answer == NUMBER and not (re.fullmatch(r"\d{1,9}(\.\d{1,2})?", text) and float(text) > 0):
            raise Refused("Write down the limit as a number above zero.")
        given |= {name: text} if text else {}
    if kind == "pairs" and not all(all(split_pair(line)) for line in given["pairs"]):
        raise Refused("Write each pair with a colon, as in name: price.")
    if kind == "opens" and given["words"].lower().strip(".?!") in given["button"].lower():
        raise Refused("Write down what the page shows after the click, and not what is on the button.")
    return {"kind": kind, **given, "luck": luck.randrange(10 ** 6)}


def use_more(check: dict) -> dict:
    kind = MORE[check["kind"]]
    return {"steps": kind.steps(check, random.Random(check["luck"])), "width": kind.width}


def keeps_payments(before: str, luck: int) -> dict:
    """Payments from before a change have to survive it."""
    payments = make_payments(random.Random(luck))
    return {"before": before, "steps": [load(payments), {"do": "update"}, *(see(one["text"], "a payment from before this change") for one in payments)]}
