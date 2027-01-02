"""Which step can be next, and which ones belong together. This lets the team go on when one step is stuck, or when the player is away."""
import re

OPEN = ("waiting", "needs you", "stopped")
MOST_ALONE = 10  # Steps that the team may do before the player looks. More would build on things nobody has seen.
MOST_TOGETHER = 4  # Features in one part of a big plan. Each can take more than one step.
ITEM = re.compile(r"\s*(?:[-*\u2022]|\d+[.)])\s+(.+)")
FEATURES = re.compile(r"^(#+ *features\b[^\n]*\n)(.*?)(?=^#|\Z)", re.MULTILINE | re.DOTALL | re.IGNORECASE)
# What has to be in the plan letter by letter: numbers, words in quotes, and names, which have a capital letter in the middle of a sentence.
EXACT = re.compile(r"(?P<number>(?<![\w.])\d+(?:[.,]\d+)*(?!\w))|[\"\u201c](?P<quoted>[^\"\u201c\u201d\n]+)[\"\u201d]|(?<=[a-z,;:] )(?P<name>(?!I\b)[A-Z]\w*)")
AWAY = re.compile(r"\b(?:remov\w*|delet\w*|drop|without|no|not|don't|instead|leave out|forget|skip|take \w+ (?:out|away))\b", re.IGNORECASE)


def features(plan: str) -> list[str]:
    """The bullets under the plan's heading for features."""
    section = FEATURES.search(plan)
    found = [line.replace("**", "").strip() for line in re.findall(r"^\s*(?:[-*]|\d+\.)\s+(.+)$", section[2] if section else "", re.MULTILINE)]
    return [line for line in found if line.lower().strip(".") != "nothing new"]


def listed(idea: str) -> list[str]:
    """The things in an idea that is written as a list, word for word. Whatever stands below the list is one more thing."""
    found = []
    for line in idea.splitlines():
        text = line.replace("**", "").strip()
        if item := ITEM.fullmatch(line.replace("**", "")):
            found.append(item[1].strip())
        elif found and text and (line[0].isspace() or text[0].islower()):
            found[-1] += f" {text}"
        elif found and len(text.split()) > 3 and not text.endswith(":"):
            found.append(text)
    return found if len(ITEM.findall(idea)) > 1 else []


def with_features(plan: str, wishes: list[str]) -> str:
    """The plan with exactly these features. A small model that writes a long list again leaves some of it out."""
    return FEATURES.sub(lambda section: f"{section[1]}{''.join(f'- {wish}' + chr(10) for wish in wishes)}\n", plan, count=1)


def lost(talk: list[dict]) -> list[str]:
    """What the person said and the last plan doesn't say: every sentence with a number or a name that isn't in the plan. Plain code can't tell more."""
    *before, asked, plan = [message["content"] for message in talk]
    said = [asked] if not before else [*features(before[-1]), *([] if AWAY.search(asked) else [asked])]
    plain = plan.replace(",", "")
    sentences = [sentence.strip() for text in said for sentence in re.split(r"(?<=[.!?])\s+|\n", text)]
    return [ITEM.sub(r"\1", sentence) for sentence in sentences if any(
        not re.search(rf"(?<![\w.]){re.escape(''.join(filter(None, exact.groups())).replace(',', ''))}(?!\w)", plain) for exact in EXACT.finditer(sentence))]


def parts(plan: str) -> list[list[str]]:
    """A big plan in parts of about the same size, in the order of the plan. A small one stays in one piece."""
    found = features(plan)
    count = -(-len(found) // MOST_TOGETHER)
    return [found[len(found) * number // count:len(found) * (number + 1) // count] for number in range(count)] if count > 1 else []


def brings(step: dict) -> set[str]:
    """The names that a step adds to a page: fields, choices, buttons, parts, and words."""
    names = []
    for check in step["checks"]:
        new = check.get("new", {})
        names += [new.get("name"), *new.get("choices", []), *(check.get(part) for part in ("choice", "button", "item", "part", "words"))]
        names += check.get("names", [])
    return {name.lower() for name in names if isinstance(name, str) and len(name) > 2}


def needs(step: dict, before: list[dict]) -> list[int]:
    """The steps before this one that it needs: those that add something it talks about. Plain code decides, and a wrong guess costs only time."""
    about = f"{step['title']} {step['goal']}".lower()
    return [other["id"] for other in before if any(re.search(rf"(?<!\w){re.escape(name)}(?!\w)", about) for name in brings(other))]


def unfinished(task: dict, tasks: list[dict]) -> list[dict]:
    """The steps that this one needs and that are not accepted yet. In the terminal, every step needs all the ones before it."""
    return [other for other in tasks if other["state"] in OPEN and (other["place"] < task["place"] if task["needs"] is None else other["id"] in task["needs"])]


def needing(number: int, tasks: list[dict]) -> list[dict]:
    """The open steps that need this one, also through others."""
    found = {number}
    for _ in tasks:
        found |= {task["id"] for task in tasks if found & set(task["needs"] or ())}
    return [task for task in tasks if task["id"] in found - {number} and task["state"] in OPEN]


def next_step(tasks: list[dict], alone: bool) -> dict | None:
    """The step to look at next. It is waiting if the team can do it, and otherwise the player has to decide something first."""
    opened = [task for task in tasks if task["state"] in OPEN]
    if not alone and (ready := [task for task in opened if task["state"] == "needs you"]):
        return ready[0]
    for task in opened:
        if task["state"] == "waiting" and not [other for other in unfinished(task, tasks) if not (alone and proven(other))]:
            return task
    return next((task for state in ("needs you", "stopped", "waiting") for task in opened if task["state"] == state), None)


def proven(task: dict) -> bool:
    """Whether later steps can be built on a step that the player hasn't seen: its checks failed before, and pass now."""
    return task["state"] == "needs you" and bool(task["result"]) and task["report"]["verdict"] == "passed"
