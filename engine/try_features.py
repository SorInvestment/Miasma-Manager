"""Lets the team add five features to the expense tracker and writes down how each one went. Run it with: python -m engine.try_features"""
import argparse
import contextlib
import sys
import time
from functools import partial

from . import ollama
from .__main__ import FOLDER, Progress
from .core import PAGE_PERMISSION, Engine, claim
from .project import Refused
from .review import describe

IDEA = "I want an expense tracker."
# What a player could ask for, and whether that is meant to change something that the page does already.
FEATURES = [
    ("Each expense should have a note that I can type in.", False),
    ("Show the most expensive one first.", True),
    ("When there are no expenses, show: Nothing here yet", False),
    ("Show the words 'Over budget' when the total is above 500.", False),
    ("Show how many expenses there are, such as: 3 expenses", False),
]


def add_feature(engine: Engine, name: str, request: str, replaces: bool) -> tuple[str, int, str]:
    """What came out of one request, how many fixes it took, and the checks for it. What doesn't pass is left out again."""
    steps, _ = engine.draft(name, request)
    steps = [step for step in steps if step["checks"]]
    if not steps:
        return "No check found", 0, ""
    checks, fixes, left_out = [describe(check) for step in steps for check in step["checks"]], 0, False
    for number in engine.approve_steps(name, steps):
        task = engine.work(name)
        if task["report"]["asks"]:  # Answer the way the person who asked for this would.
            if replaces:
                engine.replace(number)
                task = engine.task(number)
            else:
                engine.again(number)
                task = engine.work(name)
        fixes += len(engine.answers(number)) - 1
        if task["state"] == "needs you":
            engine.accept(number)
        else:
            engine.skip(number)
            left_out = True
    return "Did not pass" if left_out else "Passed", fixes, " ".join(checks)


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m engine.try_features", description="Let the team add five features to the expense tracker, and write down how each one went.")
    parser.add_argument("--model", default=ollama.DEFAULT_MODEL)
    args = parser.parse_args()
    folder, progress, rows = FOLDER / "tries" / time.strftime("%Y-%m-%d-%H%M%S"), Progress(), []
    try:
        ollama.check_ready(args.model)
        print(PAGE_PERMISSION)
        if input("Type yes to allow it: ").strip().lower() != "yes":
            sys.exit("Nothing was run.")
        with contextlib.closing(claim(folder)):
            engine = Engine(folder, args.model, partial(ollama.chat, on_text=progress.add), progress.event)
            name = engine.start_project("Tracker")
            engine.brainstorm(name, IDEA)
            if engine.start(name) != "tracker":
                engine.switch(name, "tracker")
            engine.approve_plan(name)
            engine.allow(name)
            for request, replaces in FEATURES:
                print(f"\n=== {request} ===")
                began = time.monotonic()
                try:
                    result, fixes, checks = add_feature(engine, name, request, replaces)
                except (Refused, ollama.ModelError) as error:
                    result, fixes, checks = f"Stopped: {error}", 0, ""
                rows.append(f"| {request} | {result} | {fixes} | {(time.monotonic() - began) / 60:.0f} min | {checks} |")
    except (Refused, ollama.ModelError) as error:
        sys.exit(f"\n{error}")
    except (KeyboardInterrupt, EOFError):
        print("\nStopped early.")
    if rows:
        report = "\n".join([f"Model: {args.model}", "", "| Request | Result | Fixes | Time | Checks |", "|---|---|---|---|---|", *rows])
        (folder / "RESULTS.md").write_text(report + "\n", encoding="utf-8", newline="\n")
        print(f"\n{report}\n\nSaved in {folder / 'RESULTS.md'}")


if __name__ == "__main__":
    main()
