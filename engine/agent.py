"""What an agent is told, and how its reply is read."""
import ast
import re

from . import javascript, libraries
from .manager import LANGUAGES, fenced, open_ended, show
from .project import PAGE
from .review import describe, shorten

NAMES = {"builder": "Builder", "fixer": "Fixer", "upgrader": "Upgrader"}
JOBS = {
    "builder": "You write new functions and small scripts.",
    "fixer": "You find the cause of a bug and repair it. Change as little as possible.",
    "upgrader": "You add features to code that already works. Keep everything that works now.",
}
RULES = """You are a coding assistant for beginners. {job} Use Python 3 and only the standard library.

Reply with the complete contents of every file you change. Before each file, write its name on its own line like this:

FILE: example.py
```python
print("hello")
```

Do only what the task asks, with no demo code. Put code that asks questions or starts the program under: if __name__ == "__main__":
After the files, say in one or two sentences what you changed."""
PAGE_RULES = """You are a coding assistant for beginners. {job} The project is one web page with exactly three files: index.html, style.css, and script.js. Use plain HTML, CSS, and JavaScript, {with_what}.

Reply with the files you change, and leave out a file that stays the same. Before each file, write its name on its own line like this:

FILE: script.js
```javascript
function show() {{
  // ...
}}
```

- index.html: always the complete file.
- script.js and style.css: only the functions, lines, or rules that you add or change, each one complete. Everything you leave out stays as it is.
- Do only what the task asks, and keep everything that works now.
- Show messages on the page, never with alert(). Save everything with localStorage.
- Entries that were saved before don't have a new field yet, and the page has to work with them too. Show nothing for those, as in ${{entry.size ?? ''}}. A new field can stay empty, unless the task says something else.

After the files, say in one or two sentences what you changed."""
BLOCK = re.compile(r"^[ \t]*```([^\n]*)\n(.*?)^[ \t]*```[ \t]*$", re.MULTILINE | re.DOTALL)
LABEL = re.compile(r"[\W_]*(file(name)?\b)?[\W_]*[\w.]+\.(?:py|html|css|js)[\W_]*", re.IGNORECASE)
DATES = "A date such as 2026-01-05 is text. To get its day, write new Date(`${date}T12:00`). Without the time, it is the day before everywhere west of London. Today as such a text is new Date().toLocaleDateString('en-CA'), never toISOString()."
LONGEST_ERROR = 1500
NO_LIBRARY = "with no libraries and nothing from the internet"
ONLY_CHANGES = "Send only the functions and lines of script.js that you add or change, and not the whole file. Leave out style.css and index.html if they stay the same."
REPEATED = "Your last reply was the same code as before, so it failed the same way. Change your approach."


def task_messages(task: dict, files: dict[str, str], problems: list[str], settled: list[str], repeated: bool = False) -> list[dict]:
    parts = [f"Task: {task['title']}\n\n{task['goal']}", f"Change only: {', '.join(task['files'])}"]
    if names := [*map(describe, task["checks"]), *settled]:
        order = " Calls run in this order, and files saved by one are still there for the next." if any("call" in check for check in task["checks"]) else ""
        parts.append(f"These checks must pass.{order}\n" + "\n".join(f"- {name}" for name in shorten(names)))
    if any("picks" in check for check in task["checks"]):
        parts.append("Pick numbers with random.randint(first, last), and anything else with random.choice(options). Then a check can decide what the computer picks. Never print a line such as (The computer picks 2.)")
        parts.append("The sample screen is only an example, and its results can be wrong. Ask the same questions, and work out the right results." if open_ended(task) else "Keep what it picks in the same order.")
    if task["note"]:
        parts.append(f"The person you are building this for said: {task['note']}")
    if others := {name: code for name, code in files.items() if name not in task["files"]}:
        lines = imports(others)
        how = f"Import what you need from them, like this:\n{lines}\n\n" if lines else ""
        parts.append(f"Other files in this project. They are finished, so don't copy anything from them.\n\n{how}{show(others)}")
    for name in task["files"]:
        if name in files:
            parts.append(fenced(name, files[name]))
    if problems and any(name in files for name in task["files"]):
        parts.append("I ran the checks on this code, and these fail now:\n\n" + "\n\n".join(problems)[:LONGEST_ERROR])
    if repeated:
        parts.append(REPEATED)
    library = libraries.used(files) if task["files"] == PAGE else None
    if library:
        parts.append(library.commands)
    if task["files"] == PAGE and ('type="date"' in files.get("index.html", "") or any(check.get("new", {}).get("type") == "date" for check in task["checks"])):
        parts.append(DATES)
    if task["files"] == PAGE:
        parts.append(ONLY_CHANGES)
    rules = PAGE_RULES if task["files"] == PAGE else RULES
    with_what = f"with {library.version.partition(',')[0]} and nothing else, and nothing from the internet. Keep the line {library.tag} in index.html" if library else NO_LIBRARY
    return [{"role": "system", "content": rules.format(job=JOBS[task["agent"]], with_what=with_what)}, {"role": "user", "content": "\n\n".join(parts)}]


def imports(files: dict[str, str]) -> str:
    """The lines that use what finished files have. With only the rule, a small model copies the functions instead."""
    lines = []
    for name, code in files.items():
        try:
            names = [node.name for node in ast.parse(code).body if isinstance(node, (ast.FunctionDef, ast.ClassDef))]
        except SyntaxError:
            continue
        if names and "__main__" not in code:
            lines.append(f"from {name.removesuffix('.py')} import {', '.join(names)}")
    return "\n".join(lines)


