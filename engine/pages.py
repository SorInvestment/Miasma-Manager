"""The Manager's work for a project in the browser: a plan, steps, and one check for each step.

It never writes a check itself. It picks the kind of check from a list, and features.py makes the check.
"""
import json
import re
from collections.abc import Callable

from .features import KINDS, NO_NUMBER, SAME, WORKS, make_check
from .kinds import ALWAYS, BOUNCES, LINES, MORE, NUMBER, STOPS, WORDS, fits, split_pair
from .manager import TEXT, _list, _object
from .project import PAGE, Refused
from .starts import Start

START_TITLE = "The page it starts from"
MOST_STEPS = 4
PLAN = """You help beginners plan a small web page for the browser. Do not write any code.

This page already exists and works, and the plan only adds to it:
{already}

Reply with a short plan in under 200 words, using exactly these three headings:

## Goal
One or two sentences about the page that the person wants.

## Features
A bullet list of 1 to {most} things that the person asks for and the page doesn't do yet. Each one is a single thing that a person can see on the page. If it does everything already, write only: - Nothing new

## Done when
A bullet list. Each line says what someone does on the page, and what it shows then.

Add nothing that the person didn't ask for. It is one page on one computer: no accounts, other websites, downloads, or charts."""
STEPS = """You split the work on a web page into steps for a coding assistant. Reply with JSON only.

Rules:
- Use {count}. Each step adds or changes one thing that a person can see on the page.
- Leave out everything that the page does already.
- "kind" is "change" for something new or different, or "fix" to repair something that is wrong now.
- "goal" says in one to three sentences what the page has to do, with the exact names, words, and numbers from the person. Never say how to write the code, and never add a wish of your own.

Example: {example}"""
HALF = """A step of the work on a web page was too hard for a coding assistant. Write a smaller first step toward it. Reply with JSON only.

Rules:
- It does only a part of what the hard step asks for, and a person can already see that part on the page. The rest comes after it.
- "goal" says in one or two sentences what the page has to do, with the exact names, words, and numbers from the hard step. Never say how to write the code, and never add a wish of your own.

Example: {example}"""
STEP = _object(title=TEXT, kind={"type": "string", "enum": ["change", "fix"]}, goal=TEXT)
PICK = """You sort a feature of a web page, so that plain code can check it. Answer with the one kind that fits best.

{kinds}"""
MEANS = {
    "total": "the page adds up a number field",
    "order": "the list is sorted by a field",
    "delete": "an entry can be removed",
    "refuse": "the page does not accept a wrong or empty value",
    "keep": "everything is still there after the page is closed and opened again",
    "field": "the form asks for something new, and the list shows it",
    "choice": "a field that has a list of choices already gets one more choice",
    "button": "a new button that does something when a person clicks it",
    "result": "the page works out one number or name from the entries, such as how many there are, the biggest one, the average, the sum of this month, what percentage something is, the day of the week of each entry, or what comes next",
    "words": "anything else. The page shows certain words, such as a message or a warning",
}
CLICKS = {  # What the Manager answers, and the word for it in a check.
    "it sorts the list": "sort", "it shows only entries with one choice": "only", "it deletes every entry, so that the list is empty": "clear", "it copies an entry": "copy", "it brings back what was deleted": "undo", "something else, such as hiding or changing entries": "change",
}
RESULTS = {text: works for works, text in WORKS.items()}
ELSE = "something else"
TOP, LOW = "highest, newest, or Z", "lowest, oldest, or A"
TYPES = {"words": "text", "a number": "number", "a date": "date"}
WHEN = {"the list is empty": "empty", "there are entries in the list": "entries", "a date is before today": "before", "a date is today": "today", "a date is after today": "after"}
LIMIT = re.compile(r"\b(?:above|over|more than|higher than|greater than|goes past|exceeds?)\s+\$?(\d[\d,]*(?:\.\d+)?)", re.IGNORECASE)
TOGETHER = re.compile(r"\btotal|\bbudget|\btogether\b|\bsum\b|\ball\b|\beverything\b", re.IGNORECASE)
EXAMPLE = re.compile(r"\b(?:such as|e\.g\.|like(?= [\"'\u201c])),?:? [\"'\u201c]?([^\"'\u201c\u201d]+?)[\"'\u201d]?(?:\.(?!\d)|,(?!\d)|$)")
# A small model often answers "the sum", whatever the feature says. These words say it plainly.
NO_SUM = {"average": r"\baverage\b", "high": r"\b(?:biggest|largest|highest)\b", "low": r"\b(?:smallest|lowest|cheapest)\b", "count": r"\b(?:how many|count|number of)\b"}
MONEY = re.compile(r"[$€£]|\b(?:sum|amounts?|spent|cost|how much)\b", re.IGNORECASE)
NAMED = {"field": re.compile(r"\bfield (?:called|named)\b|\bnew field\b|\b(?:form|page) (?:also )?asks\b", re.IGNORECASE), "button": re.compile(r"\bbutton\b", re.IGNORECASE)}  # Features that say themselves what they are.
# The Manager's answer counts as one of these only if the wish says so.
MEANT = {"part": re.compile(r"%|\bpercent(?:age)?s?\b|\bshare\b", re.IGNORECASE), "weekday": re.compile(r"\b(?:day of the week|week ?days?|(?:mon|tues|wednes|thurs|fri|satur|sun)day)\b", re.IGNORECASE)}
# What a wish says about a game. The Manager isn't asked for it.
TELLS = {"then": (re.compile(r"\b(?:stops?|ends?|(?:is|be) over)\b", re.IGNORECASE), STOPS), "ball": (re.compile(r"\bbounces?\b", re.IGNORECASE), BOUNCES)}
# A click counts as one of these only if the wish says so. Otherwise, its check would refuse a right page.
SAYS = {does: re.compile(words, re.IGNORECASE) for does, words in {
    "sort": r"\b(?:sorts?|sorted|order|top|first|last|from a to z)\b", "only": r"\b(?:only|hides?|filters?)\b", "copy": r"\b(?:cop(?:y|ies)|duplicates?|same|once more|repeats?)\b", "undo": r"\b(?:undo|undoes|brings? (?:\w+ ){0,5}back|restores?)\b",
    "clear": r"\b(?:delete|remove|clear|empt(?:y|ie)|throw|forget)(?:e?s)?\b(?!.*\b(?:done|others?|only)\b)",
}.items()}
# Of two answers that say where money goes, the one that the wish says itself.
MONEY_WAYS = {"out": re.compile(r"\b(?:costs?|spen[dt]s?|pa(?:id|ys?)|went out|goes out|expens\w+)\b", re.IGNORECASE), "in": re.compile(r"\b(?:came in|comes in|earn(?:s|ed)?|income|got in)\b", re.IGNORECASE)}
# A check that only looks for words or a new part doesn't know when they have to be there. So it can't test what stands behind one of these.
WHENEVER = re.compile(r"\b(?:if|when(?:ever)?|after|until|once|unless|as soon as|every time)\b[^,.;:]*", re.IGNORECASE)
NO_WHEN = ("says", "file words", "later", "part")
AMOUNT = re.compile(r"[$€£]?\d+(?:[.,:]\d+)*%?(?:\s+(?:seconds?|minutes?|hours?|days?|points?|times|percent))?", re.IGNORECASE)
REPLACES = re.compile(r"\b(?:replac\w+|instead|remov\w+|delet\w+|renam\w+|chang\w+|no longer|without|leave out|take away|(?:is|are) now)\b", re.IGNORECASE)
TWICE = re.compile(r"\b(?:same|twice|duplicates?|already (?:in|on|there|exists?))\b", re.IGNORECASE)
QUOTED = re.compile(r"[\"\u201c]([^\"\u201c\u201d]+)[\"\u201d]|(?<!\w)'([^'\n]+)'(?!\w)")  # Not the one in don't.
SAME_TOTAL = re.compile(r"\btotals?\b[^.;]*\b(?:stays?|same|don't change|doesn't change|not change)\b", re.IGNORECASE)
WHILE = re.compile(r"\b(?:while|as long as|whenever)\b", re.IGNORECASE)
LONG_IDEA = 60  # Words.
MOST_WORDS = 8  # More than this describes the page. It is nothing that the page would show.


