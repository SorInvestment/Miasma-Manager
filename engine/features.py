"""The kinds of features a page can have, and how plain code checks each of them. No AI is involved.

Someone only says which kind a feature is. Plain code makes up three entries, uses the page, and works out what it has to show.
"""
import math
import random
import re
from datetime import date, timedelta
from decimal import ROUND_HALF_DOWN, ROUND_HALF_UP, Decimal

from . import libraries
from .kinds import MORE, keeps_payments, make_more, use_more
from .page import use_anywhere
from .project import Refused

KINDS = {
    "total": "It adds up a field",
    "order": "It sorts the list",
    "delete": "It deletes an entry",
    "refuse": "It doesn't accept a wrong entry",
    "keep": "Everything is still there after closing the page and opening it again",
    "field": "It asks for something new and shows it in the list",
    "choice": "It adds a choice to a list",
    "button": "A new button does something",
    "result": "It works out something from the entries",
    "words": "It shows certain words",
}
DOES = {
    "sort": "sorts the list",
    "only": "shows only some entries",
    "clear": "deletes all entries",
    "copy": "adds an entry once more",
    "undo": "brings back the entry that was deleted last",
    "change": "changes something else on the page",
}
WORKS = {
    "count": "how many there are",
    "sum": "the sum",
    "average": "the average",
    "high": "the highest number",
    "low": "the lowest number",
    "top": "the choice with the highest sum",
    "early": "the entry with the earliest date",
    "late": "the entry with the latest date",
    "part": "what percentage of the sum one choice is",
    "weekday": "the day of the week of each entry",
}
NO_NUMBER = ("count", "early", "late", "weekday")  # To work these out, no number in the form is needed.
COUNTS = {"all": "all of them", "month": "only those from this month", "today": "only those from today", "choice": "only those with one choice"}
DAYS = {"before": "before today", "today": "today", "after": "after today"}
TODAY = date(2026, 1, 15)  # While a page is checked, it is this day.
SAME = "the same again"  # A wrong value that stands for the one of an entry in the list.
MIXED = ("total", "field", "choice", "result")  # For these, one entry has another choice than the others.
# How three values from low to high are dealt out to three entries. Neither is the order of adding, and neither looks like the other one, not even backwards.
RANKS = ([1, 2, 0], [2, 0, 1])
TEXTS = "Apple Birch Cedar Daisy Ember Ginger Honey Ivory Jasmine Koala Lemon Mango Nutmeg Olive Pearl Quartz River Saffron Tulip Umbra Velvet Willow Zebra".split()
EARLY = 1_767_279_600_000  # January 1, 2026, in the afternoon, as JavaScript counts time.
STYLE = re.compile(r"""<link\b[^>]*\bhref=["']?(?:\./)?style\.css\b[^>]*>""", re.IGNORECASE)
SCRIPT = re.compile(r"""<script\b[^>]*\bsrc=["']?(?:\./)?script\.js\b[^>]*>\s*</script>""", re.IGNORECASE)
LINE = re.compile(r" \(line (\d+)\)$")
NOTHING_THERE = re.compile(r"\bundefined\b|\bNaN\b|\bInfinity\b|\bnull|\[object Object\]|\bInvalid Date\b")
NEVER_RAN = {"problem": "Not checked, because the page got stuck in the checks before this one.", "screen": "", "errors": [], "stopped": True}


# ---------- three entries ----------

def three(field: dict, luck: random.Random) -> list[str]:
    """Three values that fit into a field, from low to high. Numbers stand in another order if a page sorts them like words: 100 before 45."""
    if field["type"] == "date":
        return [f"2026-01-{day:02}" for day in sorted(luck.sample(range(1, 15), 3))]  # All of them are before TODAY.
    if field["type"] == "time":
        return [f"{hour}:30" for hour in sorted(luck.sample(range(10, 20), 3))]
    if field["type"] != "number":
        around = {"email": "{}@example.com", "url": "https://{}.example.com"}.get(field["type"])
        return [around.format(text.lower()) if around else text for text in sorted(luck.sample(TEXTS, 3))]
    step, least = Decimal(field.get("step", "1").replace("any", "0.01")), Decimal(field.get("min", "1"))
    if "max" in field:
        places = range(int((Decimal(field["max"]) - least) / step) + 1)
        larger = places[max(0, math.ceil((32 - least) / step)):]  # A number up to 31 could also be a day.
        places = larger if len(larger) > 2 else places if len(places) > 2 else [*places] * 3
        for _ in range(50):
            values = [least + step * place for place in sorted(luck.sample(places, 3))]
            if values != sorted(values, key=str):
                break
    else:
        low, high = (luck.randint(2, 9) + Decimal("0.25"), luck.randint(300, 900) + Decimal("0.5")) if step % 1 else (luck.randint(33, 60), luck.randint(300, 900))
        values = [value + (least if least > 1 else 0) for value in (low, luck.randint(100, 190), high)]
        values = [least + math.ceil((value - least) / step) * step for value in values]
    return [f"{value.normalize():f}" for value in values]


