"""The Manager: turns an idea into a plan, then into steps. It can only write text, never touch files."""
import ast
import json
import re
from collections.abc import Callable

from .project import file_problem, safe_name

MOST_STEPS = 5
LONGEST_SCREEN = 40
ASKS = re.compile(r"\bmain\(|\binput\(|\basks?\b", re.IGNORECASE)  # Only a program asks a person questions. Functions get values.
ASKED_FOR = re.compile(r"\basks? (?:\w+ ){0,2}for ([^.]+)", re.IGNORECASE)
TYPED = re.compile(r"<([^<>]*)>")
ZERO = re.compile(r"\W*(\w[\w ]*): \$?0+(?:\.0+)?")
SCREEN = "This is how it looks on the screen. What a person types is between < and >."
SHORT_PROJECT = 6000  # Letters of code the Manager can read in full. Longer projects are shown as a list of functions.
BROKEN_VALUE = re.compile(r"""[{}"]|'\s*[\],:)]|[\[(,:]\s*'|^[\[(]\s*-?\d""")
AGENTS = {"new": "builder", "fix": "fixer", "change": "upgrader"}

PLAN_RULES = """You help beginners plan small Python programs that run in the terminal. Do not write any code.

Reply with a short plan in under 300 words, using exactly these three headings:

## Goal
One or two sentences.

## Features
A bullet list of 3 to 8 features.

## Done when
A bullet list of at least 3 checks that prove the program works.

Keep it small enough for a beginner to finish today. Use only what comes with Python: no websites, windows, or downloads. Never name a file after a part of Python, such as math.py."""

EXAMPLE = {"steps": [
    {
        "title": "Work out the pay", "kind": "new", "files": ["pay.py"],
        "goal": "Write total_pay(hours, rate). hours is a list of numbers, one for each day, and rate is dollars per hour. Return the pay rounded to 2 decimal places. An empty list returns 0.",
    },
    {
        "title": "Save and load the hours", "kind": "new", "files": ["storage.py"],
        "goal": "Write save_hours(name, hours), which saves a list of numbers to the file called name. Write load_hours(name), which returns the saved list, or an empty list if there is no such file.",
    },
    {
        "title": "Ask for hours and show the pay", "kind": "new", "files": ["main.py"],
        "goal": "Write main(). It loads the hours from hours.txt and asks for the rate. Then it asks the person to choose add, show, or quit, until they type quit. add asks for the hours of one day and saves them. show prints the pay for all the hours. If the person types something that is not a number, it says so and asks again.",
    },
]}
EXAMPLE_CALLS = {"calls": [{"call": "total_pay([8, 2], 10)", "gives": "100"}, {"call": "save_hours('test.txt', [8, 2]); load_hours('test.txt')", "gives": "[8, 2]"}, {"call": "load_hours('missing.txt')", "gives": "[]"}]}
EXAMPLE_SCREEN = {"screen": ["Dollars per hour: <10>", "add, show, or quit? <add>", "Hours: <8>", "Saved 8 hours.", "add, show, or quit? <show>", "You earned $80.00",
                             "add, show, or quit? <add>", "Hours: <2>", "Saved 2 hours.", "add, show, or quit? <show>", "You earned $100.00", "add, show, or quit? <quit>"]}
STEP_RULES = f"""You split a small Python project into steps for a coding assistant. Reply with JSON only.

Rules:
- Use 2 to 4 steps, smallest useful piece first. Each step builds on the ones before it. Use 1 step for a small change.
- Each step writes or changes one file. Name it in "files". List two files only if both must change together. Never name a file after a part of Python, such as math.py.
- First the functions that work things out. They get everything they need as values and return a value. They never ask questions, print, or remember anything.
- Only the last step makes the program people run, in one function called main(). It asks every question with input() and prints the answers. Do not write other functions that ask questions.
- "kind" is "new" for a file that does not exist yet, "change" to add to a file, or "fix" to repair a bug.
- "goal" says exactly what to write: every function name, what it takes, what it returns, and what happens in unusual cases.
- For a "fix", "goal" only says what goes wrong now and what must happen instead. Never say how to fix it, because a wrong idea is worse than none.

Example for a program that saves someone's hours and works out the pay:
{json.dumps(EXAMPLE)}"""
CALL_RULES = f"""You write the tests for one step of a small Python project. They are run for real, so they must be exactly right. Reply with JSON only.

Rules:
- "call" is Python code that gives one function its values, and "gives" is the one Python value it must return.
- Write 1 or 2 calls for each function, with an unusual case such as an empty list or zero.
- The calls run one after another. Nothing is saved before the first one, and saved files stay for the next ones. To test something that is saved, save it first in the same "call", with a semicolon before the call that loads it.
- Use small round numbers, such as 100 and 10, and work out every answer yourself. Never test anything random, or that depends on the date.

Example, for total_pay(hours, rate), save_hours(name, hours), and load_hours(name):
{json.dumps(EXAMPLE_CALLS)}"""
SCREEN_RULES = f"""You show what a small Python program looks like on the screen while someone uses it. Do not write code. Reply with JSON only: a list of the lines on the screen.

Rules:
- Put what the person types between < and >, right after the question it answers. Every other line is something the program prints.
- The program opens for the first time, with no saved files and nothing added yet.
- Show one full use, from opening it to closing it. Use every choice the program has, in an order that makes sense: add things before showing them, and show them again after every change. If it can give a warning, make that happen too.
- Use small round numbers, such as 100 and 10, and work out every answer from the lines above it. Write money with 2 decimals, such as $12.50. Never show data that nobody typed, anything random, or anything that depends on the date.

Example, for a program that asks for a rate, and then for add, show, or quit:
{json.dumps(EXAMPLE_SCREEN)}"""


