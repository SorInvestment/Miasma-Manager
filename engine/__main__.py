"""A simple terminal front end for the engine: python -m engine"""
import argparse
import contextlib
import re
import sys
from functools import partial
from pathlib import Path

from . import ollama, shift
from .agent import NAMES
from .awake import awake
from .core import PAGE_PERMISSION, PERMISSION, Engine, claim
from .features import COUNTS, DOES, NO_NUMBER, SAME, WORKS
from .kinds import LINES, MORE
from .manager import open_ended
from .project import Refused
from .review import describe, shorten
from .starts import STARTS, TERMINAL

FOLDER = Path(__file__).parent.parent / "my_office"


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
            if lost := engine.lost(name):
                print("You said this, but not all of it is in the plan. If it matters, say so again:\n" + "\n".join(f"  - {line}" for line in lost) + "\n")
            now = engine.start(name)
            if now in STARTS:
                print(f"It runs as a page in your browser. It starts from {STARTS[now].title}, which works already:\n" + "\n".join(f"  - {line}" for line in STARTS[now].already))
                print(f"Before you start: {STARTS[now].careful}")
            else:
                print("It runs in a terminal window, in Python.")
            others = [f"  switch {other}: {STARTS[other].title if other in STARTS else 'a program in a terminal window'}" for other in (*STARTS, TERMINAL) if other != now]
            print("To start from something else, type one of these:\n" + "\n".join(others) + "\n")
        message = input("Type yes to approve this plan, or say what to change: " if written else "What should it do? ").strip()
        if written and message.lower() == "yes":
            try:
                engine.approve_plan(name)
                return
            except Refused as error:
                print(f"\n{error}")
        elif written and re.fullmatch(rf"switch ({'|'.join((*STARTS, TERMINAL))})", message.lower()):
            written, _ = engine.switch(name, message.lower().split()[1])
        elif message:
            written, _ = engine.brainstorm(name, message)


def pick_kind(kinds: dict[str, str]) -> tuple[str, dict]:
    """A check for a page that the player picks. The engine says so if an answer doesn't fit the page."""
    for number, text in enumerate(kinds.values(), start=1):
        print(f"  {number}. {text}")
    while not (answer := input("Type the number of what to check: ").strip()).isdigit() or not 1 <= int(answer) <= len(kinds):
        pass
    kind = list(kinds)[int(answer) - 1]

    def ask(question: str) -> str:
        return input(f"{question} ").strip()

    if kind in MORE:
        about = {}
        for name, (question, answer) in MORE[kind].asks.items():
            if isinstance(answer, list):
                question += f" Type one of these: {', '.join(answer)}."
            about[name] = ask(question if question.endswith(("?", ".")) or answer == LINES else f"{question}:")
        return kind, about
    if kind == "total":
        about = {"field": ask("Which number, such as Amount?")}
        each = ask("Also separately for each of something, such as Category? Press Enter for no.")
        return kind, about | ({"each": each} if each else {})
    if kind == "order":
        return kind, {"field": ask("Sorted by what, such as Date?"), "first": "low" if ask("Type low if the lowest or oldest stands at the top, or press Enter for the highest or newest.").lower() == "low" else "high"}
    if kind == "refuse":
        return kind, {"field": ask("Which field, such as Amount?"), "wrong": ask(f"Type a wrong value for it, or press Enter if an empty field is wrong. If nothing can be added twice, type: {SAME}")}
    if kind == "field":
        new = {"name": ask("What is the new field called?"), "type": ask("What goes in there? Type text, number, date, or choice.").lower()}
        return kind, {"new": new | ({"choices": [one.strip() for one in ask("Its choices, such as Cash, Card:").split(",") if one.strip()]} if new["type"] == "choice" else {})}
    if kind == "choice":
        return kind, {"field": ask("Which field, such as Category?"), "choice": ask("What is the new choice called?")}
    if kind == "words":
        about = {"words": ask("Which words?"), "when": ask("When does it show them? Type empty (an empty list), entries (three entries), total (the total is above a limit), entry (one entry is above a limit), or before, today, or after (the date of an entry, seen from today).").lower()}
        return kind, about | ({"limit": ask("What is the limit?")} if about["when"] in ("total", "entry") else {})
    if kind == "button":
        about = {"button": ask("What is on the button?"), "does": ask(f"What does it do? Type {', '.join(f'{name} ({what})' for name, what in DOES.items())}.").lower()}
        if about["does"] == "sort":
            about |= {"field": ask("Sorted by what, such as Date?"), "first": "low" if ask("Type low if the lowest or oldest stands at the top, or press Enter for the highest or newest.").lower() == "low" else "high"}
        if about["does"] == "only":
            about |= {"field": ask("By which field, such as Category?"), "choice": ask("Which choice stays in the list, such as Food?")}
        return kind, about
    if kind == "result":
        about = {"label": ask("Which words stand next to it on the page?"), "works": ask(f"What does it work out? Type {', '.join(f'{name} ({what})' for name, what in WORKS.items())}.").lower()}
        if about["works"] not in NO_NUMBER:
            about["field"] = ask("Of which number, such as Amount?")
        if about["works"] == "top":
            about["each"] = ask("Which field has the choices, such as Category?")
        about["counts"] = ask(f"Which entries count? Type {', '.join(f'{name} ({what})' for name, what in COUNTS.items())}.").lower()
        return kind, about | ({"by": ask("By which field, such as Category?"), "choice": ask("Which choice, such as Food?")} if about["counts"] == "choice" else {})
    return kind, {}