def plan_rules(start: Start, idea: str) -> str:
    """Only a long idea may become a big plan. With room for more, a small model adds things that nobody asked for."""
    return PLAN.format(already="\n".join(f"- {line}" for line in start.already), most=12 if len(idea.split()) > LONG_IDEA else 4)


def finished(start: Start, titles: list[str]) -> str:
    return "What the page does already:\n" + "\n".join(f"- {line}" for line in [*start.already, *titles])


def draft_steps(ask: Callable, start: Start, about: str, titles: list[str], form: list[dict], seed: int, fails: Callable, say: Callable, wishes: list[str] = [], each: int = 0) -> list[dict]:
    """Ask for steps, and find a check for each that fails now. A step without one stays without, and the player picks it.

    wishes is what the player approved, or asked for. With one step for each of them, a step says exactly that: a small model that says it again
    leaves out half of it, or adds a word that changes the check. each is how many steps there have to be. Left alone, it puts two wishes into one.
    """
    rules = STEPS.format(count=f"{each} steps, one for each line, in the same order" if each > 1 else "1 step" if each else f"1 to {MOST_STEPS} steps", example=json.dumps({"steps": [{"title": start.example["title"], "kind": "change", "goal": start.example["goal"]}]}))
    reply = ask([{"role": "system", "content": rules}, {"role": "user", "content": f"{finished(start, titles)}\n\n{about}"}], seed=seed, schema=_object(steps=_list(STEP, minItems=each or 1, maxItems=each or MOST_STEPS)))
    if reply.cut_off:
        raise Refused("The Manager's reply was too long. Try again, or ask for less at once.")
    steps = [
        {"title": step["title"].strip(), "agent": "fixer" if step["kind"] == "fix" else "upgrader", "files": PAGE, "goal": step["goal"].strip(), "checks": []}
        for step in json.loads(reply.text)["steps"]
    ]
    if len(steps) == len(wishes):
        steps = [step | {"goal": wish} for step, wish in zip(steps, wishes)]
    for place, step in enumerate(steps):
        say(f"Working out how to test step {place + 1} of {len(steps)}: {step['title']}")
        steps[place] = step | {"checks": find_check(ask, start, f"{step['title']}. {step['goal']}", with_new(form, steps[:place]), seed, fails)}
        if steps[place]["checks"] and (left := untested(step["goal"], steps[place]["checks"])):
            say(f"No check can test this part of step {place + 1}: {'; '.join(left)}. Try that yourself when the step is done.")
        if not steps[place]["checks"] and EXAMPLE.search(step["goal"]):
            say(f"I can't work out the right answer for the example in step {place + 1}, so I can't test it. Choose a check yourself, or change the step.")
    return steps


