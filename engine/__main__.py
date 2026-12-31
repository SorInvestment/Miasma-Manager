"""A simple terminal front end for the engine: python -m engine"""
import argparse
import contextlib
import re
import sys
from functools import partial
from pathlib import Path

from . import ollama
from .agent import NAMES
from .core import PERMISSION, Engine, claim
from .manager import open_ended
from .project import Refused
from .review import describe, shorten

FOLDER = Path(__file__).parent.parent / "my_office"
OPEN = ("waiting", "needs you", "stopped")


class Progress:
    """Counts words while the model writes, so a long wait never looks frozen."""

    def __init__(self) -> None:
        self.words = 0

    def add(self, text: str) -> None:
        self.words += len(text.split())
        print(f"\r  ... {self.words} words", end="", flush=True)

    def event(self, event: dict) -> None:
        if self.words:
            print("\r" + " " * 24 + "\r", end="")
            self.words = 0
        if event["who"] != "You":
            print(f"[{event['who']}] {event['text']}", flush=True)


def show_checks(checks: list[dict]) -> None:
    for name in shorten(list(map(describe, checks))):
        print(f"    - {name}")


def show_steps(steps: list[dict]) -> None:
    for number, step in enumerate(steps, start=1):
        goal = step["goal"].replace("\n", "\n  ")
        print(f"\nStep {number}: {step['title']}  ({NAMES[step['agent']]}, {', '.join(step['files'])})\n  {goal}")
        if open_ended(step):
            print("  Done when the real program runs without an error. It is different every time, so this screen is only an example.")
        elif any("prints" in check for check in step["checks"]):
            print("  Done when the real program shows the same lines.")
        else:
            print("  Done when:")
            show_checks(step["checks"])


def show_report(task: dict) -> None:
    """The real difference and test results come first. What the agent says comes last."""
    report = task["report"]
    print(f"\n=== {task['title']} ===\n\n{report['difference'] or 'No files changed.'}\n")
    for key in ("added", "changed", "removed", "other"):
        if report["changes"][key]:
            print(f"{'Also' if key == 'other' else key.capitalize()}: {', '.join(report['changes'][key])}")
    print("\nChecks:" if report["checks"] else "\nNot tested. This task has no checks.")
    screens = [check["screen"] for check in report["checks"]]
    for number, (check, name) in enumerate(zip(report["checks"], shorten([check["name"] for check in report["checks"]])), start=1):
        if check.get("outdated"):
            print(f"  left out: {check['name']}  (from an earlier step, and it failed before this change too)")
        if check.get("replaced") == task["id"]:
            print(f"  replaced: {check['name']}  (from an earlier step)")
        if check["earlier"] and not check["problem"]:
            continue
        print(f"  {'FAIL' if check['problem'] else 'pass'} {number}. {check['name'] + '  (from an earlier step)' if check['earlier'] else name}")
        if check["problem"]:
            print("       " + check["problem"].replace("\n", "\n       "))
        if check["screen"] and check["screen"] not in screens[number:]:
            print("\n       What the screen showed. What was typed is between < and >.\n         " + check["screen"].replace("\n", "\n         ") + "\n")
            if check.get("was"):
                print("       What it showed before this change.\n         " + check["was"].replace("\n", "\n         ") + "\n")
    if still := sum(check["earlier"] and not (check["problem"] or check.get("outdated") or check.get("replaced")) for check in report["checks"]):
        print(f"  pass {still} more from earlier steps")
    if report["untested"]:
        print(f"Not tested by any check: {', '.join(report['untested'])}")
    if report.get("kept"):
        print(f"Left out of the agent's answer, so the engine kept the old version: {', '.join(report['kept'])}")
    if report["claim"]:
        print(f"\nWhat the {NAMES[task['agent']]} says (not verified):\n  " + report["claim"].replace("\n", "\n  "))
    if report["false_claims"]:
        print(f"\nWARNING: it says it worked on {', '.join(report['false_claims'])}, but the change above does not.")


def choose(engine: Engine) -> str:
    projects = engine.projects()
    for number, project in enumerate(projects, start=1):
        print(f"  {number}. {project['title']}")
    while True:
        answer = input("Type a project's number, or a name for a new one: " if projects else "Name your project: ").strip()
        if answer.isdigit() and 1 <= int(answer) <= len(projects):
            return projects[int(answer) - 1]["name"]
        try:
            return engine.start_project(answer)
        except Refused as error:
            print(error)


def plan(engine: Engine, name: str) -> None:
    written = engine.project(name)["plan"]
    while True:
        if written:
            print(f"\n{written}\n")
        message = input("Type yes to approve this plan, or say what to change: " if written else "What should it do? ").strip()
        if written and message.lower() == "yes":
            try:
                engine.approve_plan(name)
                return
            except Refused as error:
                print(f"\n{error}")
        elif message:
            written, _ = engine.brainstorm(name, message)