def _object(**properties: dict) -> dict:
    return {"type": "object", "properties": properties, "required": list(properties)}


def _list(items: dict, **limits: int) -> dict:
    return {"type": "array", "items": items, **limits}


TEXT = {"type": "string"}
CALL_SHAPE = _object(calls=_list(_object(call=TEXT, gives=TEXT), minItems=1, maxItems=5))
SCREEN_SHAPE = _object(screen=_list(TEXT, minItems=1, maxItems=LONGEST_SCREEN))
STEP_SHAPE = _object(steps=_list(_object(
    title=TEXT, kind={"type": "string", "enum": list(AGENTS)}, files=_list(TEXT, minItems=1, maxItems=2), goal=TEXT,
), minItems=1, maxItems=MOST_STEPS))


def plan_problems(plan: str) -> list[str]:
    sections = {title.strip().lower(): body for title, body in re.findall(r"^#+ *([^\n]+)\n(.*?)(?=^#|\Z)", plan, re.MULTILINE | re.DOTALL)}
    problems = [f'The heading "{title}" is missing or empty.' for title in ("Goal", "Features", "Done when") if not sections.get(title.lower(), "").strip()]
    if "```" in plan:
        problems.append("A plan must not contain code.")
    return problems


def outline(files: dict[str, str]) -> str:
    """The functions and classes in each file, without their code, to keep prompts short."""
    parts = []
    for file, code in files.items():
        try:
            nodes = [node for node in ast.walk(ast.parse(code)) if isinstance(node, (ast.FunctionDef, ast.ClassDef))]
        except SyntaxError:
            nodes = []
        names = [f"class {node.name}" if isinstance(node, ast.ClassDef) else f"{node.name}({ast.unparse(node.args)})" for node in nodes]
        parts.append(f"{file}: {', '.join(names) or 'no functions'}")
    return "\n".join(parts)


def show(files: dict[str, str]) -> str:
    """The real code if the project is short, or a list of its functions if it is not."""
    if sum(map(len, files.values())) > SHORT_PROJECT:
        return outline(files)
    return "\n\n".join(f"FILE: {name}\n```python\n{text}```" for name, text in files.items())


def tidy_calls(calls: list[dict]) -> list[dict]:
    """Repair small slips in how checks are written."""
    checks = []
    for call in calls:
        parts, answers = call["call"].split(";"), call["gives"].split(";")
        # Two tests written as one, such as: add(1, 1); add(2, 2) gives 2; 4
        glued = len(parts) == len(answers) and not is_value(call["gives"])
        pairs = zip(parts, answers) if glued else [(call["call"], call["gives"])]
        checks += [{"call": part.strip(), "gives": literal(answer)} for part, answer in pairs]
    # An empty function gives None too, so a check for None only means something next to one with a real answer.
    # If it isn't kept, it may still save what the next check looks at.
    real, kept, first = {tested(check) for check in checks if check["gives"] != "None"}, [], ""
    for check in checks:
        if tested(check) in real:
            kept.append(check | {"call": first + check["call"]})
            first = ""
        else:
            first += f"{check['call']}; "
    return kept


def tidy_screen(screen: list[str]) -> list[str]:
    """The lines of a sample screen, without the command that opens the program."""
    lines = "\n".join(screen).replace("\\n", "\n").splitlines()
    return [line.rstrip() for line in lines if line.strip() and not re.search(r"\b(python3?|py) \w+\.py\b", line)]