def half(ask: Callable, start: Start, titles: list[str], task: dict, form: list[dict], seed: int, fails: Callable) -> dict | None:
    """A smaller first half of a step that got stuck, with a check of its own. None if the Manager finds none that can be tested."""
    example = {"title": start.example["title"], "goal": start.example["goal"]}
    messages = [
        {"role": "system", "content": HALF.format(example=json.dumps(example))},
        {"role": "user", "content": f"{finished(start, titles)}\n\nThe step that was too hard: {task['title']}. {task['goal']}"},
    ]
    try:
        step = json.loads(ask(messages, seed=seed, schema=_object(title=TEXT, goal=TEXT), longest=300).text)
    except json.JSONDecodeError:
        return None
    if not step["title"].strip() or not step["goal"].strip() or step["goal"].strip() == task["goal"].strip():
        return None
    checks = find_check(ask, start, f"{step['title']}. {step['goal']}", form, seed, fails)
    if not checks or checks[0] in [{key: value for key, value in check.items() if key != "files"} for check in task["checks"]]:
        return None
    return {"title": step["title"].strip(), "goal": step["goal"].strip(), "checks": [check | {"files": PAGE} for check in checks]}


def with_new(form: list[dict], before: list[dict]) -> list[dict]:
    """The form that a step finds, after the steps before it have added their fields."""
    return form + [check["new"] for step in before for check in step["checks"] if "new" in check]