def fix_messages(first: list[dict], reply: str, problems: list[str], repeated: bool, files: list[str]) -> list[dict]:
    request = "I ran your code and it is not right yet:\n\n" + "\n\n".join(problems)[:LONGEST_ERROR]
    if repeated:
        request += f"\n\n{REPEATED}"
    request += f"\n\nFind the cause and fix it. Reply with the complete contents of {' and '.join(files)} and no other file, in the same format as before."
    # Only the latest reply is kept, so repeated fixes don't fill the model's memory.
    return [*first, {"role": "assistant", "content": reply}, {"role": "user", "content": request}]


def read_reply(reply: str, expected: list[str]) -> tuple[dict[str, str], str]:
    """Split a reply into the files it was asked for and the explanation around them. Any other file is ignored."""
    labeled, mentioned, unnamed, words, end = {}, {}, [], [], 0

    def find(labels: list[str]) -> str | None:
        return next((name for label in labels for name in expected if re.search(rf"(?<![\w.]){re.escape(name)}\b", label)), None)

    for match in BLOCK.finditer(reply):
        info, code = match.groups()
        text = reply[end:match.start()].strip().splitlines()
        end, before = match.end(), text[-1:]
        # A line holding only a file name is a label. A sentence that mentions one may just explain how to run it.
        titles = [line for line in before if LABEL.fullmatch(line)]
        words += text[:-1] if titles else text
        comment = [line for line in code.lstrip().splitlines()[:1] if line.startswith(("#", "//", "/*", "<!--"))]
        language = info.strip().split(" ")[0].lower()
        if name := find([info, *titles, *comment]):
            labeled[name] = labeled.get(name, "") + code if name.endswith((".js", ".css")) else code  # These can come in parts.
        elif name := next((name for name in expected if LANGUAGES[name.rpartition(".")[2]] == language != "python"), None):
            mentioned[name] = mentioned.get(name, "") + code
        elif language not in ("", "python", "python3", "py"):
            continue
        elif name := find(before):
            mentioned.setdefault(name, code)
        else:
            unnamed.append(code)
    files = mentioned | labeled
    if not files and len(expected) == 1 and unnamed:
        files[expected[0]] = max(unnamed, key=len)
    return files, "\n".join([*words, *reply[end:].strip().splitlines()]).strip()


def pieces(code: str) -> list[tuple[str, str]]:
    """Split a file into its top-level parts by name. Each part keeps the comments and blank lines above it."""
    lines, found, start = code.splitlines(), [], 0
    for node in ast.parse(code).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            name = node.name
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            name = ", ".join(ast.unparse(target) for target in getattr(node, "targets", None) or [node.target])
        elif isinstance(node, ast.If) and "__name__" in ast.unparse(node.test):
            name = "__main__"
        else:
            name = ast.unparse(node)
        found.append((name, "\n".join(lines[start:node.end_lineno])))
        start = node.end_lineno
    return found


def has_to_go(part: str, wish: str) -> bool:
    """Whether the wish says to rename, remove, or replace this part of a file. An import counts with each name in it."""
    names = "|".join(map(re.escape, re.findall(r"\w+", part.partition("import ")[2] or part)))
    thing = r"(?:(?:function|class|name|constant|variable)\W+)"
    return bool(names and re.search(rf"\brename\W+(?:the\W+)?(?:old\W+)?{thing}?(?:{names})\b|\b(?:remove|delete|drop)\W+(?:the\W+)?(?:old\W+)?{thing}(?:{names})\b|\breplace\W+(?:the\W+)?(?:old\W+)?{thing}(?:{names})\b", wish, re.IGNORECASE))


def keep_rest(old: str, new: str, file: str = "", wish: str = "") -> tuple[str, list[str]]:
    """Put back what a reply left out of a file, and say which parts those were.

    Small models often send only the part they worked on, which would delete everything else. For a page, they are asked to.
    """
    if file.endswith((".js", ".css")):
        merged = javascript.keep_rest(old, new, file.endswith(".css"))[0]
        return javascript.own_names(merged) if file.endswith(".js") else merged, []
    if file.endswith(".html"):
        return libraries.keep_tag(old, new), []
    try:
        before, after = pieces(old), pieces(new)
    except SyntaxError:
        return new, []
    parts = dict(after)
    before = [(name, text) for name, text in before if name in parts or not has_to_go(name, wish)]
    left_out = [name for name, _ in before if name not in parts]
    if not left_out:
        return new, []
    merged = []
    for name, text in before:
        if name in parts:
            blank = text[:len(text) - len(text.lstrip("\n"))]
            text = blank + parts.pop(name).lstrip("\n")
        merged.append((name, text))
    for name, text in parts.items():
        text = text.strip("\n")
        if name.startswith(("import ", "from ")):
            merged.insert(1 if merged[0][0][0] in "'\"" else 0, (name, text))  # Below the note at the top of the file, if there is one.
        else:
            end = next((place for place, (known, _) in enumerate(merged) if known == "__main__"), len(merged))
            merged.insert(end, (name, f"\n\n{text}"))
    return "\n".join(text for _, text in merged) + "\n", left_out
