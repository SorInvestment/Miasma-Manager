"""Runs a project's checks in its own process. review.py starts this file and never imports it."""
import ast
import builtins
import importlib
import io
import json
import math
import os
import re
import runpy
import shutil
import sys
import traceback
from pathlib import Path

LONGEST_OUTPUT = 20_000


class TooMuch(BaseException):
    pass


class Screen(io.StringIO):
    def write(self, text: str) -> int:
        if self.tell() > LONGEST_OUTPUT:
            raise TooMuch
        return super().write(text)


def matches(value: object, expected: object) -> bool:
    if isinstance(value, float) and isinstance(expected, (int, float)):
        return math.isclose(value, expected, abs_tol=1e-9)
    if isinstance(value, (list, tuple)) and type(value) is type(expected):
        return len(value) == len(expected) and all(map(matches, value, expected))
    return value == expected


def plain(text: str) -> str:
    """Write 30, 30.0, and 30.00 the same way, because a check is about the answer and not its zeros."""
    return re.sub(r"(\d)(?:\.0+|(\.\d*[1-9])0+)(?!\d)", r"\1\2", text)


def shows(printed: str, expected: str) -> bool:
    # A whole number has to match, so 5 is not found inside 25 or 5.5.
    start = r"(?<!\d)(?<!\d\.)" if expected[0].isdigit() else ""
    end = r"(?!\.?\d)" if expected[-1].isdigit() else ""
    return bool(re.search(start + re.escape(plain(expected)) + end, plain(printed)))


def explain(error: BaseException, folder: Path) -> str:
    """Show the error the way Python does, without temporary paths or lines that belong to this app."""
    frames = [
        traceback.FrameSummary(Path(frame.filename).name, frame.lineno, frame.name, line=frame.line)
        for frame in traceback.extract_tb(error.__traceback__) if Path(frame.filename).parent == folder
    ]
    if isinstance(error, SyntaxError) and error.filename:
        error.filename = Path(error.filename).name
    return "".join(traceback.format_list(frames[-3:]) + traceback.format_exception_only(type(error), error)).rstrip()


def try_call(check: dict) -> str | None:
    names = {}
    for file in reversed(check["files"]):
        if Path(file).exists():
            try:
                names |= vars(importlib.import_module(Path(file).stem))
            except EOFError:
                return f"{file} asks a question as soon as it is imported. Put that part under: if __name__ == \"__main__\":"
    wanted = [node.id for node in ast.walk(ast.parse(check["call"], mode="eval")) if isinstance(node, ast.Name)]
    if missing := [name for name in wanted if name not in names and not hasattr(builtins, name)]:
        return f"{missing[0]} is missing from {' and '.join(check['files'])}."
    value, expected = eval(check["call"], names), ast.literal_eval(check["gives"])
    return None if matches(value, expected) else f"{check['call']} gave {value!r}, but it should give {expected!r}."


def try_run(check: dict, folder: Path, screen: Screen) -> str | None:
    ending = ""
    program = next((file for file in check["files"] if "__main__" in Path(file).read_text(encoding="utf-8")), check["files"][0])
    sys.argv = [program]
    try:
        runpy.run_path(str(folder / program), run_name="__main__")
    except SystemExit:
        pass
    except EOFError:
        ending = "\nThen it asked for more typing than the check gives it."
    printed = screen.getvalue()
    if shows(printed, check["prints"]):
        return None
    typed = f"After typing {', '.join(check['typed'])}, the" if check["typed"] else "The"
    return f"{typed} program should print {check['prints']!r}. It printed:\n{printed[-600:].rstrip() or '(nothing)'}{ending}"


def attempt(check: dict, folder: Path) -> dict:
    used = set()

    def record(frame, event, _):
        if event == "call" and Path(frame.f_code.co_filename).parent == folder:
            used.add((Path(frame.f_code.co_filename).name, frame.f_code.co_firstlineno))

    sys.stdout = screen = Screen()
    sys.stdin = io.StringIO("".join(f"{line}\n" for line in check.get("typed", [])))
    sys.setprofile(record)
    try:
        problem = try_call(check) if "call" in check else try_run(check, folder, screen)
    except TooMuch:
        problem = "It printed too much. Look for a loop that never ends."
    except (Exception, SystemExit) as error:
        problem = explain(error, folder)
    finally:
        sys.setprofile(None)
    return {"problem": problem, "used": sorted(used)}


def main() -> None:
    source, work = Path(sys.argv[1]), Path(sys.argv[2])
    checks = json.loads((work / "checks.json").read_text(encoding="utf-8"))
    with open(work / "results.jsonl", "w", encoding="utf-8") as results:
        for number, check in enumerate(checks):
            # Each check gets fresh files and fresh imports, so one can't change the result of another.
            folder = work / str(number)
            shutil.copytree(source, folder)
            os.chdir(folder)
            sys.path.insert(0, str(folder))
            result = attempt(check, folder)
            sys.path.remove(str(folder))
            for name in [name for name, module in sys.modules.items() if str(folder) in str(getattr(module, "__file__", ""))]:
                del sys.modules[name]
            results.write(json.dumps(result) + "\n")
            results.flush()


if __name__ == "__main__":
    main()