def find_check(ask: Callable, start: Start, feature: str, form: list[dict], seed: int, fails: Callable) -> list[dict]:
    """Let the Manager pick a kind of check that fails now. One that passes already can't show that this feature was added."""
    passes = []
    for number in range(seed, seed + 3):
        kind, about = pick_more(ask, start, feature, number, passes) if start.more else pick(ask, feature, form, number, passes)
        try:
            check = make_check(kind, form, **about)
        except Refused:
            check = None
        if not check or len(check.get("words", "").split()) > MOST_WORDS or only_a_part(check, feature) or made_up(check, feature):
            continue
        if fails([check]):
            return [check]
        passes.append(kind)
    return []


def pick(ask: Callable, feature: str, form: list[dict], seed: int, without: list[str]) -> tuple[str, dict]:
    """Two short questions: what kind of feature is it, and what is it about? The answers can only be what the form really has."""
    fields = {name: [field["name"] for field in form if field["type"] in types] for name, types in (("number", ["number"]), ("choice", ["choice"]), ("plain", ["text", "number", "date", "time"]))}
    left = [kind for kind in KINDS if kind not in without and (kind != "total" or fields["number"]) and (kind != "choice" or fields["choice"])]
    left = next(([kind] for kind, words in NAMED.items() if kind in left and words.search(feature)), left)
    system = PICK.format(kinds="\n".join(f"{kind}: {MEANS[kind]}." for kind in left))
    has = ", ".join(field["name"] + (f" ({', '.join(field['choices'])})" if field.get("choices") else "") for field in form)
    messages = [{"role": "system", "content": system}, {"role": "user", "content": f"The form of the page: {has}.\nThe feature: {feature}"}]

    def answer(shape: dict, longest: int = 120) -> dict:
        reply = ask(messages, seed=seed, schema=_object(**shape), longest=longest)
        try:
            return json.loads(reply.text)
        except json.JSONDecodeError:
            return {}

    def then(question: str, **shape: dict) -> dict:
        messages.extend([{"role": "assistant", "content": json.dumps({"kind": kind})}, {"role": "user", "content": choose(shape) + question}])
        return answer(shape)

    kind = answer({"kind": one_of(left)}, 30).get("kind", "words")
    if kind == "total":
        found = then("Which number does it add up? And does it show that separately for each choice of a field? If not, answer nothing.", field=one_of(fields["number"]), for_each=one_of(["nothing", *fields["choice"]]))
        each = found.get("for_each", "nothing")
        return kind, {"field": found.get("field", fields["number"][0])} | ({"each": each} if each != "nothing" else {})
    if kind == "order":
        found = then("Which field does it sort by, and what stands at the top?", field=one_of(fields["plain"]), first=one_of([TOP, LOW]))
        return kind, {"field": found.get("field", fields["plain"][0]), "first": "low" if found.get("first") == LOW else "high"}
    if kind == "refuse":
        found = then("Which field is it about? Give one wrong value for it that a person could type in and that the page must not accept. An empty field is also a wrong value.", field=one_of(fields["plain"]), wrong=TEXT)
        return kind, {"field": found.get("field", fields["plain"][0]), "wrong": SAME if TWICE.search(feature) else plain(found.get("wrong", ""))}
    if kind == "field":
        found = then("What is the new field called on the page? If the feature says what a person can choose from, such as Small or Large, write those choices, or else none. And what does a person enter there?", name=TEXT, choices=_list(TEXT, maxItems=8), type=one_of(list(TYPES)))
        return kind, {"new": new_field(found.get("name", ""), TYPES[found.get("type", "words")], found.get("choices", []), feature)}
    if kind == "choice":
        found = then("Which field gets the new choice, and what is the new choice called?", field=one_of(fields["choice"]), choice=TEXT)
        return kind, {"field": found.get("field", fields["choice"][0]), "choice": plain(found.get("choice", ""))}
    if kind == "result":
        dated = any(field["type"] == "date" for field in form)
        works = [text for text, works in RESULTS.items() if works == "count" or (dated if works in NO_NUMBER else fields["number"] and (works not in ("top", "part") or fields["choice"])) and (works not in MEANT or MEANT[works].search(feature))]
        only = {"all of them": ("all",), **({"only those from this month": ("month",), "only those from today": ("today",)} if dated else {}), **{f"only those with {choice}": ("choice", field["name"], choice) for field in form if field["type"] == "choice" for choice in field["choices"]}}
        shape = {"words": TEXT, "works_out": one_of([*works, ELSE]), "counts": one_of(list(only)), **({"number": one_of(fields["number"])} if fields["number"] else {}), **({"choice_of": one_of(fields["choice"])} if fields["choice"] else {})}
        found = then("Which words stand right next to it on the page, without the number or name that changes? What does the page work out, of which number, and which entries count?", **shape)
        if (works := found.get("works_out", ELSE)) != ELSE:
            if RESULTS[works] == "sum":
                works = WORKS[not_a_sum(feature, fields["choice"])]
            counts, *some = only[found["counts"]] if RESULTS[works] != "top" else ("all",)
            if RESULTS[works] == "weekday":
                return kind, {"label": "", "works": "weekday", "counts": "all"}
            named = [("choice", field["name"], choice) for field in form for choice in field.get("choices", []) if re.search(rf"\b{re.escape(choice)}\b", feature)]
            if len(named) == 1 and RESULTS[works] not in ("top", "early", "late") and counts == "all":
                counts, *some = named[0]  # Such as how much went to Rent.
            if RESULTS[works] == "part" and not EXAMPLE.search(feature) and not QUOTED.search(feature):
                found["words"] = ""  # Nobody said which words stand next to it, and a percentage is clear without any.
            about = {"label": label_in(plain(found["words"]), feature, form), "works": RESULTS[works], "counts": counts, **dict(zip(("by", "choice"), some))}
            if counts in ("all", "month", "today") and RESULTS[works] != "top" and dated:
                about["counts"] = "today" if re.search(r"\btoday\b", feature, re.IGNORECASE) else "month" if re.search(r"\bthis month\b", feature, re.IGNORECASE) else "all"
            return kind, about | ({} if RESULTS[works] in NO_NUMBER else {"field": found["number"]}) | ({"each": found["choice_of"]} if RESULTS[works] == "top" else {})
        kind = "words"
    if kind == "words":
        whens = [text for text, when in WHEN.items() if when in ("empty", "entries") or any(field["type"] == "date" for field in form)]
        found = then("Which exact words does the page show then, without any part that changes? And when does it show them?", words=TEXT, when=one_of(whens))
        return kind, shown_words(plain(found.get("words", "")), WHEN[found.get("when", "there are entries in the list")], feature)
    if kind == "button":
        found = then("What is written on the button, and what does a click on it do?", button=TEXT, does=one_of([text for text, does in CLICKS.items() if does != "only" or fields["choice"]]))
        about = {"button": plain(found.get("button", "")), "does": CLICKS.get(found.get("does"), "change")}
        if about["does"] != "change" and not SAYS[about["does"]].search(feature):
            about["does"] = "change"
        if quoted := QUOTED.findall(feature):
            about["button"] = "".join(quoted[0]).strip()
        if about["does"] == "sort":
            found = then("Which field does it sort by, and what stands at the top?", field=one_of(fields["plain"]), first=one_of([TOP, LOW]))
            about |= {"field": found.get("field", fields["plain"][0]), "first": "low" if found.get("first") == LOW else "high"}
        if about["does"] == "only":
            options = [(field["name"], choice) for field in form if field["type"] == "choice" for choice in field["choices"]]
            choice = then("Which choice do the entries have that stay in the list?", choice=one_of([choice for _, choice in options])).get("choice", options[0][1])
            about |= {"field": next(name for name, one in options if one == choice), "choice": choice} | ({"totals": True} if SAME_TOTAL.search(feature) else {})
        return kind, about
    return kind, {}


