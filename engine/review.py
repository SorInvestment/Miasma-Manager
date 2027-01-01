"""Plain code that decides what really changed and whether it works. No AI is involved."""
import ast
import builtins
import difflib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from . import javascript
from .features import describe_feature, run_features
from .page import stop
from .runner import NOTHING_LEFT

RUNNER = Path(__file__).with_name("runner.py")
TIME_LIMIT = 10
VERB = r"(?:add|creat|chang|updat|modif|renam|implement|introduc|fix|writ|wrote|refactor|remov|replac|includ|defin|extend)"
CLAIM = re.compile(rf"\b{VERB}", re.IGNORECASE)
NOT_CLAIM = re.compile(rf"(?:\b(?:not|no|never|without|cannot)|n't)\W+(?:\w+\W+){{0,2}}{VERB}|\bunchanged\b", re.IGNORECASE)
NAMED = re.compile(
    r"\b(\w+\.(?:py|html|css|js))\b"  # game.py
    r"|\b([A-Za-z_]\w*)\("  # play(
    r"|\b(?:function|method|class)\s+[`'\"]([A-Za-z_]\w*)"  # function `play`
    r"|`([A-Za-z_]\w*)`\s+(?:function|method|class)\b"  # `play` function
)


def describe(check: dict) -> str:
    if "kind" in check:
        return describe_feature(check)
    if "call" in check:
        return f"{check['call']} gives {check['gives']}"
    typed = f"Typing {', '.join(part or '(just Enter)' for part in check['typed'])}" if check["typed"] else "Running it"
    if not check["prints"]:
        return f"{typed} causes no error"
    if picks := check.get("picks"):
        typed = f"When the computer picks {', '.join(picks)}, {typed[0].lower()}{typed[1:]}"
    return f"{typed} prints {check['prints']!r}"


def shorten(names: list[str]) -> list[str]:
    """Leave out the typing when a check types the same things as the one above it."""
    starts = ["", *(name.rpartition(" prints ")[0] for name in names)]
    return [f"... and prints {name.rpartition(' prints ')[2]}" if start and start == above else name for name, start, above in zip(names, starts[1:], starts)]


def look(files: dict[str, str], check: dict) -> list[str]:
    """Use a program the way a check does, and return every line on the screen."""
    screen = run_checks(files, [check | {"prints": "", "look": True}])[0]["screen"].replace(NOTHING_LEFT, "").strip()
    return screen.split("\n") if screen else []


def try_program(files: dict[str, str], file: str, typed: list[str], seed: int) -> dict:
    """Run a program with what the player has typed so far. The same seed gives the same luck, so a guessing game can go on."""
    result = run_checks(files, [{"files": [file], "typed": typed, "prints": "", "look": True, "seed": seed}])[0]
    # Whatever a program does when nobody answers means nothing, so stop at the first question without an answer.
    screen, waiting, _ = result["screen"].partition(NOTHING_LEFT)
    return {"screen": screen, "waiting": bool(waiting), "problem": None if waiting else result["problem"]}


def put_into_words(failed: list[dict]) -> list[str]:
    """What an agent needs to know about each failed check. Checks that saw the same screen share one message."""
    groups = {}
    for result in failed:
        groups.setdefault((result["earlier"], result["screen"] or result["name"]), []).append(result)
    words = []
    for (earlier, _), group in groups.items():
        text = "\n".join(dict.fromkeys(result["problem"] for result in group))
        if screen := group[0]["screen"]:
            text += f"\n\nThis is what the page showed then.\n{screen}" if "kind" in group[0] else f"\n\nThis is what the screen showed. What was typed is between < and >.\n{screen}"
        words.append(f"This worked before and is broken now. {text}" if earlier else text)
    return words


def run_checks(files: dict[str, str], checks: list[dict]) -> list[dict]:
    """Run every check on a separate copy of the project. Only call this after the player has allowed it."""
    if not checks:
        return []
    if "kind" in checks[0]:
        return run_features(files, checks)
    limit = TIME_LIMIT + len(checks)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        source, work = Path(temporary).resolve() / "project", Path(temporary).resolve() / "work"
        source.mkdir()
        work.mkdir()
        for name, code in files.items():
            (source / name).write_text(code, encoding="utf-8", newline="\n")
        (work / "checks.json").write_text(json.dumps(checks), encoding="utf-8")
        process = subprocess.Popen(
            [sys.executable, "-I", "-B", "-X", "utf8", str(RUNNER), str(source), str(work), str(limit + 5)], cwd=work,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
        )
        ending = "The program stopped suddenly."
        try:
            process.wait(limit)
        except subprocess.TimeoutExpired:
            stop(process)
            ending = f"It was still running after {limit} seconds, so it was stopped. Look for a loop that never ends."
        saved = work / "results.jsonl"
        # The last line may be half written if the program was stopped.
        lines = saved.read_text(encoding="utf-8").split("\n")[:-1] if saved.exists() else []
    results = [json.loads(line) for line in lines]
    missing = [ending] + ["Not checked, because the check before it never finished."] * len(checks)
    results += [{"problem": problem, "now": None, "used": [], "screen": ""} for problem in missing[:len(checks) - len(results)]]
    return [{**check, **result, "name": describe(check)} for check, result in zip(checks, results)]


