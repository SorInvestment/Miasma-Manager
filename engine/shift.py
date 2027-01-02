"""Which step can be next, and which ones belong together. This lets the team go on when one step is stuck, or when the player is away."""
import re

OPEN = ("waiting", "needs you", "stopped")
MOST_ALONE = 10  # Steps that the team may do before the player looks. More would build on things nobody has seen.
MOST_TOGETHER = 4  # Features in one part of a big plan. Each can take more than one step.


def features(plan: str) -> list[str]:
    """The bullets under the plan's heading for features."""
    section = re.search(r"^#+ *features\b[^\n]*\n(.*?)(?=^#|\Z)", plan, re.MULTILINE | re.DOTALL | re.IGNORECASE)
    found = [line.replace("**", "").strip() for line in re.findall(r"^\s*(?:[-*]|\d+\.)\s+(.+)$", section[1] if section else "", re.MULTILINE)]
    return [line for line in found if line.lower().strip(".") != "nothing new"]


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
