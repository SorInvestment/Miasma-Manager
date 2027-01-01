"""The Manager: turns an idea into a plan, then into steps. It can only write text, never touch files."""
import ast
import builtins
import json
import re
from collections.abc import Callable

from .project import PART_OF_PYTHON, Refused, file_problem, safe_name

MOST_STEPS = 5
LONGEST_SCREEN = 40
ASKS = re.compile(r"\bmain\(|\binput\(|\basks?\b", re.IGNORECASE)  # Only a program asks a person questions. Functions get values.
ASKED_FOR = re.compile(r"\basks? (?:\w+ ){0,2}for ([^.]+)", re.IGNORECASE)
TYPED = re.compile(r"<([^<>]*)>")
LUCK = re.compile(r"random|shuffl|\bdice\b", re.IGNORECASE)
TODAY = re.compile(r"\btoday|\bcurrent (?:date|day|month|time|year)\b", re.IGNORECASE)
PICKS = re.compile(r"\s*[(\[]\s*(?:the )?computer picks:? (.+?)\.?\s*[)\]]\.?\s*", re.IGNORECASE)
CLOSES = re.compile(r"|\d|q|n|no|x|quit|exit|stop|end|done|finish|close|leave|bye", re.IGNORECASE)
NUMBER = re.compile(r"\d+(?:\.\d+)?")
ZERO = re.compile(r"\W*(\w[\w ]*): \$?0+(?:\.0+)?")
SCREEN = "This is how it looks on the screen. What a person types is between < and >."
SHORT_PROJECT = 6000  # Letters of code the Manager can read in full. Longer projects are shown as a list of functions.
BROKEN_VALUE = re.compile(r"""[{}"]|'\s*[\],:)]|[\[(,:]\s*'|^[\[(]\s*-?\d""")
AGENTS = {"new": "builder", "fix": "fixer", "change": "upgrader"}
LANGUAGES = {"py": "python", "html": "html", "css": "css", "js": "javascript"}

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
EXAMPLE_LUCK = {"screen": ["(The computer picks 2.)", "Which cup, 1 to 3? <1>", "Not there. Try again.", "Which cup, 1 to 3? <3>", "Not there. Try again.", "Which cup, 1 to 3? <2>", "You found it in 3 tries!"]}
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


def call_rules(luck: bool) -> str:
    random = "This step picks something at random, so test only what is always true, such as 1 <= roll() <= 6, which gives True, or len(make_code(8)), which gives 8. Never test anything" if luck else "Never test anything random, or"
    return f"""You write the tests for one step of a small Python project. They are run for real, so they must be exactly right. Reply with JSON only.

Rules:
- "call" is Python code that gives one function its values, and "gives" is the one Python value it must return.
- Write 1 or 2 calls for each function, with an unusual case such as an empty list or zero.
- The calls run one after another. Nothing is saved before the first one, and saved files stay for the next ones. To test something that is saved, save it first in the same "call", with a semicolon before the call that loads it.
- Use small round numbers, such as 100 and 10, and work out every answer yourself. {random} that depends on the date.

Example, for total_pay(hours, rate), save_hours(name, hours), and load_hours(name):
{json.dumps(EXAMPLE_CALLS)}"""


def screen_rules(luck: bool) -> str:
    enter, random, picks, program, example = " If they only press Enter, write <>.", ", anything random", "", "a program that asks for a rate, and then for add, show, or quit", EXAMPLE_SCREEN
    if luck:
        enter, random, program, example = "", "", "a game that hides a coin under one of 3 cups", EXAMPLE_LUCK
        picks = "\n- This program picks something at random. Decide what it picks this time, and write that on a line of its own at that moment, such as: (The computer picks 2.) The person never sees that line. Everything after it has to fit what was picked. Keep it short: 3 or 4 rounds are enough."
    return f"""You show what a small Python program looks like on the screen while someone uses it. Do not write code. Reply with JSON only: a list of the lines on the screen.

Rules:
- Put what the person types between < and >, right after the question it answers.{enter} Every other line is something the program prints.
- The program opens for the first time, with no saved files and nothing added yet.
- Show one full use, from opening it to closing it. Use every choice the program has, in an order that makes sense: add things before showing them, and show them again after every change. If it can give a warning, make that happen too.
- Use small round numbers, such as 100 and 10, and work out every answer from the lines above it. Write money with 2 decimals, such as $12.50. Never show data that nobody typed{random}, or anything that depends on the date.{picks}

Example, for {program}:
{json.dumps(example)}"""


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
    return "\n\n".join(fenced(name, text) for name, text in files.items())