def make_entries(fields: list[dict], mixed: bool, luck: random.Random, turn: int = 0, about: str | None = None) -> list[dict]:
    """Three entries that are easy to tell apart. mixed gives the second one another choice than the others.

    about is the field with choices that is checked. In any other one, the third entry has another choice. Otherwise, a total for Food is also
    the one for Cash, and a page that never adds up Cash would pass.

    A page that sorts by the wrong field has to fail, so no two fields have the same order. With three fields, that takes a second turn.
    """
    entries, place = [{}, {}, {}], 0
    for field in fields:
        if field["type"] == "choice":
            one, other = (field["choices"] * 2)[:2]
            values = [one, one, one] if not mixed else [one, one, other] if about and field["name"] != about else [one, other, one]
        else:
            values, ranks = three(field, luck), RANKS[(place + (turn if place > 1 else 0)) % 2]
            values = [values[rank] for rank in ranks]
            place += 1
        for entry, value in zip(entries, values):
            entry[field["name"]] = value
    return entries


def key(form: list[dict]) -> str | None:
    """The field that tells entries apart."""
    return next((field["name"] for kind in ("text", "number") for field in form if field["type"] == kind), None)


def added_up(entries: list[dict], field: str) -> str:
    return f"{sum(Decimal(entry[field]) for entry in entries).normalize():f}"


def first_of(form: list[dict], kind: str) -> str | None:
    return next((field["name"] for field in form if field["type"] == kind), None)


def suited(check: dict, entries: list[dict], luck: random.Random) -> list[dict]:
    """Entries that only the right way to work it out gets right. The second one never counts if only some of them do."""
    day, number = first_of(check["form"], "date"), check.get("field")
    if check["counts"] == "month":
        entries = [entry | {day: f"{month}-{luck.randint(1, 15):02}"} for entry, month in zip(entries, ("2026-01", "2025-12", "2026-01"))]
    if check["counts"] == "today":
        entries = [entry | {day: f"{TODAY - timedelta(days=days)}"} for entry, days in zip(entries, (0, 1, 0))]
    if check["works"] == "weekday":
        entries = [entry | {day: f"{TODAY - timedelta(days=days + 7 * luck.randint(0, 3))}"} for entry, days in zip(entries, luck.sample(range(7), 3))]
    if check["works"] == "top" and not any(field["name"] == number and ("max" in field or float(field.get("min", "0")) > 1 or float(field.get("step", "1").replace("any", "1")) > 1) for field in check["form"]):
        part = luck.randint(8, 30)  # The second one is the highest, but the others are more together, until the third one is deleted.
        entries = [entry | {number: str(part * times)} for entry, times in zip(entries, (4, 6, 3))]
    return entries


def counted(check: dict, entries: list[dict]) -> list[dict]:
    day = first_of(check["form"], "date")
    fits = {"all": lambda entry: True, "month": lambda entry: entry[day][:7] == f"{TODAY}"[:7], "today": lambda entry: entry[day] == f"{TODAY}", "choice": lambda entry: entry[check["by"]] == check["choice"]}
    return [entry for entry in entries if fits[check["counts"]](entry)]


def worked_out(check: dict, entries: list[dict]) -> list[str]:
    """The right answer. An average and a percentage can be rounded in more than one way."""
    everything, entries, works, field, day = entries, counted(check, entries), check["works"], check.get("field"), first_of(check["form"], "date")
    if works == "count":
        return [str(len(entries))]
    if works in ("early", "late"):
        return [(min if works == "early" else max)(entries, key=lambda entry: entry[day])[key(check["form"])]]
    if works == "top":
        return [max(dict.fromkeys(entry[check["each"]] for entry in entries), key=lambda choice: Decimal(added_up([entry for entry in entries if entry[check["each"]] == choice], field)))]
    if works == "part":
        exact = 100 * Decimal(added_up(entries, field)) / Decimal(added_up(everything, field))
        return [f"{exact.quantize(Decimal(step), ROUND_HALF_UP)}{sign}" for step in ("1", "0.1", "0.01") for sign in ("%", " %", " percent")]
    if works == "average":
        exact = Decimal(added_up(entries, field)) / len(entries)
        return list(dict.fromkeys(f"{exact.quantize(Decimal(step), way).normalize():f}" for step in ("0.01", "0.1", "1") for way in (ROUND_HALF_UP, ROUND_HALF_DOWN)))
    return [added_up(entries if works == "sum" else [(max if works == "high" else min)(entries, key=lambda entry: Decimal(entry[field]))], field)]


