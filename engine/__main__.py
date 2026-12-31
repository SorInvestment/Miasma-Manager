"""A simple terminal front end for the engine: python -m engine"""
import argparse
import re
import sys
from functools import partial
from pathlib import Path

from . import ollama
from .agent import NAMES
from .core import PERMISSION, Engine
from .project import Refused
from .review import describe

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


def show_steps(steps: list[dict]) -> None:
    for number, step in enumerate(steps, start=1):
        print(f"\nStep {number}: {step['title']}  ({NAMES[step['agent']]}, {', '.join(step['files'])})\n  {step['goal']}\n  Done when:")
        for check in step["checks"]:
            print(f"    - {describe(check)}")


def show_report(task: dict) -> None:
    """The real difference and test results come first. What the agent says comes last."""
    report = task["report"]
    print(f"\n=== {task['title']} ===\n\n{report['difference'] or 'No files changed.'}\n")
    for key in ("added", "changed", "removed", "other"):
        if report["changes"][key]:
            print(f"{'Also' if key == 'other' else key.capitalize()}: {', '.join(report['changes'][key])}")
    print("\nChecks:" if report["checks"] else "\nNot tested. This task has no checks.")
    for number, check in enumerate(report["checks"], start=1):
        print(f"  {'FAIL' if check['problem'] else 'pass'} {number}. {check['name']}{'  (from an earlier step)' if check['earlier'] else ''}")
        if check["problem"]:
            print("       " + check["problem"].replace("\n", "\n       "))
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
    answer = input("Type a project's number, or a name for a new one: " if projects else "Name your project: ").strip()
    if answer.isdigit() and 1 <= int(answer) <= len(projects):
        return projects[int(answer) - 1]["name"]
    return engine.start_project(answer)


def plan(engine: Engine, name: str) -> None:
    written, message = engine.project(name)["plan"], ""
    if not written:
        message = input("What should it do? ")
    while True:
        if message:
            written, problems = engine.brainstorm(name, message)
            print("".join(f"\nThis plan is not complete: {problem}" for problem in problems))
        print(f"\n{written}\n")
        message = input("Type yes to approve this plan, or say what to change: ").strip()
        if message.lower() == "yes":
            engine.approve_plan(name)
            return


def steps(engine: Engine, name: str, request: str = "") -> None:
    while True:
        drafted, problems = engine.draft(name, request)
        show_steps(drafted)
        if problems:
            print("\nThese steps can't be used yet:\n" + "\n".join(f"  - {problem}" for problem in problems))
            answer = input("\nSay what to change, or press Enter to try again: ").strip()
        else:
            print("\nRead the checks. The AI worked out these answers, and it can be wrong. The agents are judged by them.")
            answer = input("Type yes to start, or say what to change: ").strip()
            if answer.lower() == "yes":
                engine.approve_steps(name, drafted)
                return
        request = f"{request}\n{answer}".strip()


def send_back(engine: Engine, task: dict, why: str) -> None:
    """Without a check for it, nobody would notice if the agent only said that it fixed the problem."""
    problem = why
    while checks := engine.checks_for(task["id"], problem):
        print("\nTo prove the fix, this must work too:\n" + "\n".join(f"  - {describe(check)}" for check in checks))
        answer = input("Type yes to add it, say what is wrong with it, or press Enter to go on without it: ").strip()
        if answer.lower() == "yes":
            break
        if not answer:
            checks = []
            break
        problem = f"{why}\nYour last check was wrong: {describe(checks[0])}. {answer}"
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
    for number in task["report"]["suspects"]:
        print(f"\nCheck {number} got the same answer every time. Work it out yourself, because the check may be the mistake.")
    print("\nThe agent could not get this right. You can type:\n  smaller   split it into smaller tasks\n  again     let the agent try again\n"
          "  wrong 1   remove check 1, if it is wrong or out of date\n  skip      leave this out\nOr say what to do differently.")
    answer = input("> ").strip()
    wrong = re.fullmatch(r"wrong (\d+)", answer.lower())
    if wrong:
        engine.drop_check(task["id"], int(wrong[1]) - 1)
    elif answer.lower() in ("smaller", "again", "skip"):
        getattr(engine, answer.lower())(task["id"])
    elif answer:
        send_back(engine, task, answer)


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
    if not engine.tasks(name):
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
        if args.model not in ollama.installed():
            sys.exit(f"Download the model first:\n  ollama pull {args.model}")
        play(Engine(args.folder, args.model, partial(ollama.chat, on_text=progress.add), progress.event))
    except (Refused, ollama.ModelError) as error:
        sys.exit(f"\n{error}")
    except (KeyboardInterrupt, EOFError):
        print("\nStopped. Your work is saved. Run the same command to continue.")


if __name__ == "__main__":
    main()