def pick_more(ask: Callable, start: Start, feature: str, seed: int, without: list[str]) -> tuple[str, dict]:
    """The same two questions for a page without a form. Every kind says itself what it needs to know."""
    left = [kind for kind in start.more if kind not in without and fits(kind, feature)]
    messages = [{"role": "system", "content": PICK.format(kinds="\n".join(f"{kind}: {start.more[kind].means}." for kind in left))}, {"role": "user", "content": f"The feature: {feature}"}]

    def answer(shape: dict, longest: int) -> dict:
        try:
            return json.loads(ask(messages, seed=seed, schema=_object(**shape), longest=longest).text)
        except json.JSONDecodeError:
            return {}

    kind = answer({"kind": one_of(left)}, 30).get("kind", left[-1])
    asks = {name: (re.sub(r", such as [^?]*", "", question.partition(" Leave this empty")[0]), shape) for name, (question, shape) in start.more[kind].asks.items() if name not in start.more[kind].optional or name in NAMED and NAMED[name].search(feature)}
    told = {name: says for name, (words, says) in TELLS.items() if name in start.more[kind].asks and words.search(feature)}
    if not asks:
        return kind, told
    shapes = {name: one_of(shape) if isinstance(shape, list) else _list(TEXT, maxItems=8) if shape == LINES else {"type": "number"} if shape == NUMBER else TEXT for name, (_, shape) in asks.items()}
    questions = "\n".join(f"{name}: {question}" for name, (question, _) in asks.items())
    messages += [{"role": "assistant", "content": json.dumps({"kind": kind})}, {"role": "user", "content": f"{choose(shapes)}Answer these about the feature, with its exact names, words, and numbers:\n{questions}"}]
    found = answer(shapes, 200)
    about = {name: value if isinstance(value, list) else plain(str(value)) for name, value in found.items()}
    if "limit" in asks and (limit := LIMIT.search(feature)):
        about["limit"] = limit[1].replace(",", "")
    quoted = ["".join(words).strip() for words in QUOTED.findall(feature)]
    if "words" in about and (quoted := [words for words in quoted if words != about.get("button")]):
        about["words"] = quoted[0]
    for name, (_, shape) in asks.items():
        if shape == LINES:  # The small model often adds one that nobody asked for. The others are still a check.
            about[name] = [line for line in about.get(name, []) if all(said(part, feature) for part in (split_pair(line) if kind == "pairs" else [line]))]
        elif shape == WORDS and not said(about.get(name, ""), feature) and said(short := re.sub(r"\s+(?:field|button|part)$", "", about.get(name, ""), flags=re.IGNORECASE), feature):
            about[name] = short
        ways = [way for way, words in MONEY_WAYS.items() if words.search(feature)]
        if isinstance(shape, list) and len(ways) == 1 and (right := [one for one in shape if re.search(rf"\b{ways[0]}$", one)]):
            about[name] = right[0]
    return kind, about | told