def one_less(check: dict, entries: list[dict]) -> int:
    """Which entry to delete, so that the right answer is another one then."""
    now = worked_out(check, entries)
    rests = {place: entries[:place] + entries[place + 1:] for place in (2, 0, 1)}
    return next((place for place, rest in rests.items() if counted(check, rest) and worked_out(check, rest) != now), 2)


# ---------- checks ----------

def make_check(kind: str, form: list[dict], luck: random.Random = random, **about) -> dict:
    """Turn the choice of a kind into a check.

    total needs a field and can have another one in each. order needs a field and whether the high or the low end comes first. refuse needs a field
    and a wrong value for it, field needs the new field, and choice needs a field and its new choice. words needs the words and when the page shows them: when it is empty, with three entries,
    when the total or one entry is above a limit, or when the date of an entry is before, on, or after today. button needs its name and what it does. To sort, it
    also needs what order needs, and to show only some entries, a field and one of its choices. result needs the words next to it, what it works out, of which number,
    and which entries count: to count only some of them, also a field and one of its choices, and to find the choice with the highest sum, the field with the choices.
    """
    if kind in MORE:
        return make_more(kind, luck, about)
    form = [field for field in form if field["type"] != "tick" and field.get("choices") != []]
    if kind == "total":  # A field for words can also be meant for numbers.
        form = [field | {"type": "number", "step": "any"} if field["name"] == about["field"] and field["type"] == "text" else field for field in form]
    fields = {field["name"]: field["type"] for field in form}
    if not key(form):
        raise Refused("This page has no form with words or numbers in it, so nothing can be entered to check it.")
    does = about.get("does") if kind == "button" else None
    if kind == "button" and (does not in DOES or not about["button"].strip()):
        raise Refused("Write down the name of the button, and choose what it does.")
    if (kind in ("total", "order", "refuse", "choice") or does in ("sort", "only")) and about["field"] not in fields:
        raise Refused(f"The form has no field {about['field']!r}. It has: {', '.join(fields)}.")
    if kind == "total" and fields[about["field"]] != "number":
        raise Refused(f"{about['field']} is not a number, so it can't be added up.")
    if (kind in ("order", "refuse") or does == "sort") and fields[about["field"]] == "choice":
        raise Refused(f"{about['field']} has a list of choices. Take a field with a number, a date, or words.")
    if about.get("each") and fields.get(about["each"]) != "choice":
        raise Refused(f"{about['each']} has no list of choices, so there is nothing to add up separately.")
    if kind == "field" and (not about["new"]["name"] or about["new"]["name"] in fields or about["new"]["type"] == "choice" and not about["new"].get("choices")):
        raise Refused("Give the new field a name that the form doesn't have yet, and write down its choices if it has any.")
    if kind == "choice" and fields[about["field"]] != "choice":
        raise Refused(f"{about['field']} has no list of choices, so nothing can be added to it.")
    if does == "only":
        known = next(field.get("choices", []) for field in form if field["name"] == about["field"])
        if about["choice"] not in known or len(known) < 2:
            raise Refused(f"{about['field']} has no choice {about['choice']!r}, so the list can't show only that.")
        form = [field | {"choices": [about["choice"], *(choice for choice in known if choice != about["choice"])]} if field["name"] == about["field"] else field for field in form]
    if kind == "choice":
        known = next(field["choices"] for field in form if field["name"] == about["field"])
        if not about["choice"].strip() or about["choice"].strip().lower() in [choice.lower() for choice in known]:
            raise Refused(f"Write down one new choice that {about['field']} doesn't have yet.")
        form = [field | {"choices": [known[0], about["choice"].strip(), *known[1:]]} if field["name"] == about["field"] else field for field in form]
    if kind == "result":
        about["label"] = about["label"].strip()
        if about["works"] not in WORKS or about["counts"] not in COUNTS:
            raise Refused("Choose what the page works out, and which entries count.")
        if not about["label"] and about["works"] not in ("count", "sum", "average", "part", "weekday"):
            raise Refused("Write down the words that stand next to it on the page.")
        if about["works"] not in NO_NUMBER and fields.get(about["field"]) != "number":
            raise Refused(f"{about['field']} is not a number.")
        if about["works"] == "top" and fields.get(about["each"]) != "choice":
            raise Refused(f"{about['each']} has no list of choices.")
        if about["works"] == "part" and about["counts"] != "choice":
            raise Refused("A percentage is about one choice, such as Rent. Choose that only those with one choice count, and write down which one.")
        if (about["works"] in ("early", "late", "weekday") or about["counts"] in ("month", "today")) and "date" not in fields.values():
            raise Refused("The form has no date.")
        if about["counts"] == "choice":
            known = next((field.get("choices", []) for field in form if field["name"] == about["by"]), [])
            if about["choice"] not in known or len(known) < 2:
                raise Refused(f"{about['by']} has no choice {about['choice']!r}.")
            form = [field | {"choices": [about["choice"], *(choice for choice in known if choice != about["choice"])]} if field["name"] == about["by"] else field for field in form]
    if kind == "field" and about["new"]["type"] not in ("text", "number", "date", "choice"):
        raise Refused("A new field is for text, a number, a date, or a choice.")
    if kind == "words" and about["when"] not in ("empty", "entries", "total", "entry", *DAYS):
        raise Refused("Choose when the page shows the words: for an empty list, for three entries, when the total or one entry is above a limit, or when a date is before, on, or after today.")
    if kind == "words" and not about["words"].strip():
        raise Refused("Write down the words that the page has to show.")
    limited, dated = about.get("when") in ("total", "entry"), about.get("when") in DAYS
    if dated and "date" not in fields.values():
        raise Refused("The form has no date, so nothing can be before or after today.")
    if limited and not (number := next((field["name"] for field in form if field["type"] == "number"), None)):
        raise Refused("The form has no number, so nothing can go above a limit.")
    if limited and not (re.fullmatch(r"\d{1,9}(\.\d{1,2})?", str(about["limit"])) and float(about["limit"]) > 0):
        raise Refused("Write down the limit as a number above zero.")
    entries = make_entries([*form, *([about["new"]] if kind == "field" else [])], kind in MIXED or does == "only", luck, about=about["field"] if does == "only" else about.get("by") or about.get("each"))
    if kind == "result":
        entries = suited({**about, "form": form}, entries, luck)
    if dated:  # Only the last one counts. The other two are as close to it as they can be.
        day = next(field["name"] for field in form if field["type"] == "date")
        away = {"before": (luck.randint(2, 9), 0, -1), "today": (-1, 1, 0), "after": (-luck.randint(2, 9), 0, 1)}[about["when"]]
        entries = [entry | {day: f"{TODAY + timedelta(days=days)}"} for entry, days in zip(entries, away)]
    if limited:  # The first two stay below it, or only together go above it. No entry is exactly at the limit.
        parts = (Decimal("0.4"), Decimal("0.8")) if about["when"] == "total" else (Decimal("0.6"), Decimal("0.8"), Decimal("1.2"))
        step = Decimal("0.01") if float(next(field for field in form if field["name"] == number).get("step", "1").replace("any", "0.01")) % 1 else Decimal(1)
        entries = [entry | {number: f"{math.ceil(Decimal(about['limit']) * part / step) * step:f}"} for entry, part in zip(entries, parts)]
    return {"kind": kind, **about, "form": form, "entries": entries}