def fenced(name: str, code: str) -> str:
    return f"FILE: {name}\n```{LANGUAGES[name.rpartition('.')[2]]}\n{code}```"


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
    lines = [f"(The computer picks {pick[1]}.)" if (pick := PICKS.fullmatch(line)) else line.rstrip() for line in lines]
    return [line for line in lines if line.strip() and not re.search(r"\b(python3?|py) \w+\.py\b", line)]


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


def questions(screen: list[str]) -> list[str]:
    return [line.partition("<")[0].strip() for line in screen if TYPED.search(line)]


def not_asked(screen: list[str], last: list[str], change: str) -> list[str]:
    """Find a sample without the question that a change is about. Small models then show an answer that nobody typed, such as a name."""
    if not last or not re.search(r"(?<!\bI )\bask\b", change, re.IGNORECASE) or re.search(r"\bnot\b|n't\b|\bnever\b|\bstop\b|\bwithout\b", change, re.IGNORECASE):
        return []
    before, now = questions(last), questions(screen)
    if set(now) - set(before) or len(now) > len(before):
        return []
    return ["This screen asks only the same questions as before. Show the new question that the person wants, with an answer between < and >, before that answer is used."]


def copied(screen: list[str], about: str) -> list[str]:
    """Find questions taken from the example in the rules. Small models do that when a program asks the same thing again and again."""
    found = {ask for ask in questions(EXAMPLE_SCREEN["screen"] + EXAMPLE_LUCK["screen"]) for line in screen if TYPED.search(line) and line.startswith(ask) and ask.strip(":? ").lower() not in about.lower()}
    return [f'"{ask}" is from the example. Show the question that this program asks.' for ask in sorted(found)]


def left_to_luck(screen: list[str], about: str) -> list[str]:
    """Find a sample that doesn't say what the computer picks. Nobody could know what the program prints then."""
    if not screen or not LUCK.search(about) or any(map(PICKS.fullmatch, screen)):
        return []
    return ["This program picks something at random. Say what it picks this time, on a line of its own at that moment, such as: (The computer picks 2.)"]


def left_empty(screen: list[str]) -> list[str]:
    """Find questions in a game that nobody answers. Small models leave a guess open, because they don't want to give it away."""
    if not any("<>" in line and not re.search(r"\bpress|\benter to\b", line, re.IGNORECASE) for line in screen):
        return []
    return ["Nobody types anything between < and >. Show a real answer every time, such as <25>, and make the lines after it fit."]


def by_luck(checks: list[dict], goal: str) -> list[tuple[dict, str]]:
    """Find answers that only luck could give, such as roll(6) gives 4."""
    random = {part.partition("(")[0] for part in re.split(r"(?<![\w.])(?=\w+\()", goal) if LUCK.search(part)}
    found = []
    for check in checks:
        last = None if check_problem(check) else ast.parse(check["call"]).body[-1].value
        if isinstance(last, ast.Call) and getattr(last.func, "id", "") in random and ast.literal_eval(check["gives"]):
            found.append((check, f"{check['call']} gives something else every time. Check only what is always true, such as how long it is."))
    return found


