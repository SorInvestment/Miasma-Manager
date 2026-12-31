"""The Manager: turns an idea into a plan, then into steps. It can only write text, never touch files."""
import ast
import json
import re
from collections.abc import Callable

from .project import file_problem

MOST_STEPS = 5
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

Keep it small enough for a beginner to finish today. Use only what comes with Python: no websites, windows, or downloads."""

CHECK_RULES = """Rules for checks. They are run for real, so they must be exactly right:
- "calls" test functions. "call" is Python code that gives a function its values, and "gives" is the Python value it must return.
- "runs" test the program. "typed" is what a person types, one line for each question, in order. "prints" is a short part of one line that it must print.
- Every check starts fresh, with no saved files and nothing added yet. Type everything that is needed first, such as adding an item before removing it.
- Use small round numbers, such as 100 and 10, so every answer is easy to work out. Never check anything random, or that depends on the date."""
PROBLEM_RULES = f"""Someone tried a small Python program and found a problem. Write 1 or 2 checks that fail now and will pass when the problem is fixed. Reply with JSON only.

{CHECK_RULES}
- Use what the person says should happen. The code shows how it works now, which is wrong.
- Follow the questions in the code to work out every line to type.

Example, when a program that asks for hours and a rate shows the wrong pay:
{{"calls": [], "runs": [{{"typed": ["8 2", "10"], "prints": "You earned $100.00"}}]}}"""
EXAMPLE = {"steps": [
    {
        "title": "Work out the pay", "kind": "new", "files": ["pay.py"],
        "goal": "Write total_pay(hours, rate). hours is a list of numbers, one for each day, and rate is dollars per hour. Return the pay rounded to 2 decimal places. An empty list returns 0.",
        "calls": [{"call": "total_pay([8, 2], 10)", "gives": "100"}, {"call": "total_pay([], 10)", "gives": "0"}], "runs": [],
    },
    {
        "title": "Ask and show the pay", "kind": "change", "files": ["pay.py"],
        "goal": "Add main(). It asks for the hours on one line, separated by spaces, then the rate. It prints a line such as: You earned $100.00",
        "calls": [], "runs": [{"typed": ["8 2", "10"], "prints": "You earned $100.00"}],
    },
]}
STEP_RULES = f"""You split a small Python project into steps for a coding assistant. Reply with JSON only.

Rules for steps:
- Use 2 to 4 steps, smallest useful piece first. Each step builds on the ones before it. Use 1 step for a small change.
- Each step writes or changes one file. Name it in "files". List two files only if both must change together.
- First the functions that work things out. They take values and return a value. They never ask questions or print.
- Only the last step makes the program people run, in one function called main(). It asks every question with input() and prints the answers. Do not write other functions that ask questions.
- "kind" is "new" for a file that does not exist yet, "change" to add to a file, or "fix" to repair a bug.
- "goal" says exactly what to write: every function name, what it takes, what it returns, and what happens in unusual cases.

{CHECK_RULES}
- Give each step 1 to 3 checks. Include an unusual case, such as an empty list or zero.

Example for a program that works out someone's pay:
{json.dumps(EXAMPLE)}"""


def _object(**properties: dict) -> dict:
    return {"type": "object", "properties": properties, "required": list(properties)}


def _list(items: dict, **limits: int) -> dict:
    return {"type": "array", "items": items, **limits}


TEXT = {"type": "string"}
CHECK_SHAPES = {"calls": _list(_object(call=TEXT, gives=TEXT), maxItems=5), "runs": _list(_object(typed=_list(TEXT), prints=TEXT), maxItems=4)}
STEP_SHAPE = _object(steps=_list(_object(
    title=TEXT, kind={"type": "string", "enum": list(AGENTS)}, files=_list(TEXT, minItems=1, maxItems=2), goal=TEXT, **CHECK_SHAPES,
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


def tidy(step: dict) -> dict:
    """Turn the model's step into the engine's form."""
    return {"title": step["title"].strip(), "agent": AGENTS[step["kind"]], "files": step["files"], "goal": step["goal"].strip(), "checks": tidy_checks(step)}


def tidy_checks(step: dict) -> list[dict]:
    """Collect a step's checks, and repair small slips in how they are written."""
    checks = [{"call": call["call"].strip(), "gives": literal(call["gives"])} for call in step["calls"]]
    # An empty function gives None too, so a check for None only means something next to one with a real answer.
    real = {check["call"].split("(")[0] for check in checks if check["gives"] != "None"}
    checks = [check for check in checks if check["call"].split("(")[0] in real]
    for run in step["runs"]:
        prints = run["prints"].strip()
        quoted = len(prints) > 1 and prints[0] == prints[-1] and prints[0] in "'\""
        typed = [line for line in run["typed"] if not re.match(r"(python3?|py) ", line)]
        checks.append({"typed": typed, "prints": prints[1:-1].strip() if quoted else prints})
    return checks