def steps_for(check: dict, entries: list[dict], turn: int = 0) -> list[dict]:
    """What to do on the page, and what it has to show then."""
    kind, form, field = check["kind"], check["form"], check.get("field")
    adds = [{"do": "add", "entry": entry, "form": form, "exact": "each" in check or kind == "choice"} for entry in entries]
    name, number = key(form), next((field["name"] for field in form if field["type"] == "number"), None)
    keys = [entry[name] for entry in entries]
    if kind == "total":
        steps = [*adds, {"do": "see", "text": added_up(entries, field), "what": f"the {field} total"}]
        if each := check.get("each"):
            choice = entries[0][each]
            steps.append({"do": "see", "text": added_up([entry for entry in entries if entry[each] == choice], field), "what": f"the {field} total for {choice}"})
        # A total that is right at first can still stay the same forever. Without the second entry, it would be the same as the one for the choice of the others.
        left = entries[:2]
        return [
            *steps, {"do": "remove", "text": entries[2][name], "maybe": True}, {"do": "see", "text": added_up(left, field), "what": f"the {field} total after one entry was deleted"},
            {"do": "gone", "text": added_up(entries, field), "what": f"the {field} total from before an entry was deleted"},
        ]
    if kind == "button":
        same = [{"do": "see", "text": added_up(entries, number), "what": "the total, which has to stay the same after the click"}] if check.get("totals") and number else []
        if check["does"] == "only" and turn:  # What is added later must not bring back what the button hides.
            *press, only = after_click(check, entries, keys)
            return [*adds[:2], *press, adds[2], only, *same]
        return [*adds, *after_click(check, entries, keys), *same]
    if kind == "order":
        return [*adds, {"do": "order", "texts": in_order(check, entries)}]
    if kind == "delete":
        gone = keys.pop(1 - turn)  # Never the one that is the lowest or the highest in both turns.
        steps = [*adds, {"do": "remove", "text": gone}, {"do": "only", "texts": keys, "gone": gone}]
        return [*steps, {"do": "gone", "text": added_up(entries, number), "what": "the total from before"}] if number else steps
    if kind == "empty":
        old = [*keys, added_up(entries, number)] if number else keys
        return [{"do": "blank"}, *adds, *({"do": "remove", "text": text} for text in keys), {"do": "empty", "texts": old, "names": [choice for field in form for choice in field.get("choices", [])]}]
    if kind == "result" and check["works"] == "weekday":
        days = [{"do": "weekday", "near": entry[name], "others": [other for other in keys if other != entry[name]], "text": f"{date.fromisoformat(entry[first_of(form, 'date')]):%A}"} for entry in entries]
        return [*adds, *days, {"do": "reload"}, *days]
    if kind == "result":
        place = one_less(check, entries)
        about = {"do": "beside", "label": re.sub(r"(?<=\w\w)s$", "", check["label"]) if check["works"] == "count" else check["label"]}  # One expense, two expenses.
        now, then = about | {"texts": worked_out(check, entries)}, about | {"texts": worked_out(check, entries[:place] + entries[place + 1:]), "after": "after an entry was deleted"}
        return [*adds, now, {"do": "reload"}, now, {"do": "remove", "text": keys[place], "maybe": True}, then]
    if kind == "choice":
        return [*adds, {"do": "list", "texts": keys, "text": check["choice"]}]
    if kind == "refuse":
        return [*adds[:2], {"do": "refuse", "texts": keys[:2], "entry": entries[2] | {field: entries[0][field] if check["wrong"] == SAME else check["wrong"]}, "form": form}]
    if kind == "keep":
        return [*adds, {"do": "reload", "texts": keys}, {"do": "same", "texts": keys}]
    if kind == "field":
        new = check["new"]["name"]
        return [*adds, *({"do": "see", "text": text, "what": f"the {new} of an entry"} for text in dict.fromkeys(entry[new] for entry in entries))]
    see = {"do": "see", "text": check["words"]}
    if check["when"] == "empty":
        return [see, adds[0], see | {"do": "gone"}, {"do": "remove", "text": keys[0], "maybe": True}, see | {"what": "the words for an empty list after the last entry was deleted"}]
    remove, text = {"do": "remove", "text": keys[-1], "maybe": True}, {"text": check["words"]}
    if check["when"] == "entries":
        return [*adds, see, {"do": "reload"}, {"do": "lasting", **text}, remove, {"do": "notice", **text}, {"do": "reload"}, {"do": "steady", **text}]
    again = [{"do": "reload"}, see | {"what": "the right words after it was opened again"}] if stays(check) else []
    return [*adds[:-1], see | {"do": "gone"}, adds[-1], see, *again, remove, see | {"do": "gone"}]