def without_made_up(screen: list[str], about: str) -> list[str]:
    """Take out lines such as "Travel: $0.00" when nobody typed or asked for travel. Small models add them to fill a list."""
    known = " ".join([about, *(part for line in screen for part in TYPED.findall(line))]).lower()
    return [line for line in screen if not (zero := ZERO.fullmatch(line)) or zero[1].lower() in known]


def not_typed(screen: list[str], goal: str) -> list[str]:
    """Find answers shown as if the program prints them, such as "Bill: $50" right after "Name: <Sam>". No program could pass that."""
    asked = {re.sub(r"^((the|a|an|their|your) )+", "", item.strip().lower()) for part in ASKED_FOR.findall(goal) for item in re.split(r",? and |,", part)}
    typed = "\n".join(line.lower() for line in screen if TYPED.search(line))
    found, asking = [], True
    for line in screen:
        label, _, answer = (part.strip() for part in line.partition(":"))
        if asking and answer and not TYPED.search(line) and label.lower() in asked and label.lower() not in typed:
            found.append(f'The person types the answer to "{label}", so show it as "{label}: <{answer.strip("$%")}>".')
        else:
            asking = bool(TYPED.search(line))
    return found


def screen_checks(screen: list[str]) -> list[dict]:
    """Type what is between < and >, and look for every other line. Remember what was typed before it, to say where it belongs."""
    typed, printed = [], {}
    for line in screen:
        if parts := TYPED.findall(line):
            typed += [part.strip() for part in parts]
        elif re.search(r"\w", line):
            printed.setdefault(line.strip(), typed[-1] if typed else "")
    return [{"typed": typed, "prints": line, "after": after} for line, after in printed.items()]


def tested(check: dict) -> str:
    """The function whose answer a check looks at."""
    return check["call"].split(";")[-1].split("(")[0].strip()


def is_value(text: str) -> bool:
    try:
        ast.literal_eval(text.strip())
    except (ValueError, SyntaxError):
        return False
    return True


def literal(text: str) -> str:
    """Put quotes around plain words. Anything that looks like a broken list or value is left for the Manager to correct."""
    text = {"true": "True", "false": "False", "null": "None"}.get(text.strip(), text.strip())
    return text if is_value(text) or BROKEN_VALUE.search(text) else repr(text)


def check_problem(check: dict) -> str | None:
    """Say why a check can't be used, or None if it is fine."""
    if "prints" in check:
        if not check["prints"] or "\n" in check["prints"] or "\\n" in check["prints"]:
            return '"prints" must be a short part of one line, such as the final answer.'
        if code := next((line for line in check["typed"] if re.fullmatch(r"\w+\(.*\)", line)), None):
            return f"A person never types code such as {code}. Show the words and numbers they type."
        return None
    try:
        code = ast.parse(check["call"])
        calls = [node for node in ast.walk(code) if isinstance(node, ast.Call)] if isinstance(code.body[-1], ast.Expr) else []
    except (SyntaxError, IndexError):
        calls = []
    if not calls:
        return f"{check['call']} is not a Python call, such as add(2, 3)."
    if tested(check) == "print":
        return f"{check['call']} gives nothing back, because print only shows something. Call the function itself."
    if not any(call.args or call.keywords for call in calls):
        return f"{check['call']} gives the function no values. Check a function that takes values, and ask questions only in main()."
    if not is_value(check["gives"]):
        return f"{check['call']} can't give {check['gives']}, because that is not a Python value. Write text in quotes, such as 'done', and a list like [1, 2]."
    return None


def check_problems(checks: list[dict]) -> list[str]:
    """Say what is wrong with a step's checks. An empty list means they can be used."""
    if not checks:
        return ["It has no checks, so nobody could tell whether it works."]
    problems, answers = [problem for check in checks if (problem := check_problem(check))], {}
    for check in checks:
        if "call" in check and answers.setdefault(check["call"], check["gives"]) != check["gives"]:
            problems.append(f"{check['call']} can't give both {answers[check['call']]} and {check['gives']}. Save or change something first, in the same call.")
    return problems


def step_problems(steps: list[dict], checks: bool = True) -> list[str]:
    """Check a list of steps with plain code. Every step needs an agent, a goal, and a way to test it."""
    problems = []
    if not 1 <= len(steps) <= MOST_STEPS:
        problems.append(f"Use 1 to {MOST_STEPS} steps, not {len(steps)}.")
    for number, step in enumerate(steps, start=1):
        where = f"Step {number}"
        if not step["title"] or not step["goal"]:
            problems.append(f"{where} needs a title and a goal.")
        if step["agent"] not in AGENTS.values():
            problems.append(f"{where} has no agent who can do it.")
        problems += [f"{where}: {problem}" for name in step["files"] if (problem := file_problem(name))]
        if not step["files"]:
            problems.append(f"{where} does not say which file to write.")
        if checks:
            problems += [f"{where}: {problem}" for problem in check_problems(step["checks"])]
    return problems


