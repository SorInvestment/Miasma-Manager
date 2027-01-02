"""One big project, from a long wish to a finished page: twelve things, built in parts, with the team working alone on each part.

Nobody answers while the team works. Afterward, every step that passed is accepted, and checks that the agents never see decide
which of the twelve things the page really does. Everything is saved after each step, so the same command goes on where it stopped.
"""
import contextlib
import json
import time
from collections.abc import Callable
from pathlib import Path

from engine import shift
from engine.core import Engine, claim

from .changes import SETS, judge

WISHES = ["tracker-empty", "tracker-count", "tracker-games", "tracker-budget", "tracker-biggest", "tracker-average", "tracker-careful", "tracker-reset", "tracker-undo", "tracker-only", "tracker-oldest", "tracker-note"]
CHANGES = {change.id: change for changes in SETS.values() for change in changes if change.id in WISHES}
IDEA = "I want to track my expenses in a list. It should do all of this:\n" + "\n".join(f"- {CHANGES[name].goal}" for name in WISHES)


def plan(engine: Engine, name: str) -> None:
    engine.brainstorm(name, IDEA)
    if engine.start(name) != "tracker":
        engine.switch(name, "tracker")
    engine.approve_plan(name)
    engine.allow(name)


def build_part(engine: Engine, name: str, without: list[str]) -> None:
    """Steps without a check are left out, because nobody is there to pick one. The report names them."""
    if not engine.project(name)["draft"]:
        engine.draft(name, part=True)
    steps = [step for step in engine.project(name)["draft"]["steps"] if step["checks"]]
    without += [step["goal"] for step in engine.project(name)["draft"]["steps"] if not step["checks"] and step["goal"] not in without]
    if steps:
        engine.approve_steps(name, steps)
    else:
        engine.forget(name)
        engine.skip_part(name)


def decide(engine: Engine, name: str) -> None:
    """Accept what passed, in order. If something from before is different now, the old way is right, because no wish changes it. One more try, then it is left out."""
    while (task := engine.next_step(name)) and task["state"] != "waiting":
        if task["state"] == "needs you":
            engine.accept(task["id"])
        elif task["report"]["asks"] and not task["report"].get("again"):
            engine.again(task["id"])
        else:
            engine.skip(task["id"])


def build(folder: Path, model: str, chat: Callable, listen: Callable = lambda event: None) -> dict:
    with contextlib.closing(claim(folder)):
        engine, spent, unchecked = Engine(folder, model, chat, listen), folder / "seconds.json", folder / "without_check.json"
        name = next((project["name"] for project in engine.projects()), None) or engine.start_project("Project")
        before, began = json.loads(spent.read_text()) if spent.exists() else 0, time.monotonic()
        without = json.loads(unchecked.read_text(encoding="utf-8")) if unchecked.exists() else []

        def save() -> None:
            spent.write_text(json.dumps(round(before + time.monotonic() - began)))
            unchecked.write_text(json.dumps(without), encoding="utf-8")
        try:
            if not engine.project(name)["approved"]:
                plan(engine, name)
            while True:
                save()  # Also after every step, because nothing is saved below if the computer turns off.
                decide(engine, name)
                if engine.next_step(name):
                    if not engine.project(name)["shift"]:
                        engine.start_shift(name)
                    engine.go_on(name)
                elif engine.project(name)["draft"] or engine.next_part(name) or len(engine.tasks(name)) == 1:
                    build_part(engine, name, without)
                else:
                    break
        finally:
            save()
        files, tasks = engine.code(name).files(), engine.tasks(name)[1:]
        return {
            "model": model, "parts": len(engine.milestones(name)), "features": len(shift.features(engine.project(name)["plan"])), "seconds": json.loads(spent.read_text()), "without": without,
            "steps": [{"title": task["title"], "state": task["state"], "changed": bool(engine.answers(task["id"])), "fixes": max(0, len(engine.answers(task["id"])) - 1), "checks": [check["kind"] for check in task["checks"]], "goal": task["goal"]} for task in tasks],
            "wishes": {wish: judge(CHANGES[wish], files) for wish in WISHES}, "page": files,
        }


def project_report(result: dict) -> str:
    done = [step for step in result["steps"] if step["state"] == "done" and step["changed"]]
    same = [step for step in result["steps"] if step["state"] == "done" and not step["changed"]]
    right = [wish for wish, problem in result["wishes"].items() if not problem]
    lines = [
        "", "## A big project", "",
        f"`{result['model']}` built a page from one long wish with {len(WISHES)} things in it. The team worked alone on each part, and every step that passed was accepted. \"Changed nothing\" means that the page passed the checks of a step before anyone did it. \"Without a check\" are things that the team never tried, because the Manager found no way to test them.", "",
        "| Parts | Steps | Accepted | Changed nothing | Stuck | Without a check | Things that really work | Time |", "|---|---|---|---|---|---|---|---|",
        f"| {result['parts'] or 1} | {len(result['steps'])} | {len(done)} | {len(same)} | {len(result['steps']) - len(done) - len(same)} | {len(result['without'])} | {len(right)} of {len(WISHES)} | {result['seconds'] / 60:.0f} min |", "",
        "| What was asked for | Result |", "|---|---|", *(f"| {CHANGES[wish].title} | {'works' if not problem else problem.replace('|', '/')} |" for wish, problem in result["wishes"].items()), "",
        "| Step | Result | Fixes |", "|---|---|---|", *(f"| {step['title'].replace('|', '/')} | {step['state'] if step['changed'] or step['state'] != 'done' else 'changed nothing'} | {step['fixes']} |" for step in result["steps"]), "",
        *(["Without a check:", *(f"- {goal}" for goal in result["without"]), ""] if result["without"] else []),
    ]
    return "\n".join(lines)