def stays(check: dict) -> bool:
    """Whether the words belong to the entries, and not to the moment when one is added. That could also be a message that goes away."""
    return check["when"] == "total" or bool(check.get("stays"))


def after_click(check: dict, entries: list[dict], keys: list[str]) -> list[dict]:
    """Click the new button, and look at what it has to do. What changes the entries has to be saved too."""
    click = {"do": "press", "on": check["button"], "near": keys[0]}
    press = [{"do": "notice"}, click, {"do": "changed", "on": check["button"]}]  # Otherwise, a button that does nothing looks as if it did the wrong thing.
    does, number = check["does"], next((field["name"] for field in check["form"] if field["type"] == "number"), None)
    if does == "sort":
        return [click, {"do": "order", "texts": in_order(check, entries)}]
    if does == "only":
        return [*press, {"do": "only", "texts": [keys[0], keys[2]], "gone": keys[1], "why": f"After a click on \"{check['button']}\", the list must show only those with {check['field']} {check['choice']}, also when something is added then"}]
    if does == "clear":
        empty = {"do": "empty", "texts": [*keys, *([added_up(entries, number)] if number else [])]}
        return [*press, empty, {"do": "reload"}, empty]
    if does == "copy":  # A total can show the same number, but not the whole entry.
        more = {"do": "more", "on": check["button"], "texts": [entries[0][field["name"]] for field in check["form"] if field["type"] != "choice"]}
        return [more | {"do": "notice"}, click, more, {"do": "reload"}, more]
    if does == "undo":
        back = {"do": "see", "text": keys[1], "what": "the entry that was deleted"}
        return [{"do": "remove", "text": keys[1]}, *press, back, {"do": "reload"}, back]
    # A second click and opening the page again show what the first click left behind. The button can have another name by then.
    return [{"do": "tick", "near": keys[0]}, *press, {"do": "reload"}, click | {"near": keys[1], "maybe": True}]