def unfinished(screen: list[str]) -> list[str]:
    """Find a sample that stops right after an answer, before it shows what the program does with it."""
    typed = TYPED.findall(screen[-1]) if screen else []
    if not typed or CLOSES.fullmatch(typed[-1].strip()):
        return []
    return [f"The screen stops right after someone types {typed[-1]}. Show everything the program prints then, and go on until the program closes."]


def open_ended(step: dict) -> bool:
    """Whether a step makes a program that is different every time. Its sample is only an example, and the player judges the real screen."""
    return any(check.get("prints") == "" for check in step["checks"])


def screen_checks(screen: list[str], differs: bool = False) -> list[dict]:
    """Type what is between < and >, and look for every other line. Remember what was typed before it, to say where it belongs.

    If the program is different every time, it only has to work when someone types that. Nobody can know what it prints.
    """
    typed, printed, picks = [], {}, []
    for line in screen:
        if pick := PICKS.fullmatch(line):
            # A pick can be a comma itself. Two dots are what is left of "...", when the computer picks more than fits on the line.
            picks += [re.sub(r"^(['\"])(.+)\1$", r"\2", part.strip()) for part in re.split(r", |,(?=[^\s,])", pick[1]) if part != ".."]
        elif parts := TYPED.findall(line):
            typed += [part.strip() for part in parts]
        elif re.search(r"\w", line):
            printed.setdefault(line.strip(), typed[-1] if typed else "")
    if differs:
        return [{"typed": typed, "prints": "", "picks": picks}]
    return [{"typed": typed, "prints": line, "after": after, **({"picks": picks} if picks else {})} for line, after in printed.items()]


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
    """Put quotes around plain words, and turn JSON into Python. Anything that looks like a broken list or value is left for the Manager to correct."""
    text = text.strip()
    if not is_value(text):
        try:
            return repr(json.loads(text))
        except json.JSONDecodeError:
            pass
    return text if is_value(text) or BROKEN_VALUE.search(text) else repr(text)


def check_problem(check: dict) -> str | None:
    """Say why a check can't be used, or None if it is fine."""
    if "kind" in check:  # Plain code made it.
        return None
    if "prints" in check:
        if code := next((line for line in check["typed"] if re.fullmatch(r"\w+\(.*\)", line)), None):
            return f"A person never types code such as {code}. Show the words and numbers they type."
        if not (check["prints"] or "picks" in check) or "\n" in check["prints"] or "\\n" in check["prints"]:
            return '"prints" must be a short part of one line, such as the final answer.'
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
    if not any((call.args or call.keywords) and getattr(call.func, "id", "") != "print" for call in calls) and not isinstance(code.body[-1].value, ast.Compare):
        return f"{check['call']} gives the function no values. Check a function that takes values, and ask questions only in main()."
    names = [node for node in ast.walk(code) if isinstance(node, ast.Name)]
    known = {node.id for node in names if isinstance(node.ctx, ast.Store)} | {name.name for node in ast.walk(code) if isinstance(node, ast.Import) for name in node.names if name.name in PART_OF_PYTHON}
    if not {node.id for node in names} - known - vars(builtins).keys():
        return f"{check['call']} never uses this project, so it proves nothing. Call a function from the goal."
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


def step_problems(steps: list[dict], checks: bool = True, page: bool = False) -> list[str]:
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
        problems += [f"{where}: {problem}" for name in step["files"] if (problem := file_problem(name, page))]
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


