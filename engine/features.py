"""The kinds of features a page can have, and how plain code checks each of them. No AI is involved.

Someone only says which kind a feature is. Plain code makes up three entries, uses the page, and works out what it has to show.
"""
import math
import random
import re
from decimal import Decimal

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
    "words": "It shows certain words",
}
MIXED = ("total", "field", "choice")  # For these, one entry has another choice than the others.
# How three values from low to high are dealt out to three entries. Neither is the order of adding, and neither looks like the other one, not even backwards.
RANKS = ([1, 2, 0], [2, 0, 1])
TEXTS = "Apple Birch Cedar Daisy Ember Ginger Honey Ivory Jasmine Koala Lemon Mango Nutmeg Olive Pearl Quartz River Saffron Tulip Umbra Velvet Willow Zebra".split()
STYLE = re.compile(r"""<link\b[^>]*\bhref=["']?(?:\./)?style\.css\b[^>]*>""", re.IGNORECASE)
SCRIPT = re.compile(r"""<script\b[^>]*\bsrc=["']?(?:\./)?script\.js\b[^>]*>\s*</script>""", re.IGNORECASE)
LINE = re.compile(r" \(line (\d+)\)$")
NOTHING_THERE = re.compile(r"\bundefined\b|\bNaN\b|\bnull|\[object Object\]|\bInvalid Date\b")
NEVER_RAN = {"problem": "Not checked, because the page got stuck in the checks before this one.", "screen": "", "errors": [], "stopped": True}


# ---------- three entries ----------

def three(field: dict, luck: random.Random) -> list[str]:
    """Three values that fit into a field, from low to high. Numbers stand in another order if a page sorts them like words: 100 before 45."""
    if field["type"] == "date":
        return [f"2026-01-{day:02}" for day in sorted(luck.sample(range(1, 15), 3))]  # While a page is checked, it is January 15.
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


# ---------- checks ----------