def in_order(check: dict, entries: list[dict]) -> list[str]:
    number = any(field["name"] == check["field"] and field["type"] == "number" for field in check["form"])
    ranked = sorted(entries, key=lambda entry: Decimal(entry[check["field"]]) if number else entry[check["field"]], reverse=check["first"] == "high")
    return [entry[key(check["form"])] for entry in ranked]


def use_for(check: dict, luck: random.Random = random) -> dict:
    """One use of the page. It does everything again with other entries, so a page that only knows the right answer for some of them fails."""
    if check["kind"] in MORE:
        return use_more(check)
    if check["kind"] == "payments":
        return keeps_payments(check["before"], check["luck"])
    if check["kind"] == "stays":
        return {"before": check["before"], "steps": [{"do": "remember"}, {"do": "update"}, {"do": "stays"}]}
    if check["kind"] == "update":
        entries, name = make_entries(check["form"], False, luck), key(check["form"])
        still = [{"do": "see", "text": entry[name], "what": "an entry from before this change"} for entry in entries]
        return {"before": check["before"], "steps": [*({"do": "add", "entry": entry, "form": check["form"]} for entry in entries), {"do": "update"}, *still]}
    if check["kind"] == "own":
        end = [{"do": "see" if check["shown"] else "gone", "text": check["words"]}]
        return {"saved": check["saved"], "now": check["now"], "steps": [*check["steps"], *end]}
    steps = steps_for(check, check["entries"])
    if check["kind"] == "words":  # The same words can depend on the numbers, such as a warning above a limit.
        return {"steps": steps}
    fields = [*check["form"], *([check["new"]] if "new" in check else [])]
    if check["kind"] == "result":
        return {"steps": [*steps, {"do": "restart"}, *steps_for(check, suited(check, make_entries(fields, True, luck, turn=1, about=check.get("by") or check.get("each")), luck), turn=1)]}
    other = check | {"wrong": f"-{luck.randint(2, 99)}"} if re.fullmatch(r"-\d+(\.\d+)?", check.get("wrong", "")) else check
    return {"steps": [*steps, {"do": "restart"}, *steps_for(other, make_entries(fields, check["kind"] in MIXED or check.get("does") == "only", luck, turn=1, about=check["field"] if check.get("does") == "only" else check.get("each")), turn=1)]}


# ---------- in words ----------

def listing(parts: list[str]) -> str:
    return f"{', '.join(parts[:-1])}, and {parts[-1]}" if len(parts) > 2 else " and ".join(parts)


