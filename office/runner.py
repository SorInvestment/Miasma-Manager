"""Runs the player's code in its own process. game.py starts this file and never imports it."""
import builtins
import json
import os
import runpy
import sys
import traceback
import types
from pathlib import Path

WAITING = 75


def load(program: str, name: str) -> types.ModuleType:
    module = types.ModuleType(name)
    exec(compile(Path(program).read_text(encoding="utf-8"), program, "exec"), module.__dict__)
    return module


def explain(error: BaseException, program: str) -> str:
    """Show the error the way Python does, without the lines that belong to this app."""
    frames = [frame for frame in traceback.extract_tb(error.__traceback__) if frame.filename == program]
    return "".join(traceback.format_list(frames[-3:]) + traceback.format_exception_only(type(error), error)).rstrip()


def run(program: str) -> None:
    lines = json.loads(Path("typed.json").read_text(encoding="utf-8"))

    def typed(prompt=""):
        print(prompt, end="", flush=True)
        if not lines:
            raise SystemExit(WAITING)
        print(lines[0])
        return lines.pop(0)

    builtins.input = typed
    try:
        load(program, "__main__")
    except Exception as error:
        print(explain(error, program))


def check(program: str, checks: str) -> None:
    def too_early(prompt=""):
        raise RuntimeError("The code asked a question before the checks started. Keep play() under the last if line.")

    answer, sys.stdout = sys.stdout, open(os.devnull, "w", encoding="utf-8")
    builtins.input = too_early
    try:
        module = load(program, "player")
    except (Exception, SystemExit) as error:
        report = {"error": explain(error, program), "checks": []}
    else:
        report = {"error": None, "checks": []}
        for name, test in runpy.run_path(checks)["CHECKS"]:
            try:
                problem = test(module)
            except (Exception, SystemExit) as error:
                if isinstance(error, AttributeError) and error.obj is module:
                    problem = f"{error.name}() is missing from your code."
                else:
                    problem = explain(error, program)
            report["checks"].append({"name": name, "problem": problem})
    print(json.dumps(report), file=answer)


def prove(program: str, checks: str) -> None:
    typed = json.loads(Path("typed.json").read_text(encoding="utf-8"))
    proved, message = runpy.run_path(checks)["proof"](load(program, "player"), typed)
    print(json.dumps({"proved": proved, "message": message}))


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run(sys.argv[2])
    elif sys.argv[1] == "prove":
        prove(sys.argv[2], sys.argv[3])
    else:
        check(sys.argv[2], sys.argv[3])