def steps(engine: Engine, name: str, request: str = "", part: bool = False) -> bool:
    """Returns whether the team should do them alone."""
    saved = engine.project(name)["draft"]
    drafted, problems = (saved["steps"], saved["problems"]) if saved and not request else engine.draft(name, request, part)
    part = part or bool((engine.project(name)["draft"] or {}).get("milestone"))
    page = engine.project(name)["kind"] == "page"
    while True:
        show_steps(drafted)
        if problems:
            print("\nThese steps can't be used yet:\n" + "\n".join(f"  - {problem}" for problem in problems))
        else:
            print(f"\nRead the checks{'' if page else ' and the sample screen'}. The AI {'picked' if page else 'worked'} them{'' if page else ' out'}, and it can be wrong. The agents are judged by them.")
        if page:
            print("To pick another check for a step, type check and its number, such as: check 1")
        print("To change one step, type its number and what to change, such as: 2 ask for the name first" + ("\nTo leave one out, type drop and its number, such as: drop 2" if len(drafted) > 1 else ""))
        if not problems and len(drafted) > 1:
            print("To let the team do all steps while you are away, type alone. Nothing changes in your project until you have looked at each one. Plug the laptop in, and leave it open.")
        answer = input("Press Enter to try again, or say what to change: " if problems else "Type yes to start, or say what to change: ").strip()
        if answer.lower() in ("yes", "alone") and not problems:
            engine.approve_steps(name, drafted)
            return answer.lower() == "alone"
        one, drop = re.fullmatch(r"(\d+)\W* (.+)", answer), re.fullmatch(r"drop (\d+)", answer.lower())
        other = re.fullmatch(r"check (\d+)", answer.lower()) if page else None
        if other and 1 <= int(other[1]) <= len(drafted):
            try:
                drafted, problems = engine.pick_check(name, int(other[1]), *pick_kind(STARTS[engine.start(name)].kinds))
            except Refused as error:
                print(f"\n{error}")
        elif drop and 1 <= int(drop[1]) <= len(drafted) > 1:
            drafted, problems = engine.drop_step(name, int(drop[1]))
        elif one and 1 <= int(one[1]) <= len(drafted):
            drafted, problems = engine.change_step(name, drafted, int(one[1]), one[2])
        else:
            request = f"{request}\n{answer}".strip()
            drafted, problems = engine.draft(name, request, part)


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


def build(engine: Engine, name: str, alone: bool = False) -> None:
    """Work through every open task, asking the player whenever something needs a decision."""
    while task := engine.next_step(name):
        try:
            if engine.project(name)["shift"]:
                with awake():
                    engine.go_on(name)
                continue
            if task["state"] != "waiting":
                decide(engine, task)
                continue
            if not engine.project(name)["allowed"]:
                print(f"\n{PAGE_PERMISSION if engine.project(name)['kind'] == 'page' else PERMISSION}")
                if input("Type yes to allow this project to run code: ").strip().lower() != "yes":
                    sys.exit("Nothing was run. Your plan is saved.")
                engine.allow(name)
            if alone:
                alone = False
                engine.start_shift(name)
                continue
            engine.go_on(name)
        except Refused as error:
            print(f"\n{error}")


def play(engine: Engine) -> None:
    name, alone = choose(engine), False
    if not engine.project(name)["approved"]:
        plan(engine, name)
    if all(task["state"] == "start" for task in engine.tasks(name)) or engine.project(name)["draft"]:
        alone = steps(engine, name)
    while True:
        build(engine, name, alone)
        alone = False
        print(f"\nNothing is waiting. The project is in {engine.code(name).root}")
        page = engine.project(name)["kind"] == "page"
        if page:
            print("Open the page in the office to use it with what you entered. Type save to make one file of it that opens with a double-click.")
        if part := engine.next_part(name):
            print("The next part of your plan:\n" + "\n".join(f"  - {feature}" for feature in part["features"]))
            if input("Type yes to plan it now, or press Enter to leave it for later: ").strip().lower() == "yes":
                alone = steps(engine, name, part=True)
                continue
        answer = input("Say what to add or fix next, type undo to take back the last change, or press Enter to stop: ").strip()
        if not answer:
            return
        if page and answer.lower() == "save":
            print(f"Saved as {engine.export(name)}. It works without this app and starts empty. It is no longer locked in then: like any page you open, it could use the internet.")
        elif answer.lower() == "undo":
            try:
                print(f"Undone: {engine.undo(name)}")
            except Refused as error:
                print(error)
        else:
            alone = steps(engine, name, answer)


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m engine", description="Build a small Python program, or a project with its own page, with AI agents that run on this computer.")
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