def describe_feature(check: dict) -> str:
    kind, field, each = check["kind"], check.get("field"), check.get("each")
    if kind in MORE:
        return MORE[kind].says(check)
    if kind == "payments":
        return "Open a bank file on the page from before this change, then open the page with the change. The payments must still be there."
    if kind == "stays":
        return "Compare the page with the one from before this change. Every part, menu item, button, and picture must still be there."
    if kind == "update":
        return "Add three entries to the page from before this change, then open it with the change. They must still be there."
    if kind == "own":
        return f"{in_words(check)} the page {'must show' if check['shown'] else 'must not show'} {check['words']!r}."
    entries, (name, *others) = check["entries"], list(dict.fromkeys(filter(None, [key(check["form"]), field, each])))
    add = "Add " + listing([entry[name] + (f" ({', '.join(entry[other] for other in others)})" if others else "") for entry in entries])
    if kind == "total":
        group = f", and {added_up([entry for entry in entries if entry[each] == entries[0][each]], field)} for {entries[0][each]}" if each else ""
        return f"{add}. The {field} total must be {added_up(entries, field)}{group}. After one is deleted, it must be right again."
    if kind == "order":
        return f"{add}. They must stand in this order: {', '.join(in_order(check, entries))}."
    if kind == "delete":
        return f"{add}, and delete {entries[1][name]}. It must be gone, and the others must stay."
    if kind == "empty":
        return f"{add}, and delete all of them. None of them may be left, and neither may their total."
    if kind == "choice":
        return f"{add}. The form must offer {check['choice']}, and the list must show it."
    if kind == "refuse":
        what = f"with the same {field} as one in the list" if check["wrong"] == SAME else f"with the {field} {check['wrong']}" if check["wrong"] else f"without {field}"
        return f"Try to add an entry {what}. The page must say something and not add it."
    if kind == "keep":
        return f"{add}, close the page, and open it again. The list must be the same."
    if kind == "field":
        new = check["new"]["name"]
        return f"Add three entries. Their {new} is {listing([entry[new] for entry in entries])}, and the page must show that."
    if kind == "result" and check["works"] == "weekday":
        days = [date.fromisoformat(entry[first_of(check["form"], "date")]) for entry in entries]
        return f"Add {listing([f'{entry[name]} ({day})' for entry, day in zip(entries, days)])}. In the list, each of them must show the day of the week of its date: {listing([f'{day:%A}' for day in days])}."
    if kind == "result":
        works, some = check["works"], {"all": "", "month": " of those from this month", "today": " of those from today", "choice": f" is {check.get('choice')}" if check["works"] == "part" else f" of those with {check.get('by')} {check.get('choice')}"}[check["counts"]]
        what = {"count": "how many there are", "early": "the one with the earliest date", "late": "the one with the latest date", "part": f"what percentage of the sum of {field}", "top": f"the {each} with the highest sum of {field}"}.get(works, f"{WORKS[works].replace(' number', '')} {field}" if works in ("high", "low") else f"{WORKS[works]} of {field}")
        others = [name for name in (field, each, check.get("by"), first_of(check["form"], "date") if works in ("early", "late") or check["counts"] in ("month", "today") else None) if name and name != key(check["form"])]
        add = "Add " + listing([entry[key(check["form"])] + (f" ({', '.join(entry[other] for other in dict.fromkeys(others))})" if others else "") for entry in entries])
        beside = f"Next to {check['label']!r}, the page" if check["label"] else "The page"
        return f"{add}. {beside} must show {what}{some}: {worked_out(check, entries)[0]}. It must be right again after one is deleted."
    if kind == "button":
        then = {
            "sort": "they must stand in this order: " + ", ".join(in_order(check, entries)) if check["does"] == "sort" else "", "only": f"the list must show only those with {field} {check.get('choice')}, also after another one is added" + (", and the total must stay the same" if check.get("totals") else ""),
            "clear": "all of them must be gone", "copy": f"{entries[0][name]} must be in the list once more", "undo": "it must be back", "change": "something on the page must change",
        }[check["does"]]
        return f"{add}{f', delete {entries[1][name]},' if check['does'] == 'undo' else ','} and click {check['button']}. Then {then}."
    if check["when"] == "empty":
        return f"The empty page must show {check['words']!r}, not after the first entry, and again after that one is deleted."
    if check["when"] in DAYS:
        day = next(field["name"] for field in check["form"] if field["type"] == "date")
        return f"Add three entries. Only the last one has a {day} {DAYS[check['when']]}, so the page must show {check['words']!r} then, not before, and not after it is deleted."
    if check["when"] != "entries":
        return f"{add}. Only the last one goes above {check['limit']}, so the page must show {check['words']!r} then,{' also after it is opened again,' if stays(check) else ''} not before, and not after it is deleted."
    return f"{add}. The page must show {check['words']!r}."


def in_words(check: dict) -> str:
    """What the player did on the page, in one sentence."""
    did = []
    for step in check["steps"]:
        what = {"type": "enter {text} as {into}", "click": "click {on}", "reload": "open the page again"}[step["do"]].format(**step)
        did.append(f"{what} at {step['near']}" if step.get("near") else what)
    text = listing(did) if 0 < len(did) < 9 else f"do the same {len(did)} things as you did" if did else "open the page"
    text = ("with what was saved then, " if check["saved"] else "") + text
    return f"{text[0].upper()}{text[1:]}. Then"


# ---------- running them ----------

def page_problem(files: dict[str, str]) -> str | None:
    """Say which line index.html is missing, or None. Without these two, the other files do nothing."""
    if not STYLE.search(files["index.html"]):
        return 'index.html has to load style.css. Put this line in the head: <link rel="stylesheet" href="style.css">'
    if not SCRIPT.search(files["index.html"]):
        return 'index.html has to load script.js. Put this line at the end of the body: <script src="script.js"></script>'
    return None


def one_file(files: dict[str, str]) -> str:
    """The whole page as one text, with its style, its script, and the library that it asks for inside."""
    style = "<style>\n" + files["style.css"].replace("</style", "<\\/style") + "\n</style>"
    script = f"<script>\n{inner(files['script.js'])}\n</script>"
    page = STYLE.sub(lambda _: style, files["index.html"], count=1)
    tag = SCRIPT.search(page)
    waits = re.search(r"\bdefer\b|\bmodule\b", tag[0])  # Then it runs after the whole page is there.
    return libraries.put_in(page[:tag.start()] + (page[tag.end():] + script if waits else script + page[tag.end():]))