def make_check(kind: str, form: list[dict], luck: random.Random = random, **about) -> dict:
    """Turn the choice of a kind into a check.

    total needs a field and can have another one in each. order needs a field and whether the high or the low end comes first. refuse needs a field
    and a wrong value for it, field needs the new field, and choice needs a field and its new choice. words needs the words and when the page shows them: when it is empty, with three entries,
    or when the total or one entry is above a limit.
    """
    form = [field for field in form if field["type"] != "tick" and field.get("choices") != []]
    if kind == "total":  # A field for words can also be meant for numbers.
        form = [field | {"type": "number", "step": "any"} if field["name"] == about["field"] and field["type"] == "text" else field for field in form]
    fields = {field["name"]: field["type"] for field in form}
    if not key(form):
        raise Refused("This page has no form with words or numbers in it, so nothing can be entered to check it.")
    if kind in ("total", "order", "refuse", "choice") and about["field"] not in fields:
        raise Refused(f"The form has no field {about['field']!r}. It has: {', '.join(fields)}.")
    if kind == "total" and fields[about["field"]] != "number":
        raise Refused(f"{about['field']} is not a number, so it can't be added up.")
    if kind in ("order", "refuse") and fields[about["field"]] == "choice":
        raise Refused(f"{about['field']} has a list of choices. Take a field with a number, a date, or words.")
    if about.get("each") and fields.get(about["each"]) != "choice":
        raise Refused(f"{about['each']} has no list of choices, so there is nothing to add up separately.")
    if kind == "field" and (not about["new"]["name"] or about["new"]["name"] in fields or about["new"]["type"] == "choice" and not about["new"].get("choices")):
        raise Refused("Give the new field a name that the form doesn't have yet, and write down its choices if it has any.")
    if kind == "choice" and fields[about["field"]] != "choice":
        raise Refused(f"{about['field']} has no list of choices, so nothing can be added to it.")
    if kind == "choice":
        known = next(field["choices"] for field in form if field["name"] == about["field"])
        if not about["choice"].strip() or about["choice"].strip().lower() in [choice.lower() for choice in known]:
            raise Refused(f"Write down one new choice that {about['field']} doesn't have yet.")
        form = [field | {"choices": [known[0], about["choice"].strip(), *known[1:]]} if field["name"] == about["field"] else field for field in form]
    if kind == "field" and about["new"]["type"] not in ("text", "number", "date", "choice"):
        raise Refused("A new field is for text, a number, a date, or a choice.")
    if kind == "words" and about["when"] not in ("empty", "entries", "total", "entry"):
        raise Refused("Choose when the page shows the words: for an empty list, for three entries, or when the total or one entry is above a limit.")
    if kind == "words" and not about["words"].strip():
        raise Refused("Write down the words that the page has to show.")
    limited = about.get("when") in ("total", "entry")
    if limited and not (number := next((field["name"] for field in form if field["type"] == "number"), None)):
        raise Refused("The form has no number, so nothing can go above a limit.")
    if limited and not (re.fullmatch(r"\d{1,9}(\.\d{1,2})?", str(about["limit"])) and float(about["limit"]) > 0):
        raise Refused("Write down the limit as a number above zero.")
    entries = make_entries([*form, *([about["new"]] if kind == "field" else [])], kind in MIXED, luck, about=about.get("each"))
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
        return steps
    if kind == "order":
        return [*adds, {"do": "order", "texts": in_order(check, entries)}]
    if kind == "delete":
        gone = keys.pop(1 - turn)  # Never the one that is the lowest or the highest in both turns.
        steps = [*adds, {"do": "remove", "text": gone}, {"do": "only", "texts": keys, "gone": gone}]
        return [*steps, {"do": "gone", "text": added_up(entries, number), "what": "the total from before"}] if number else steps
    if kind == "empty":
        old = [*keys, added_up(entries, number)] if number else keys
        return [*adds, *({"do": "remove", "text": text} for text in keys), {"do": "empty", "texts": old}]
    if kind == "choice":
        return [*adds, {"do": "list", "texts": keys, "text": check["choice"]}]
    if kind == "refuse":
        return [*adds[:2], {"do": "refuse", "texts": keys[:2], "entry": entries[2] | {field: check["wrong"]}, "form": form}]
    if kind == "keep":
        return [*adds, {"do": "reload", "texts": keys}, {"do": "same", "texts": keys}]
    if kind == "field":
        new = check["new"]["name"]
        return [*adds, *({"do": "see", "text": text, "what": f"the {new} of an entry"} for text in dict.fromkeys(entry[new] for entry in entries))]
    see = {"do": "button" if check.get("button") else "see", "text": check["words"]}
    if check["when"] == "empty":
        return [see, adds[0], see | {"do": "gone"}]
    return [*adds, see] if check["when"] == "entries" else [*adds[:-1], see | {"do": "gone"}, adds[-1], see]


def in_order(check: dict, entries: list[dict]) -> list[str]:
    number = any(field["name"] == check["field"] and field["type"] == "number" for field in check["form"])
    ranked = sorted(entries, key=lambda entry: Decimal(entry[check["field"]]) if number else entry[check["field"]], reverse=check["first"] == "high")
    return [entry[key(check["form"])] for entry in ranked]


def use_for(check: dict, luck: random.Random = random) -> dict:
    """One use of the page. It does everything again with other entries, so a page that only knows the right answer for some of them fails."""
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
    other = check | {"wrong": f"-{luck.randint(2, 99)}"} if re.fullmatch(r"-\d+(\.\d+)?", check.get("wrong", "")) else check
    return {"steps": [*steps, {"do": "restart"}, *steps_for(other, make_entries(fields, check["kind"] in MIXED, luck, turn=1, about=check.get("each")), turn=1)]}


# ---------- in words ----------

def listing(parts: list[str]) -> str:
    return f"{', '.join(parts[:-1])}, and {parts[-1]}" if len(parts) > 2 else " and ".join(parts)