def draft_steps(ask: Callable, request: str, files: dict[str, str], seed: int = 1, change: str = "", screens: dict[str, list[str]] = {}, fails: Callable | None = None, shows: Callable | None = None, say: Callable = lambda text: None) -> tuple[list[dict], list[str]]:
    """Ask for steps, let the model correct itself once, and return them with any problems that are left.

    For a change to a project that works, screens holds what its programs show now, by file name.
    fails says whether any of some checks fail now, and shows gives the screen that a program shows now for one of them.
    say hears how far it is.
    """
    plan = "" if files else request
    if LUCK.search(plan):
        say("Making an example of what the program shows.")
        step = with_checks(ask, whole(request), [], {}, seed)
        return [step], step_problems([step])
    if files:
        request += f"\n\nThe project already has these files:\n{show(files)}"
    messages = [{"role": "system", "content": STEP_RULES}, {"role": "user", "content": request}]
    steps, problems = [], ["The Manager's reply was cut off or unreadable."]
    for number in (seed, seed + 1):
        reply = ask(messages, seed=number, schema=STEP_SHAPE)
        try:
            safe = re.sub(r"\b\w+\.py\b", lambda name: name[0] if name[0] in files else safe_name(name[0]), reply.text)
            answer = [{"title": step["title"].strip(), "agent": AGENTS[step["kind"]], "files": step["files"], "goal": step["goal"].strip(), "checks": []} for step in json.loads(safe)["steps"]]
            # Only using the program can test a function that asks questions. If it is different every time, nobody could check half of it.
            answer = assign(join(answer, screens, files) if files else fold(answer, lambda step: ASKS.search(step["goal"]) and (TODAY.search(plan) or "main(" not in step["goal"])), set(files))
            found = step_problems(answer, checks=False)
        except (json.JSONDecodeError, KeyError):
            answer, found = steps, problems
        if problems or not found:  # Steps that can be used are never replaced by some that can't.
            steps, problems = answer, found
        missing = forgotten(request, steps) if number == seed and not problems and not files else []
        if not problems and not missing:
            break
        messages += [{"role": "assistant", "content": reply.text}, {"role": "user", "content": "Correct these problems and send all the steps again:\n- " + "\n- ".join(problems + missing)}]
    if problems:
        return steps, problems
    # Small models get checks right more often when they write them for one step at a time.
    for place, step in enumerate(steps):
        say(f"Working out how to test step {place + 1} of {len(steps)}: {step['title']}")
        last = {"screen": next(screens[name] for name in step["files"] if name in screens)} if changes_program(step, screens, files) else {}
        step = with_checks(ask, step, steps[:place], files, seed, last, change, fails, shows, plan)
        steps[place] = add_words(step, change) if change else step
    if not files:
        steps = assign(fold(steps, lambda step: not step["checks"]), set())
    if fails:
        # A step that works already changes nothing, and one without checks can't be proved.
        steps = [step for step in steps if step["checks"] and fails(step["files"], step["checks"])] or steps
    return steps, step_problems(steps)


def forgotten(plan: str, steps: list[dict]) -> list[str]:
    """Find lines of the plan with a number that no step mentions. Whoever does the step never sees the plan, and would make one up."""
    known = set(NUMBER.findall(" ".join(step["goal"] for step in steps)))
    lines = [re.sub(r"^\W*(\d+[.)] )?", "", line) for line in plan.splitlines()]
    return [f'No step says this: "{line}". Copy it into the goal of the step that needs it.' for line in lines if set(NUMBER.findall(line)) - known]


def talking(files: dict[str, str]) -> set[str]:
    """The functions that ask or show something, even if they call another one to do it. Only using the program can test them."""
    calls = {}
    for code in files.values():
        try:
            functions = [node for node in ast.walk(ast.parse(code)) if isinstance(node, ast.FunctionDef)]
        except SyntaxError:
            continue
        calls |= {function.name: {getattr(node.func, "id", "") for node in ast.walk(function) if isinstance(node, ast.Call)} for function in functions}
    found = {"print", "input"}
    while more := {name for name, used in calls.items() if used & found} - found:
        found |= more
    return found & calls.keys()


def changes_program(step: dict, screens: dict[str, list[str]], files: dict[str, str]) -> bool:
    """Whether a step changes what a finished program shows. A goal that names none of its functions is about the program too."""
    named = set(re.findall(r"(\w+)\(", step["goal"])) - vars(builtins).keys()
    return any(name in screens for name in step["files"]) and bool(ASKS.search(step["goal"]) or not named or named & talking(files))