def literal(text: str) -> str:
    """Put quotes around plain words. Anything that looks like a broken list or value is left for the Manager to correct."""
    text = {"true": "True", "false": "False", "null": "None"}.get(text.strip(), text.strip())
    try:
        ast.literal_eval(text)
    except (ValueError, SyntaxError):
        return text if BROKEN_VALUE.search(text) else repr(text)
    return text


def check_problem(check: dict) -> str | None:
    """Say why a check can't be used, or None if it is fine."""
    if "prints" in check:
        if not check["prints"] or "\n" in check["prints"] or "\\n" in check["prints"]:
            return '"prints" must be a short part of one line, such as the final answer.'
        return None
    try:
        calls = [node for node in ast.walk(ast.parse(check["call"], mode="eval")) if isinstance(node, ast.Call)]
    except SyntaxError:
        calls = []
    if not calls:
        return f"{check['call']} is not a Python call, such as add(2, 3)."
    if not any(call.args or call.keywords for call in calls):
        return f"{check['call']} gives the function no values. Check a function that takes values, and ask questions only in main()."
    try:
        ast.literal_eval(check["gives"])
    except (SyntaxError, ValueError):
        return f"{check['call']} can't give {check['gives']}, because that is not a Python value. Write text in quotes, such as 'done', and a list like [1, 2]."
    return None


def step_problems(steps: list[dict]) -> list[str]:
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
        if not step["checks"]:
            problems.append(f"{where} has no checks, so nobody could tell whether it works.")
        problems += [f"{where}: {problem}" for check in step["checks"] if (problem := check_problem(check))]
    return problems


def assign(steps: list[dict], existing: set[str]) -> list[dict]:
    """Plain code picks the agent: only the Builder starts files, and nobody else is sent to a file that isn't there."""
    known, assigned = set(existing), []
    for step in steps:
        fresh = not known & set(step["files"])
        agent = "builder" if fresh else "upgrader" if step["agent"] == "builder" else step["agent"]
        assigned.append({**step, "agent": agent})
        known.update(step["files"])
    return assigned


def draft_steps(ask: Callable, request: str, files: dict[str, str]) -> tuple[list[dict], list[str]]:
    """Ask for steps, let the model correct itself once, and return them with any problems that are left."""
    if files:
        request += f"\n\nThe project already has these files:\n{show(files)}"
    messages = [{"role": "system", "content": STEP_RULES}, {"role": "user", "content": request}]
    steps, problems = [], ["The Manager's reply was cut off or unreadable."]
    for seed in (1, 2):
        reply = ask(messages, seed=seed, schema=STEP_SHAPE)
        try:
            steps = assign([tidy(step) for step in json.loads(reply.text)["steps"]], set(files))
            problems = step_problems(steps)
        except (json.JSONDecodeError, KeyError):
            pass
        if not problems:
            break
        messages += [{"role": "assistant", "content": reply.text}, {"role": "user", "content": "Correct these problems and send all the steps again:\n- " + "\n- ".join(problems)}]
    if problems:
        # One bad check should not waste a good step, as long as another check is left to test it.
        steps = [{**step, "checks": [check for check in step["checks"] if not check_problem(check)]} for step in steps]
        problems = step_problems(steps) if steps else problems
    return steps, problems


def draft_checks(ask: Callable, problem: str, files: dict[str, str]) -> list[dict]:
    """Turn a problem the player noticed into checks. Any that can't be used are left out."""
    messages = [{"role": "system", "content": PROBLEM_RULES}, {"role": "user", "content": f"The problem: {problem}\n\nThe program:\n{show(files)}"}]
    reply = ask(messages, schema=_object(**CHECK_SHAPES))
    if reply.cut_off:
        return []
    return [check for check in tidy_checks(json.loads(reply.text)) if not check_problem(check)]