def describe_feature(check: dict) -> str:
    kind, field, each = check["kind"], check.get("field"), check.get("each")
    if kind == "update":
        return "Add three entries to the page from before this change, then open it with the change. They must still be there."
    if kind == "own":
        return f"{in_words(check)} the page {'must show' if check['shown'] else 'must not show'} {check['words']!r}."
    entries, (name, *others) = check["entries"], list(dict.fromkeys(filter(None, [key(check["form"]), field, each])))
    add = "Add " + listing([entry[name] + (f" ({', '.join(entry[other] for other in others)})" if others else "") for entry in entries])
    if kind == "total":
        group = f", and {added_up([entry for entry in entries if entry[each] == entries[0][each]], field)} for {entries[0][each]}" if each else ""
        return f"{add}. The {field} total must be {added_up(entries, field)}{group}."
    if kind == "order":
        return f"{add}. They must stand in this order: {', '.join(in_order(check, entries))}."
    if kind == "delete":
        return f"{add}, and delete {entries[1][name]}. It must be gone, and the others must stay."
    if kind == "empty":
        return f"{add}, and delete all of them. None of them may be left, and neither may their total."
    if kind == "choice":
        return f"{add}. The form must offer {check['choice']}, and the list must show it."
    if kind == "refuse":
        what = f"with the {field} {check['wrong']}" if check["wrong"] else f"without {field}"
        return f"Try to add an entry {what}. The page must say something and not add it."
    if kind == "keep":
        return f"{add}, close the page, and open it again. The list must be the same."
    if kind == "field":
        new = check["new"]["name"]
        return f"Add three entries. Their {new} is {listing([entry[new] for entry in entries])}, and the page must show that."
    shows = f"{'have a button called' if check.get('button') else 'show'} {check['words']!r}"
    if check["when"] == "empty":
        return f"The empty page must {shows}, and no longer after the first entry."
    if check["when"] != "entries":
        return f"{add}. Only the last one goes above {check['limit']}, so the page must {shows} then, and not before."
    return f"{add}. The page must {shows}."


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
    """The whole page as one text, with its style and its script inside."""
    style = "<style>\n" + files["style.css"].replace("</style", "<\\/style") + "\n</style>"
    script = f"<script>\n{inner(files['script.js'])}\n</script>"
    page = STYLE.sub(lambda _: style, files["index.html"], count=1)
    tag = SCRIPT.search(page)
    waits = re.search(r"\bdefer\b|\bmodule\b", tag[0])  # Then it runs after the whole page is there.
    return page[:tag.start()] + (page[tag.end():] + script if waits else script + page[tag.end():])


def inner(script: str) -> str:
    """A script that can stand inside a page, where these would end it too early."""
    return re.sub(r"<(?=/script|!--)", r"<\\", script, flags=re.IGNORECASE)


def read_form(files: dict[str, str]) -> list[dict]:
    """The fields that a person fills in to add an entry."""
    [result] = use_anywhere([{"page": one_file(files), "steps": []}])
    if result["problem"]:
        raise Refused(result["problem"])
    return result["form"]


def is_button(words: str, goal: str) -> bool:
    """Whether a step calls these words a button. Then it isn't enough that they stand somewhere on the page."""
    name = r"\s+".join(map(re.escape, words.split()))
    return bool(re.search(rf"""\bbuttons?(?:\s+(?:called|named|labell?ed|titled|that\s+says|with\s+the\s+(?:name|words?|text|label)))?[\s:"'“‘]+{name}(?!\w)|(?<!\w){name}["'”’]?\s+button\b""", goal, re.IGNORECASE))


def ask_for_button(check: dict, goal: str) -> dict:
    return check | {"button": True} if check.get("kind") == "words" and is_button(check["words"], goal) else check


def update_check(before: dict[str, str], form: list[dict]) -> dict:
    """Entries from before a change have to survive it. No other check can notice that, because they all start with an empty page."""
    return {"kind": "update", "before": one_file(before), "form": form}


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
    return make_check(check["kind"], form, **{name: value for name, value in check.items() if name in ("field", "each", "first", "wrong", "new", "choice", "words", "when", "limit", "button")})


def run_features(files: dict[str, str], checks: list[dict]) -> list[dict]:
    """Use the page once for every check, always from the beginning. Only call this after the player has allowed it."""
    if problem := page_problem(files):
        return [{**check, "problem": problem, "now": None, "used": [], "screen": "", "name": describe_feature(check)} for check in checks]
    page, results, stuck = one_file(files), [], 0
    for result in use_anywhere([{"page": page, **use_for(check)} for check in checks]):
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
        "now": result["screen"] if result["problem"] and not result["errors"] and not result.get("stopped") and check["kind"] not in ("update", "empty") else None,
    } for check, result in zip(checks, results)]