def join(steps: list[dict], screens: dict[str, list[str]], files: dict[str, str]) -> list[dict]:
    """Put steps together if they change the same program, so it gets one sample screen."""
    joined = []
    for step in steps:
        if joined and joined[-1]["files"] == step["files"] and changes_program(joined[-1], screens, files) and changes_program(step, screens, files):
            joined[-1]["goal"] += f" {step['goal']}"
        else:
            joined.append(step)
    return joined


def whole(request: str) -> dict:
    """One step for a program that depends on luck. Small models can write a game, but they get its rules wrong in checks for its parts."""
    file = re.search(r"\b\w+\.py\b", request)
    goal = f"Write main() and everything it needs, so that this whole plan works.\n\n{request}"
    return {"title": "Write the whole program", "agent": "builder", "files": [safe_name(file[0]) if file else "main.py"], "goal": goal, "checks": []}


def fold(steps: list[dict], alone: Callable) -> list[dict]:
    """Put steps that nobody can test alone into the next one that makes the program. Its sample shows whether they work."""
    folded = []
    for step in reversed(steps):
        program = next((later for later in folded if ASKS.search(later["goal"])), None)
        files = list(dict.fromkeys([*step["files"], *(program["files"] if program else [])]))
        if program and alone(step) and len(files) <= 2:
            program |= {"goal": f"{step['goal'].partition(SCREEN)[0].strip()} {program['goal']}", "files": files}
        else:
            folded.insert(0, {**step})
    return folded


def edit(last: dict, change: str, luck: bool) -> list[dict]:
    """Ask for a change to a screen or to calls. Without them in view, a small model starts over and loses the parts that were right."""
    order = f"Change this, keep every other line the same, and send everything again: {change}"
    if luck:  # A new rule may need another guess. Small models kept the old ones, and then claimed that a wrong one follows the rule.
        order = f"Change this, and send everything again: {change}\nIf nobody types anything that shows this change, change what they type. Keep every other line the same."
    return [{"role": "assistant", "content": json.dumps(last)}, {"role": "user", "content": order}]


def with_checks(ask: Callable, step: dict, before: list[dict], files: dict[str, str], seed: int, last: dict = {}, change: str = "", fails: Callable | None = None, shows: Callable | None = None, plan: str = "") -> dict:
    """Add checks to a step. The step that makes the program gets a sample screen, and the others get calls.

    last is a screen or calls to change, instead of writing new ones. With fails, at least one check has to fail now.
    With shows, lines that no longer fit what is typed are corrected by the real program.
    With the plan of a new project, the sample shows everything the program has to do. From the goal alone, a small model shows only the first part.
    """
    program = "screen" in last or bool(ASKS.search(step["goal"]))
    about = step["goal"]
    if program and (before or plan and plan not in about):
        parts = "These parts are finished:\n" + "\n".join(map(finished_part, before)) if before else ""
        about = "\n\n".join(filter(None, [plan, parts, f"Show the program that this step makes:\n{about}"]))
    if code := show({name: files[name] for name in step["files"] if name in files}):
        about += f"\n\nThe code now:\n{code}"
    said = f"{about}\n{change}"
    differs = program and not files and bool(LUCK.search(said) or TODAY.search(said))
    luck = bool(LUCK.search(said if program else step["goal"]))
    messages = [{"role": "system", "content": screen_rules(luck) if program else call_rules(luck)}, {"role": "user", "content": about}, *(edit(last, change, program and luck) if last else [])]
    named = "\n".join([said, *(other["goal"] for other in before), *files.values()]) if re.search(r"\w\(", step["goal"]) else ""
    best, sample, score = [], [], (False, 0)
    for number in range(seed, seed + 3):
        reply = ask(messages, seed=number, schema=SCREEN_SHAPE if program else CALL_SHAPE)
        if reply.cut_off:
            continue
        screen = without_made_up(tidy_screen(json.loads(reply.text)["screen"]), said) if program else []
        checks = screen_checks(screen, differs) if program else tidy_calls(json.loads(reply.text)["calls"])
        found = [] if program else unknown_names(checks, named) + made_up(checks, said) + by_luck(checks, step["goal"])
        problems = check_problems(checks) + doubled(checks) + not_typed(screen, step["goal"]) + not_asked(screen, last.get("screen", []), change) + copied(screen, said) + (left_empty(screen) if differs else left_to_luck(screen, said)) + unfinished(screen) + [problem for _, problem in found]
        good = usable([check for check in checks if check not in [wrong for wrong, _ in found]])
        new = bool(good) and (not fails or fails(step["files"], good))
        if good and not new:
            problems.append(f"All of this works already, so it can't show that this was fixed or added: {change}. Use exactly the case the person describes.")
        if (new, len(good)) > score or not problems:
            best, sample, score = good, screen, (new, len(good))
        if shows and good and (now := corrected(screen, last.get("screen", []), lambda: shows(step["files"], good[0]))):
            last = {"screen": now}
            messages = [*messages[:2], *edit(last, change, luck)]
            continue
        if not problems:
            break
        messages += [{"role": "assistant", "content": reply.text}, {"role": "user", "content": "Correct these problems and send everything again:\n- " + "\n- ".join(dict.fromkeys(problems))}]
    return step | {"checks": best, "goal": "\n".join([step["goal"], "", SCREEN, *sample]) if sample else step["goal"]}