def tokens(text: str) -> str:
    """Only the words and numbers, so that Logo: $150 and logo 150 are the same."""
    return " " + " ".join(re.sub(r"(?<=\w{3})s$", "", word) for word in re.findall(r"\w+(?:[.:]\d+)*", re.sub(r"(?<=\d),(?=\d{3})", "", text.lower().replace("_", " ")))) + " "


def said(words: str, feature: str) -> bool:
    return bool(tokens(words).strip()) and tokens(words) in tokens(feature)


def a_text(words: str, feature: str) -> bool:
    """Whether the wish gives these words as a text to show, as in: it says Game over. In "the paddle moves with the mouse", paddle is none, and looking for it would test nothing."""
    parts = [re.escape(part) for part in re.findall(r"\w+", words)]
    for found in re.finditer(r"\b" + r"\W+".join(parts) + r"(?!\w)", feature, re.IGNORECASE) if parts else ():
        before = feature[:found.start()]
        if re.search(r"[\"'\u201c:]\s*$", before) or found[0][0].isupper() and not re.search(r"(?:^|[.!?]\s)\s*$", before):
            return True
        if re.search(r"\b(?:say|saying|says|show|shows|read|reads|words?|texts?|messages?|titles?|called|named)\s+$", before, re.IGNORECASE) and not re.match(r"(?:an?|the|my|all|every|each|who|how|what|which|when|where|if|that|it)\b", found[0], re.IGNORECASE):
            return True
    return False


