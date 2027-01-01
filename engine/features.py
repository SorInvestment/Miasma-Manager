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
    "words": "It shows certain words",
}
MIXED = ("total", "field")  # For these, one entry has another choice than the others.
# How three values from low to high are dealt out to three entries. Neither is the order of adding, and neither looks like the other one, not even backwards.
RANKS = ([1, 2, 0], [2, 0, 1])
TEXTS = "Apple Birch Cedar Daisy Ember Ginger Honey Ivory Jasmine Koala Lemon Mango Nutmeg Olive Pearl Quartz River Saffron Tulip Umbra Velvet Willow Zebra".split()
STYLE = re.compile(r"""<link\b[^>]*\bhref=["']?(?:\./)?style\.css\b[^>]*>""", re.IGNORECASE)
SCRIPT = re.compile(r"""<script\b[^>]*\bsrc=["']?(?:\./)?script\.js\b[^>]*>\s*</script>""", re.IGNORECASE)
LINE = re.compile(r" \(line (\d+)\)$")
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


def make_entries(fields: list[dict], mixed: bool, luck: random.Random, turn: int = 0) -> list[dict]:
    """Three entries that are easy to tell apart. mixed gives the second one another choice than the others.

    A page that sorts by the wrong field has to fail, so no two fields have the same order. With three fields, that takes a second turn.
    """
    entries, place = [{}, {}, {}], 0
    for field in fields:
        if field["type"] == "choice":
            one, other = (field["choices"] * 2)[:2]
            values = [one, other if mixed else one, one]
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
    and a wrong value for it, field needs the new field, and words needs the words and whether the empty page or one with entries shows them.
    """
    form = [field for field in form if field["type"] != "tick" and field.get("choices") != []]
    if kind == "total":  # A field for words can also be meant for numbers.
        form = [field | {"type": "number", "step": "any"} if field["name"] == about["field"] and field["type"] == "text" else field for field in form]
    fields = {field["name"]: field["type"] for field in form}
    if not key(form):
        raise Refused("This page has no form with words or numbers in it, so nothing can be entered to check it.")
    if kind in ("total", "order", "refuse") and about["field"] not in fields:
        raise Refused(f"The form has no field {about['field']!r}. It has: {', '.join(fields)}.")
    if kind == "total" and fields[about["field"]] != "number":
        raise Refused(f"{about['field']} is not a number, so it can't be added up.")
    if kind in ("order", "refuse") and fields[about["field"]] == "choice":
        raise Refused(f"{about['field']} has a list of choices. Take a field with a number, a date, or words.")
    if about.get("each") and fields.get(about["each"]) != "choice":
        raise Refused(f"{about['each']} has no list of choices, so there is nothing to add up separately.")
    if kind == "field" and (not about["new"]["name"] or about["new"]["name"] in fields or about["new"]["type"] == "choice" and not about["new"].get("choices")):
        raise Refused("Give the new field a name that the form doesn't have yet, and write down its choices if it has any.")
    if kind == "words" and not about["words"].strip():
        raise Refused("Write down the words that the page has to show.")
    return {"kind": kind, **about, "form": form, "entries": make_entries([*form, *([about["new"]] if kind == "field" else [])], kind in MIXED, luck)}


def steps_for(check: dict, entries: list[dict], turn: int = 0) -> list[dict]:
    """What to do on the page, and what it has to show then."""
    kind, form, field = check["kind"], check["form"], check.get("field")
    adds = [{"do": "add", "entry": entry, "form": form} for entry in entries]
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
    if kind == "refuse":
        return [*adds[:2], {"do": "refuse", "texts": keys[:2], "entry": entries[2] | {field: check["wrong"]}, "form": form}]
    if kind == "keep":
        return [*adds, {"do": "reload", "texts": keys}, {"do": "same", "texts": keys}]
    if kind == "field":
        new = check["new"]["name"]
        return [*adds, *({"do": "see", "text": text, "what": f"the {new} of an entry"} for text in dict.fromkeys(entry[new] for entry in entries))]
    see = {"do": "see", "text": check["words"]}
    return [see, adds[0], see | {"do": "gone"}] if check["when"] == "empty" else [*adds, see]


def in_order(check: dict, entries: list[dict]) -> list[str]:
    number = any(field["name"] == check["field"] and field["type"] == "number" for field in check["form"])
    ranked = sorted(entries, key=lambda entry: Decimal(entry[check["field"]]) if number else entry[check["field"]], reverse=check["first"] == "high")
    return [entry[key(check["form"])] for entry in ranked]


def use_for(check: dict, luck: random.Random = random) -> dict:
    """One use of the page. It does everything again with other entries, so a page that only knows the right answer for some of them fails."""
    if check["kind"] == "own":
        end = [{"do": "see" if check["shown"] else "gone", "text": check["words"]}]
        return {"saved": check["saved"], "now": check["now"], "steps": [*check["steps"], *end]}
    steps = steps_for(check, check["entries"])
    if check["kind"] == "words":  # The same words can depend on the numbers, such as a warning above a limit.
        return {"steps": steps}
    fields = [*check["form"], *([check["new"]] if "new" in check else [])]
    other = check | {"wrong": f"-{luck.randint(2, 99)}"} if re.fullmatch(r"-\d+(\.\d+)?", check.get("wrong", "")) else check
    return {"steps": [*steps, {"do": "restart"}, *steps_for(other, make_entries(fields, check["kind"] in MIXED, luck, turn=1), turn=1)]}


# ---------- in words ----------

def listing(parts: list[str]) -> str:
    return f"{', '.join(parts[:-1])}, and {parts[-1]}" if len(parts) > 2 else " and ".join(parts)


def describe_feature(check: dict) -> str:
    kind, field, each = check["kind"], check.get("field"), check.get("each")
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
    if kind == "refuse":
        what = f"with the {field} {check['wrong']}" if check["wrong"] else f"without {field}"
        return f"Try to add an entry {what}. The page must say something and not add it."
    if kind == "keep":
        return f"{add}, close the page, and open it again. The list must be the same."
    if kind == "field":
        new = check["new"]["name"]
        return f"Add three entries. Their {new} is {listing([entry[new] for entry in entries])}, and the page must show that."
    if check["when"] == "empty":
        return f"The empty page must show {check['words']!r}, and no longer after the first entry."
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


def run_features(files: dict[str, str], checks: list[dict]) -> list[dict]:
    """Use the page once for every check, always from the beginning. Only call this after the player has allowed it."""
    if problem := page_problem(files):
        return [{**check, "problem": problem, "now": None, "used": [], "screen": "", "name": describe_feature(check)} for check in checks]
    page, results, stuck = one_file(files), [], 0
    for result in use_anywhere([{"page": page, **use_for(check)} for check in checks]):
        results.append(result)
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
        "now": result["screen"] if result["problem"] and not result["errors"] and not result.get("stopped") else None,
    } for check, result in zip(checks, results)]