def usable(checks: list[dict]) -> list[dict]:
    """Leave out checks that can't be used, and any that contradict one before them."""
    kept, answers = [], {}
    for check in checks:
        if not check_problem(check) and ("prints" in check or answers.setdefault(check["call"], check["gives"]) == check["gives"]):
            kept.append(check)
    return kept


def assign(steps: list[dict], existing: set[str]) -> list[dict]:
    """Plain code picks the agent: only the Builder starts files, and nobody else is sent to a file that isn't there."""
    known, assigned = set(existing), []
    for step in steps:
        fresh = not known & set(step["files"])
        agent = "builder" if fresh else "upgrader" if step["agent"] == "builder" else step["agent"]
        assigned.append({**step, "agent": agent})
        known.update(step["files"])
    return assigned


def draft_steps(ask: Callable, request: str, files: dict[str, str], seed: int = 1, change: str = "", screens: dict[str, list[str]] = {}, fails: Callable | None = None) -> tuple[list[dict], list[str]]:
    """Ask for steps, let the model correct itself once, and return them with any problems that are left.

    For a change to a project that works, screens holds what its programs show now, by file name, and fails says whether any of some checks fail now.
    """
    if files:
        request += f"\n\nThe project already has these files:\n{show(files)}"
    messages = [{"role": "system", "content": STEP_RULES}, {"role": "user", "content": request}]
    steps, problems = [], ["The Manager's reply was cut off or unreadable."]
    for number in (seed, seed + 1):
        reply = ask(messages, seed=number, schema=STEP_SHAPE)
        try:
            safe = re.sub(r"\b\w+\.py\b", lambda name: name[0] if name[0] in files else safe_name(name[0]), reply.text)
            steps = [{"title": step["title"].strip(), "agent": AGENTS[step["kind"]], "files": step["files"], "goal": step["goal"].strip(), "checks": []} for step in json.loads(safe)["steps"]]
            steps = assign(join(steps, screens), set(files))
            problems = step_problems(steps, checks=False)
        except (json.JSONDecodeError, KeyError):
            pass
        if not problems:
            # Small models get checks right more often when they write them for one step at a time.
            for place, step in enumerate(steps):
                last = {"screen": next(screens[name] for name in step["files"] if name in screens)} if changes_program(step, screens) else {}
                step = with_checks(ask, step, steps[:place], files, seed, last, change, fails)
                steps[place] = add_words(step, change) if change else step
            if fails:
                # A step that works already changes nothing, and one without checks can't be proved.
                steps = [step for step in steps if step["checks"] and fails(step["files"], step["checks"])] or steps
            return steps, step_problems(steps)
        messages += [{"role": "assistant", "content": reply.text}, {"role": "user", "content": "Correct these problems and send all the steps again:\n- " + "\n- ".join(problems)}]
    return steps, problems


def changes_program(step: dict, screens: dict[str, list[str]]) -> bool:
    """Whether a step changes what a finished program shows. A goal that names no function at all is about the program too."""
    return any(name in screens for name in step["files"]) and bool(ASKS.search(step["goal"]) or not re.search(r"\w\(", step["goal"]))


def join(steps: list[dict], screens: dict[str, list[str]]) -> list[dict]:
    """Put steps together if they change the same program, so it gets one sample screen."""
    joined = []
    for step in steps:
        if joined and joined[-1]["files"] == step["files"] and changes_program(joined[-1], screens) and changes_program(step, screens):
            joined[-1]["goal"] += f" {step['goal']}"
        else:
            joined.append(step)
    return joined


def edit(last: dict, change: str) -> list[dict]:
    """Ask for a change to a screen or to calls. Without them in view, a small model starts over and loses the parts that were right."""
    return [{"role": "assistant", "content": json.dumps(last)}, {"role": "user", "content": f"Change this, keep every other line the same, and send everything again: {change}"}]