def made_up(check: dict, feature: str) -> bool:
    """A name, number, or text in the check that the wish doesn't have. A small model takes it from an example, or from nowhere, and then no right page can pass, or a wrong one does."""
    if check["kind"] in MORE:
        names = [check[name] for name, (_, shape) in MORE[check["kind"]].asks.items() if shape in (WORDS, NUMBER) and name in check]
    else:
        names = [check[key] for key in ("words", "button", "label", "limit") if check.get(key)] + ([check["choice"]] if check["kind"] == "choice" else [check["new"]["name"]] if "new" in check else [])
    button = re.search(r"\bbutton (?:called |named |that says |saying )?[\"'\u201c]?(.+)", feature, re.IGNORECASE)
    if check["kind"] in ALWAYS and not a_text(check["words"], feature):
        return True
    if "words" in check and button and "button" not in check and tokens(button[1]).startswith(tokens(check["words"])):
        return True  # It is what stands on the button, and not what the page shows.
    if check["kind"] == "words" and not said(check["words"], feature):  # Late: 2 became Late: 1, because one of the made-up entries is late.
        return not all(said(re.sub(r"\d+", " ", name), re.sub(r"\d+", " ", feature)) if name == check["words"] else said(name, feature) for name in names)
    return not all(said(name, feature) for name in names)


def untested(feature: str, checks: list[dict]) -> list[str]:
    """What the wish says and no check looks at: a number, or when something has to happen. Then the player has to try it, because a page that gets it wrong passes too."""
    plain_kinds = all(check["kind"] in NO_WHEN for check in checks)
    used = tokens(" ".join(str(value) for check in checks for key, value in check.items() if key not in ("form", "entries", "luck", "files", "before")))
    used += " ".join(f" {len(value)} " for check in checks for key, value in check.items() if key in ("pairs", "names", "texts"))
    left = [" ".join(found[0].split()) for found in WHENEVER.finditer(feature) if tokens(found[0]) not in used] if plain_kinds and checks else []
    example = EXAMPLE.search(feature)
    for found in AMOUNT.finditer(feature):
        number = re.match(r"[$€£]?([\d.,:]*\d)", found[0])[1].replace(",", "")
        if not any(found[0] in one for one in left) and f" {number} " not in used.replace(",", "") and not (example and example.start() <= found.start() < example.end()):
            left.append(found[0])
    return list(dict.fromkeys(left))


