"""Runs a project's checks in its own process. review.py starts this file and never imports it."""
import ast
import builtins
import faulthandler
import importlib
import io
import json
import math
import os
import random
import re
import runpy
import shutil
import sys
import traceback
from pathlib import Path

LONGEST_OUTPUT = 20_000
LONGEST_PICTURE = 1200
NOTHING_LEFT = "\n(It asked for more here, but the check types nothing else.)"


class TooMuch(BaseException):
    pass


class Screen(io.StringIO):
    """Holds what the program prints, and a picture of the screen that also shows what was typed."""

    def __init__(self) -> None:
        super().__init__()
        self.picture = ""

    def write(self, text: str) -> int:
        if self.tell() > LONGEST_OUTPUT:
            raise TooMuch
        self.picture += text
        return super().write(text)


class Keyboard(io.StringIO):
    """Types the lines of a check, one for each question."""

    def __init__(self, lines: list[str], screen: Screen) -> None:
        super().__init__("".join(f"{line}\n" for line in lines))
        self.screen = screen

    def readline(self, *size: int) -> str:
        line = super().readline(*size)
        if line:
            self.screen.picture += f"<{line.rstrip()}>\n"
        elif not self.screen.picture.endswith(NOTHING_LEFT):
            self.screen.picture += NOTHING_LEFT
        return line


def matches(value: object, expected: object) -> bool:
    if isinstance(value, float) and isinstance(expected, (int, float)):
        return math.isclose(value, expected, abs_tol=1e-9)
    if isinstance(value, (list, tuple)) and isinstance(expected, (list, tuple)):  # The Manager mixes these up, and a beginner sees no difference.
        return len(value) == len(expected) and all(map(matches, value, expected))
    if isinstance(value, dict) and isinstance(expected, dict):
        return value.keys() == expected.keys() and all(matches(value[key], expected[key]) for key in expected)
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
    code = ast.parse(check["call"])
    found = [node for node in ast.walk(code) if isinstance(node, ast.Name)]
    known = names.keys() | {node.id for node in found if isinstance(node.ctx, ast.Store)} | vars(builtins).keys()
    if missing := [node.id for node in found if node.id not in known]:
        return f"{missing[0]} is missing from {' and '.join(check['files'])}."
    # A check can do something first, such as saving. Only the last part is compared.
    last = ast.Expression(code.body.pop().value)
    exec(compile(code, "check", "exec"), names)
    value, expected = eval(compile(last, "check", "eval"), names), ast.literal_eval(check["gives"])
    return None if matches(value, expected) else f"{check['call']} gave {value!r}, but it should give {expected!r}."


def try_run(check: dict, folder: Path, screen: Screen) -> str | None:
    program = next((file for file in check["files"] if "__main__" in Path(file).read_text(encoding="utf-8")), check["files"][0])
    sys.argv = [program]
    try:
        runpy.run_path(str(folder / program), run_name="__main__")
    except (SystemExit, EOFError):
        pass
    if check.get("look") or shows(screen.getvalue(), check["prints"]):
        return None
    return f"The program never printed {check['prints']!r}." + (f" It belongs right after <{check['after']}> is typed." if check.get("after") else "")


def attempt(check: dict, folder: Path) -> dict:
    used = set()

    def record(frame, event, _):
        if event == "call" and Path(frame.f_code.co_filename).parent == folder:
            used.add((Path(frame.f_code.co_filename).name, frame.f_code.co_firstlineno))

    sys.stdout = screen = Screen()
    sys.stdin = Keyboard(check.get("typed", []), screen)
    random.seed(check.get("seed"))
    sys.setprofile(record)
    try:
        problem = try_call(check) if "call" in check else try_run(check, folder, screen)
    except TooMuch:
        problem = "It printed too much. Look for a loop that never ends."
    except (Exception, SystemExit) as error:
        problem = explain(error, folder)
    finally:
        sys.setprofile(None)
    picture = screen.picture
    if not check.get("look"):
        picture = picture.strip("\n")
        if len(picture) > LONGEST_PICTURE:
            picture = "...\n" + picture[-LONGEST_PICTURE:].partition("\n")[2]
    return {"problem": problem, "used": sorted(used), "screen": (picture or "(nothing)") if "prints" in check and (problem or check.get("look")) else ""}


def main() -> None:
    source, work = Path(sys.argv[1]), Path(sys.argv[2])
    # The app stops this process when time is up. If the app was closed first, the process has to end by itself.
    faulthandler.dump_traceback_later(float(sys.argv[3]), exit=True)
    checks = json.loads((work / "checks.json").read_text(encoding="utf-8"))
    with open(work / "results.jsonl", "w", encoding="utf-8") as results:
        for number, check in enumerate(checks):
            result = None
            if "call" in check:
                # The Manager writes the calls of one step as a story: save something, then look at it. So saved files stay between them.
                result = run_in(work / f"story{check.get('step', '')}", source, check)
            if result is None or result["problem"]:
                # It can also be meant to stand alone. The program always is, because it starts with nothing saved.
                alone = run_in(work / str(number), source, check)
                result = alone if result is None or not alone["problem"] else result
            results.write(json.dumps(result) + "\n")
            results.flush()


def run_in(folder: Path, source: Path, check: dict) -> dict:
    """Run one check in its own folder, with fresh imports."""
    if not folder.exists():
        shutil.copytree(source, folder)
    os.chdir(folder)
    sys.path.insert(0, str(folder))
    result = attempt(check, folder)
    sys.path.remove(str(folder))
    for name in [name for name, module in sys.modules.items() if str(folder) in str(getattr(module, "__file__", ""))]:
        del sys.modules[name]
    return result


if __name__ == "__main__":
    main()