def definitions(code: str) -> dict[str, tuple[str, int]] | None:
    """Every function and class with its content and first line, or None if the code can't be read."""
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError):
        return None
    found = {}

    def visit(node: ast.AST, prefix: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                name = f"{prefix}{child.name}"
                own = [ast.dump(part) for part in ast.iter_child_nodes(child) if not (isinstance(child, ast.ClassDef) and isinstance(part, ast.FunctionDef))]
                found[name] = ("\n".join(own), min(part.lineno for part in [child, *child.decorator_list]))
                if isinstance(child, ast.ClassDef):
                    visit(child, f"{name}.")

    visit(tree, "")
    return found


def outside(code: str) -> str:
    """The part of a file that is not inside any function or class."""
    return "\n".join(ast.dump(node) for node in ast.parse(code).body if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)))


def compare(before: dict[str, str], after: dict[str, str]) -> dict:
    """List what is really different. Names look like "game.py: play"."""
    changes = {"added": [], "changed": [], "removed": [], "other": [], "lines": {}}
    for file, code in after.items():
        if code == before.get(file):
            continue
        if file.endswith((".html", ".css")):
            changes["other"].append(f"{file} {'changed' if file in before else 'is a new file'}")
            continue
        read, rest = (javascript.definitions, javascript.outside) if file.endswith(".js") else (definitions, outside)
        new, old = read(code), read(before.get(file, ""))
        if new is None or old is None:
            changes["other"].append(f"{file} was rewritten" if new is not None else f"{file} is not working {'JavaScript' if file.endswith('.js') else 'Python'}")
            continue
        changes["added"] += [f"{file}: {name}" for name in new if name not in old]
        changes["changed"] += [f"{file}: {name}" for name in new if name in old and new[name][0] != old[name][0]]
        changes["removed"] += [f"{file}: {name}" for name in old if name not in new]
        changes["lines"] |= {f"{file}: {name}": [file, line] for name, (_, line) in new.items()}
        if file not in before:
            changes["other"].append(f"{file} is a new file")
        elif rest(code) != rest(before[file]):
            changes["other"].append(f"{file} changed outside its functions")
        elif new == old:
            changes["other"].append(f"{file} only changed its comments or spacing")
    return changes


def difference(before: dict[str, str], after: dict[str, str]) -> str:
    parts = []
    for file, code in after.items():
        parts += difflib.unified_diff(before.get(file, "").splitlines(), code.splitlines(), f"before/{file}", f"after/{file}", lineterm="")
    return "\n".join(parts)


def untested(changes: dict, results: list[dict]) -> list[str]:
    """Functions that were added or changed, but that no check ever ran."""
    used = {tuple(place) for result in results for place in result["used"]}
    return [name for name in changes["added"] + changes["changed"] if tuple(changes["lines"][name]) not in used]


def false_claims(explanation: str, before: dict[str, str], after: dict[str, str]) -> list[str]:
    """Names the agent says it worked on that are nowhere in the real difference."""
    changes = compare(before, after)
    touched = {file for file, code in after.items() if code != before.get(file)}
    for name in changes["added"] + changes["changed"] + changes["removed"]:
        touched.update(name.split(": ")[1].split("."))
    lines = [line for line in difference(before, after).splitlines() if line[:1] in "+-"]
    touched.update(re.findall(r"[A-Za-z_]\w*", "\n".join(lines)))
    missing = []
    for sentence in re.split(r"(?<=[.!?])\s+|\n", explanation):
        if not CLAIM.search(sentence) or NOT_CLAIM.search(sentence):
            continue
        for parts in NAMED.findall(sentence):
            name = next(filter(None, parts))
            if name not in touched and name not in missing and not hasattr(builtins, name):
                missing.append(name)
    return missing