def steps(engine: Engine, name: str, request: str = "") -> None:
    saved = engine.project(name)["draft"]
    drafted, problems = (saved["steps"], saved["problems"]) if saved and not request else engine.draft(name, request)
    while True:
        show_steps(drafted)
        if problems:
            print("\nThese steps can't be used yet:\n" + "\n".join(f"  - {problem}" for problem in problems))
        else:
            print("\nRead the checks and the sample screen. The AI worked them out, and it can be wrong. The agents are judged by them.")
        print("To change one step, type its number and what to change, such as: 2 ask for the name first" + ("\nTo leave one out, type drop and its number, such as: drop 2" if len(drafted) > 1 else ""))
        answer = input("Press Enter to try again, or say what to change: " if problems else "Type yes to start, or say what to change: ").strip()
        if answer.lower() == "yes" and not problems:
            engine.approve_steps(name, drafted)
            return
        one, drop = re.fullmatch(r"(\d+)\W* (.+)", answer), re.fullmatch(r"drop (\d+)", answer.lower())
        if drop and 1 <= int(drop[1]) <= len(drafted) > 1:
            drafted, problems = engine.drop_step(name, int(drop[1]))
        elif one and 1 <= int(one[1]) <= len(drafted):
            drafted, problems = engine.change_step(name, drafted, int(one[1]), one[2])
        else:
            request = f"{request}\n{answer}".strip()
            drafted, problems = engine.draft(name, request)


def send_back(engine: Engine, task: dict, why: str) -> None:
    """Without a check for it, nobody would notice if the agent only said that it fixed the problem."""
    wrong = ""
    while checks := engine.checks_for(task["id"], why, wrong):
        print("\nTo prove the fix, this must work too:")
        show_checks(checks)
        wrong = input("Type yes to add it, say what is wrong with it, or press Enter to go on without it: ").strip()
        if wrong.lower() == "yes":
            break
        if not wrong:
            checks = []
            break
    engine.reject(task["id"], why, checks)


def decide(engine: Engine, task: dict) -> None:
    show_report(task)
    if task["state"] == "needs you":
        answer = input("\nType yes to accept, no to reject, or say what to change: ").strip()
        if answer.lower() == "yes":
            engine.accept(task["id"])
        elif answer.lower() == "no":
            engine.reject(task["id"])
        elif answer:
            send_back(engine, task, answer)
        return
    if task["report"].get("asks"):
        choices = {"new": engine.replace, "old": engine.again, "skip": engine.skip}
        print("\nSomething from an earlier step is different now. That can be what you want, or a mistake. You can type:\n  new       the new way is right, so the old checks stop counting\n"
              "  old       the old way is right, so the agent tries again\n  skip      leave this out\nOr say what to do instead, which also keeps the old way.")
    else:
        choices = {"smaller": engine.smaller, "again": engine.again, "skip": engine.skip}
        if suspects := task["report"]["suspects"]:
            print(f"\nFailed every time: {', '.join(map(str, suspects))}. Work out the answer yourself, because the check may be the mistake.")
        print("\nThe agent could not get this right. You can type:\n  smaller   split it into smaller tasks\n  again     let the agent try again\n"
              "  wrong 1   remove check 1, if it is wrong or out of date\n  skip      leave this out\nOr say what to do differently.")
    answer = input("> ").strip()
    wrong = re.fullmatch(r"wrong (\d+)", answer.lower())
    if wrong:
        engine.drop_check(task["id"], int(wrong[1]) - 1)
    elif answer.lower() in choices:
        choices[answer.lower()](task["id"])
    elif answer:
        engine.reject(task["id"], answer)  # The checks that fail now will prove the fix.


def build(engine: Engine, name: str) -> None:
    """Work through every open task, asking the player whenever something needs a decision."""
    while waiting := [task for task in engine.tasks(name) if task["state"] in OPEN]:
        try:
            if waiting[0]["state"] != "waiting":
                decide(engine, waiting[0])
                continue
            if not engine.project(name)["allowed"]:
                print(f"\n{PERMISSION}")
                if input("Type yes to allow this project to run code: ").strip().lower() != "yes":
                    sys.exit("Nothing was run. Your plan is saved.")
                engine.allow(name)
            engine.work(name)
        except Refused as error:
            print(f"\n{error}")


def play(engine: Engine) -> None:
    name = choose(engine)
    if not engine.project(name)["approved"]:
        plan(engine, name)
    if not engine.tasks(name) or engine.project(name)["draft"]:
        steps(engine, name)
    while True:
        build(engine, name)
        print(f"\nNothing is waiting. The project is in {engine.code(name).root}")
        answer = input("Say what to add or fix next, type undo to take back the last change, or press Enter to stop: ").strip()
        if not answer:
            return
        if answer.lower() == "undo":
            try:
                print(f"Undone: {engine.undo(name)}")
            except Refused as error:
                print(error)
        else:
            steps(engine, name, answer)


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m engine", description="Build a small Python project with AI agents that run on this computer.")
    parser.add_argument("--model", default=ollama.DEFAULT_MODEL)
    parser.add_argument("--folder", type=Path, default=FOLDER, help="where projects are saved (default: my_office)")
    args = parser.parse_args()
    progress = Progress()
    try:
        ollama.check_ready(args.model)
        with contextlib.closing(claim(args.folder)):
            play(Engine(args.folder, args.model, partial(ollama.chat, on_text=progress.add), progress.event))
    except (Refused, ollama.ModelError) as error:
        sys.exit(f"\n{error}")
    except (KeyboardInterrupt, EOFError):
        print("\nStopped. Your work is saved. Run the same command to continue.")


if __name__ == "__main__":
    main()