def with_checks(ask: Callable, step: dict, before: list[dict], files: dict[str, str], seed: int, last: dict = {}, change: str = "", fails: Callable | None = None) -> dict:
    """Add checks to a step. The step that makes the program gets a sample screen, and the others get calls.

    last is a screen or calls to change, instead of writing new ones. With fails, at least one check has to fail now.
    """
    program = "screen" in last or bool(ASKS.search(step["goal"]))
    about = step["goal"]
    if program and before:
        about += "\n\nIt uses these parts, which are finished:\n" + "\n".join(f"- {first_part(other['goal'])}" for other in before)
    if code := show({name: files[name] for name in step["files"] if name in files}):
        about += f"\n\nThe code now:\n{code}"
    messages = [{"role": "system", "content": SCREEN_RULES if program else CALL_RULES}, {"role": "user", "content": about}, *(edit(last, change) if last else [])]
    best, sample, score = [], [], (False, 0)
    for number in range(seed, seed + 3):
        reply = ask(messages, seed=number, schema=SCREEN_SHAPE if program else CALL_SHAPE)
        if reply.cut_off:
            continue
        screen = without_made_up(tidy_screen(json.loads(reply.text)["screen"]), about) if program else []
        checks = screen_checks(screen) if program else tidy_calls(json.loads(reply.text)["calls"])
        found = made_up(checks, about)
        problems = check_problems(checks) + not_typed(screen, step["goal"]) + [f"{check['call']} can't give {word!r}, because nothing before it says {word!r}. Save it first, in the same call." for check, word in found]
        good = usable([check for check in checks if check not in [wrong for wrong, _ in found]])
        new = bool(good) and (not fails or fails(step["files"], good))
        if good and not new:
            problems.append(f"All of this works already, so it can't show that this was fixed or added: {change}. Use exactly the case the person describes.")
        if (new, len(good)) > score or not problems:
            best, sample, score = good, screen, (new, len(good))
        if not problems:
            break
        messages += [{"role": "assistant", "content": reply.text}, {"role": "user", "content": "Correct these problems and send everything again:\n- " + "\n- ".join(dict.fromkeys(problems))}]
    return step | {"checks": best, "goal": "\n".join([step["goal"], "", SCREEN, *sample]) if sample else step["goal"]}


def made_up(checks: list[dict], about: str) -> list[tuple[dict, str]]:
    """Find answers with data that comes from nowhere, such as a saved expense that no check has saved."""
    known, found = about.lower(), []
    for check in checks:
        if "call" not in check or not is_value(check["gives"]):
            continue
        known += check["call"].lower()
        if isinstance(ast.literal_eval(check["gives"]), (list, tuple, set, dict)):
            words = [word for node in ast.walk(ast.parse(check["gives"])) if isinstance(node, ast.Constant) and isinstance(node.value, str) for word in re.findall(r"[^\W\d_]{3,}", node.value)]
            found += [(check, word) for word in words if word.lower() not in known][:1]
    return found


def first_part(goal: str) -> str:
    """A goal without the sample screen and the player's changes."""
    return goal.partition("\n\n")[0]


def change_step(ask: Callable, steps: list[dict], number: int, change: str, files: dict[str, str], seed: int = 1) -> list[dict]:
    """Add what the player says to one step, and change its checks to match. The other steps stay as they are."""
    before, step, after = steps[:number - 1], steps[number - 1], steps[number:]
    goal, _, sample = step["goal"].partition(f"\n\n{SCREEN}\n")
    last = {"screen": sample.split("\n")} if sample else {"calls": [check for check in step["checks"] if "call" in check]}
    changed = with_checks(ask, step | {"goal": goal}, before, files, seed, last, change)
    return [*before, add_words(changed, change), *after]


def add_words(step: dict, change: str) -> dict:
    """Keep the player's own words next to the goal, because the Manager can get them wrong."""
    goal, *screen = step["goal"].partition(f"\n\n{SCREEN}")
    return step | {"goal": f"{goal}\n\nThe person this is for also said: {change}{''.join(screen)}"}


def draft_checks(ask: Callable, problem: str, files: dict[str, str], program: bool, seed: int = 1, screen: list[str] = []) -> list[dict]:
    """Turn a problem the player noticed into checks that show how it must work. Any that can't be used are left out.

    For a program, screen holds what it shows now.
    """
    request = f"Someone tried this and found a problem: {problem}\n\nShow how it must work once that is fixed. Keep everything else the way the code does it now.\n\nThe code now, which is wrong:\n{show(files)}"
    messages = [{"role": "system", "content": SCREEN_RULES if program else CALL_RULES}, {"role": "user", "content": request}, *(edit({"screen": screen}, problem) if screen else [])]
    reply = ask(messages, seed=seed, schema=SCREEN_SHAPE if program else CALL_SHAPE)
    if reply.cut_off:
        return []
    answer = json.loads(reply.text)
    return usable(screen_checks(tidy_screen(answer["screen"])) if program else tidy_calls(answer["calls"]))