def corrected(screen: list[str], last: list[str], show_now: Callable) -> list[str]:
    """If someone types something else in a changed sample, old lines can be wrong, such as a count. Then return the real screen for it."""
    new, old = screen_checks(screen), screen_checks(last)
    if not new or not old or [new[0]["typed"], new[0].get("picks")] == [old[0]["typed"], old[0].get("picks")] or set(questions(screen)) - set(questions(last)):
        return []
    now = show_now()
    kept = {check["prints"] for check in new} & {check["prints"] for check in old}
    return now if kept - {check["prints"] for check in screen_checks(now)} else []


def doubled(checks: list[dict]) -> list[str]:
    """Find two calls to the same function in one check. That is usually two checks written as one, with the answer to the first."""
    found = []
    for check in checks:
        *others, last = [part.split("(")[0].strip() for part in check.get("call", "").split(";")]
        if last in others:
            found.append(f"{check['call']} uses {last} more than once, and only the last answer counts. Write one check for each call.")
    return found


def unknown_names(checks: list[dict], named: str) -> list[tuple[dict, str]]:
    """Find calls to functions that nobody has or was asked to write. An agent would make them up to pass.

    named is every text that can name a function, or nothing if the goal names none. Then the checks choose the names.
    """
    found = []
    for check in checks:
        if not named or "call" not in check or check_problem(check):
            continue
        names = [node for node in ast.walk(ast.parse(check["call"])) if isinstance(node, ast.Name)]
        known = {node.id for node in names if isinstance(node.ctx, ast.Store)} | vars(builtins).keys()
        if strange := [node.id for node in names if node.id not in known and not re.search(rf"\b{node.id}\b", named)]:
            found.append((check, f"{check['call']} uses {strange[0]}, and nothing in this project has that name. Only call functions from the goal."))
    return found


def made_up(checks: list[dict], about: str) -> list[tuple[dict, str]]:
    """Find answers with data that comes from nowhere, such as a saved expense that no check has saved."""
    known, found = about.lower(), []
    advice = "Save it first, in the same call." if re.search(r"\b(save|load|file)", known) else "Use the exact words from the goal."
    for check in checks:
        if "call" not in check or not is_value(check["gives"]):
            continue
        known += check["call"].lower()
        if isinstance(ast.literal_eval(check["gives"]), (list, tuple, set, dict)):
            words = [word for node in ast.walk(ast.parse(check["gives"])) if isinstance(node, ast.Constant) and isinstance(node.value, str) for word in re.findall(r"[^\W\d_]{3,}", node.value)]
            found += [(check, f"{check['call']} can't give {word!r}, because nothing before it says {word!r}. {advice}") for word in words if word.lower() not in known][:1]
    return found