def choose(shape: dict) -> str:
    """The answers to choose from. The shape alone only bends whatever the model wanted to say into one of them, without telling it that there are others."""
    return "".join(f"The answers for {name}: {' | '.join(one['enum'])}.\n\n" for name, one in shape.items() if "enum" in one)


def one_of(words: list[str]) -> dict:
    return {"type": "string", "enum": words}


def plain(text: str) -> str:
    """What a small model means by "" or by words in quotes."""
    text = text.strip()
    return "" if text.lower().strip("()<>\"'") in ("empty", "empty field", "nothing", "") else re.sub(r"^(['\"])(.*)\1$", r"\2", text)


def new_field(name: str, kind: str, choices: list[str], feature: str) -> dict:
    """A new field for a check. Choices count only if the feature names at least two."""
    named = list(dict.fromkeys(choice.strip() for choice in choices if choice.strip() and choice.strip().lower() in feature.lower()))
    return {"name": name.strip().strip(":"), **({"type": "choice", "choices": named} if len(named) > 1 else {"type": kind})}


def not_a_sum(feature: str, choices: list[str]) -> str:
    """What the page works out instead of a sum, if the feature says so. The biggest category is the one with the highest sum, so that stays."""
    found = [works for works, words in NO_SUM.items() if re.search(words, feature, re.IGNORECASE)]
    if not found or (found[0] == "count" and MONEY.search(feature)) or (found[0] in ("high", "low") and any(name.lower() in feature.lower() for name in choices)):
        return "sum"
    return found[0]


def label_in(words: str, feature: str, form: list[dict]) -> str:
    """The words next to a result. An example in the feature, such as This month: $40.00, counts more than the Manager's answer.

    What changes can stand in the middle, as in Rent is 40% of everything. Then the longest part that stays the same counts.
    """
    if example := EXAMPLE.search(feature):
        words = example[1]
    for choice in (choice for field in form for choice in field.get("choices", [])):
        words = re.sub(rf"\b{re.escape(choice)}\b", "\n", words)
    parts = re.sub(r"[$€£]?\b\d[\d,.]*%?|[$€£:\"'()]", "\n", words.partition(":")[0]).split("\n")
    return max((" ".join(part.split()) for part in parts), key=len)


def only_a_part(check: dict, feature: str) -> bool:
    """The wish has an example of something that changes, and the check would only look for the part of it that stays the same. Then any wrong number or name passes.

    A number in the example is fine if it counts the entries, as in 3 expenses, but not in 16 days left.
    """
    if not (example := EXAMPLE.search(feature)) or check["kind"] != "words" or check["when"] != "entries":
        return False
    whole = re.sub(r"\b[1-9]\d*\b", "3", example[1])
    counts = re.search(NO_SUM["count"], feature, re.IGNORECASE) or re.search(r"\d of \d", whole)
    return check["words"].lower().strip(" .:") != whole.lower().strip(" .:") or bool(re.search(r"\d", whole)) and (not counts or bool(re.search(r"\b(?:days?|weeks?|months?|hours?)\b", whole, re.IGNORECASE)))


def shown_words(words: str, when: str, feature: str) -> dict:
    """What the feature says itself counts more than the Manager's answer: words in quotes, and a limit."""
    if quoted := QUOTED.findall(feature):
        words = "".join(quoted[0]).strip()
    if limit := LIMIT.search(feature):
        return {"words": words, "when": "total" if TOGETHER.search(feature) else "entry", "limit": limit[1].replace(",", "")} | ({"stays": True} if WHILE.search(feature) else {})
    # A count such as "5 expenses" is 3 in a check, because it adds three entries.
    counted = re.sub(r"\b[1-9]\d*\b", "3", words)
    return {"words": counted, "when": when if counted == words and "3" not in words else "entries"}