def inner(script: str) -> str:
    """A script that can stand inside a page, where these would end it too early."""
    return re.sub(r"<(?=/script|!--)", r"<\\", script, flags=re.IGNORECASE)


def read_form(files: dict[str, str]) -> list[dict]:
    """The fields that a person fills in to add an entry."""
    [result] = use_anywhere([{"page": one_file(files), "steps": []}])
    if result["problem"]:
        raise Refused(result["problem"])
    return result["form"]


def update_check(before: dict[str, str], form: list[dict]) -> dict:
    """Entries from before a change have to survive it. No other check can notice that, because they all start with an empty page."""
    return {"kind": "update", "before": one_file(before), "form": form}


def payments_check(before: dict[str, str]) -> dict:
    return {"kind": "payments", "before": one_file(before), "luck": random.randrange(10 ** 6)}


def stays_check(before: dict[str, str]) -> dict:
    """A new picture can take the place of an old one, and the check for the new one doesn't notice."""
    return {"kind": "stays", "before": one_file(before)}


def empty_check(form: list[dict]) -> dict:
    """A page can work until its last entry is deleted, and then still show it."""
    return make_check("empty", form)


def missing(result: dict, check: dict) -> dict:
    """Code that uses something that isn't there often causes no error. It only shows words that no person would write."""
    found = NOTHING_THERE.search(result["screen"])
    if result["problem"] or result["errors"] or not found or found[0] in check.get("words", ""):
        return result
    why = "Its code uses something that is not there."
    if check["kind"] == "update":
        why = "Entries from before this change don't have the new field. Find the place that shows it, and show nothing if it is missing, as in ${entry.size ?? ''}."
    return result | {"errors": [f'The page shows "{found[0]}". {why}']}


def can_repeat(files: dict[str, str], check: dict) -> bool:
    """Whether the page lets someone do again what the player did. If not, a check made of it would fail for the wrong reason."""
    [result] = use_anywhere([{"page": one_file(files), **{name: check[name] for name in ("saved", "now", "steps")}}])
    return not result["problem"] or bool(result.get("stopped"))


def remake(check: dict, form: list[dict]) -> dict:
    """The same kind of check for a page whose form is different now."""
    if check["kind"] in MORE:
        return make_check(check["kind"], form, **{name: check[name] for name in MORE[check["kind"]].asks if name in check})
    return make_check(check["kind"], form, **{name: value for name, value in check.items() if name in ("field", "each", "first", "wrong", "new", "choice", "words", "when", "limit", "button", "does", "label", "works", "counts", "by")})


def run_features(files: dict[str, str], checks: list[dict]) -> list[dict]:
    """Use the page once for every check, always from the beginning. Only call this after the player has allowed it."""
    if problem := page_problem(files):
        return [{**check, "problem": problem, "now": None, "used": [], "screen": "", "name": describe_feature(check)} for check in checks]
    page, results, stuck = one_file(files), [], 0
    # A page that doesn't accept days before today still has to accept the entries of every check, so for that page it is earlier.
    early = any(check["kind"] == "refuse" and re.fullmatch(r"\d{4}-\d\d-\d\d", check["wrong"]) and check["wrong"] < f"{TODAY}" for check in checks)
    for result in use_anywhere([{"page": page, **({"now": EARLY} if early else {}), **use_for(check)} for check in checks]):
        results.append(missing(result, checks[len(results)]))
        stuck = stuck + 1 if result.get("stopped") else 0
        if stuck == 2:  # Each time takes a while, and the others would get stuck too.
            break
    results += [NEVER_RAN] * (len(checks) - len(results))
    above = page[:page.index(inner(files["script.js"]))].count("\n")

    def place(error: str) -> str:
        """Say where an error is in script.js, and not in the page with everything in it."""
        line = int(found[1]) - above if (found := LINE.search(error)) else 0
        return LINE.sub(f" (script.js, line {line})" if 0 < line <= files["script.js"].count("\n") + 1 else "", error)

    return [{
        **check, "name": describe_feature(check), "used": [], "screen": result["screen"],
        "problem": "\n".join([place(error) for error in result["errors"]] + [result["problem"]] * bool(result["problem"])) or None,
        # A page that works but shows something else can be meant that way. An error never is.
        "now": result["screen"] if result["problem"] and not result["errors"] and not result.get("stopped") and check["kind"] not in ("update", "empty", "payments", "stays") else None,
    } for check, result in zip(checks, results)]