def first_part(goal: str) -> str:
    """A goal without the sample screen and the player's changes."""
    return goal.partition("\n\n")[0]


def finished_part(step: dict) -> str:
    """What a part does, with its checks, because they have the exact words it gives."""
    return "\n  ".join([f"- {first_part(step['goal'])}", *(f"{check['call']} gives {check['gives']}" for check in step["checks"] if "call" in check)])


def change_step(ask: Callable, steps: list[dict], number: int, change: str, files: dict[str, str], seed: int = 1, plan: str = "") -> list[dict]:
    """Add what the player says to one step, and change its checks to match. The other steps stay as they are."""
    before, step, after = steps[:number - 1], steps[number - 1], steps[number:]
    goal, _, sample = step["goal"].partition(f"\n\n{SCREEN}\n")
    last = {"screen": sample.split("\n")} if sample else {"calls": [check for check in step["checks"] if "call" in check]}
    changed = with_checks(ask, step | {"goal": goal}, before, files, seed, last, change, plan=plan)
    return [*before, add_words(changed, change), *after]


def read_checks(text: str, screen: bool, differs: bool = False) -> list[dict]:
    """Read what the player wrote: a sample screen, or one check on each line."""
    if screen:
        checks = screen_checks(tidy_screen(text.splitlines()), differs)
    else:
        lines = [line.rstrip() for line in text.splitlines() if line.strip()]
        if odd := next((line for line in lines if " gives " not in line), None):
            raise Refused(f"Write one check on each line, such as: add(2, 3) gives 5. This line is different: {odd}")
        # The word can also be part of a text, so take the first place that makes a check.
        splits = [[{"call": line[:found.start()].strip(), "gives": line[found.end():].strip()} for found in re.finditer(" gives ", line)] for line in lines]
        checks = [next((check for check in options if not check_problem(check)), options[0]) for options in splits]
    if problems := check_problems(checks):
        raise Refused(problems[0])
    return checks


def rewrite_step(steps: list[dict], number: int, text: str) -> list[dict]:
    """Judge one step by what the player wrote. Nobody has to wait for the model."""
    step = steps[number - 1]
    goal, sample, _ = step["goal"].partition(f"\n\n{SCREEN}")
    checks = read_checks(text, bool(sample), open_ended(step))
    if sample:
        goal = "\n".join([goal, "", SCREEN, *tidy_screen(text.splitlines())])
    return [*steps[:number - 1], step | {"goal": goal, "checks": checks}, *steps[number:]]


def add_words(step: dict, change: str) -> dict:
    """Keep the player's own words next to the goal, because the Manager can get them wrong."""
    goal, *screen = step["goal"].partition(f"\n\n{SCREEN}")
    return step | {"goal": f"{goal}\n\nThe person this is for also said: {change}{''.join(screen)}"}


def draft_checks(ask: Callable, problem: str, files: dict[str, str], program: bool, seed: int = 1, screen: list[str] = []) -> list[dict]:
    """Turn a problem the player noticed into checks that show how it must work. Any that can't be used are left out.

    For a program, screen holds what it shows now.
    """
    request = f"Someone tried this and found a problem: {problem}\n\nShow how it must work once that is fixed. Keep everything else the way the code does it now.\n\nThe code now, which is wrong:\n{show(files)}"
    luck = bool(LUCK.search(request))
    messages = [{"role": "system", "content": screen_rules(luck) if program else call_rules(luck)}, {"role": "user", "content": request}, *(edit({"screen": screen}, problem, luck) if screen else [])]
    reply = ask(messages, seed=seed, schema=SCREEN_SHAPE if program else CALL_SHAPE)
    if reply.cut_off:
        return []
    answer = json.loads(reply.text)
    return usable(screen_checks(tidy_screen(answer["screen"])) if program else tidy_calls(answer["calls"]))
