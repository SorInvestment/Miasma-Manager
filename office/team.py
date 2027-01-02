"""The AI team: runs the engine in the background, so closing the page never stops the work."""
import threading
import time
import traceback
from collections.abc import Callable
from functools import partial
from pathlib import Path

from engine import ollama, shift
from engine.awake import awake
from engine.core import BUSY, PAGE_PERMISSION, PERMISSION, Engine
from engine.features import COUNTS, DOES, WORKS
from engine.manager import SCREEN, open_ended, plan_problems
from engine.project import Refused
from engine.review import describe, shorten
from engine.runner import NOTHING_LEFT
from engine.starts import STARTS, TERMINAL

ANYTIME = ("look", "agent", "stop", "save_page")
IN_TURN = ("open", "new", "plan", "approve", "steps", "change", "rewrite", "drop", "build", "allow", "work", "decide", "wrong", "problem", "prove", "send", "forget", "undo", "try_out", "switch", "pick", "open_page", "show_wrong", "export", "part", "skip_part")
CHOICES = ("accept", "reject", "again", "replace", "skip", "smaller")
START_LIST = {
    name: {"title": start.title, "already": start.already, "careful": start.careful, "kinds": start.kinds, "asks": {kind: {part: list(ask) for part, ask in more.asks.items()} for kind, more in start.more.items()}} for name, start in STARTS.items()
} | {TERMINAL: {"title": "a program in a terminal window", "already": [], "careful": "", "kinds": {}, "asks": {}}}


class Stopped(Exception):
    """The player pressed Stop."""


class Team:
    def __init__(self, folder: Path, chat: Callable = ollama.chat) -> None:
        self.model = chat
        self.engine = Engine(folder, chat=self.chat)
        self.clicking = threading.Lock()
        self.job = None
        self.trouble = ""
        events = self.engine.events()
        self.opened = events[-1]["project"] if events else None
        # A shift that was cut off goes on from the last finished step.
        if working := next((project["name"] for project in self.engine.projects() if project["shift"]), None):
            self.opened = working
            self.start(self.alone, working, planning=False)

    # ---------- working in the background ----------

    def chat(self, name: str, messages: list[dict], **options) -> ollama.Reply:
        """Pass a question on to the model, and keep what it writes so the player can read along."""
        self.job["text"] = ""
        return self.model(name, messages, on_text=self.hear, **options)

    def hear(self, text: str) -> None:
        if self.job["stopping"]:
            raise Stopped
        self.job["text"] += text

    def start(self, work: Callable, *values, planning: bool = True) -> None:
        self.job = {"planning": planning, "since": time.monotonic(), "text": "", "stopping": False}
        threading.Thread(target=self.run, args=(partial(work, *values),), daemon=True).start()

    def run(self, work: Callable) -> None:
        try:
            work()
        except Stopped:
            self.trouble = "You stopped it. Start again when you are ready."
            if self.engine.project(self.opened)["shift"]:
                self.engine.end_shift(self.opened, "You stopped the shift.")
        except (Refused, ollama.ModelError) as error:
            self.trouble = str(error)
        except Exception:
            traceback.print_exc()
            self.trouble = "Something went wrong inside the office. The terminal window it was started from shows what."
        finally:
            self.job = None

    def carry_on(self, project: str) -> None:
        """Go straight on to the next task, unless the player has to decide something first."""
        following, known = self.engine.next_step(project), self.engine.project(project)
        if following and following["state"] == "waiting" and known["allowed"]:
            self.start(self.alone if known["shift"] else self.engine.go_on, project, planning=False)

    def alone(self, project: str) -> None:
        with awake():
            ollama.check_ready(self.engine.model)
            self.engine.go_on(project)

    # ---------- what the player can do ----------

    def do(self, action: str, body: dict) -> dict | None:
        if action in ANYTIME:
            return getattr(self, action)(**body)
        if action not in IN_TURN:
            raise Refused("There is nothing by that name.")
        with self.clicking:
            if self.job:
                raise Refused("Someone is already working. They take turns.")
            if "project" in body:
                self.engine.project(body["project"])
                self.opened = body["project"]
            self.trouble = ""
            return getattr(self, action)(**body)

    def typed(self, text: str) -> str:
        """What the player wrote. Make sure the model can answer first, because otherwise they would have to type it again."""
        if not text.strip():
            raise Refused("Type something first.")
        ollama.check_ready(self.engine.model)
        return text.strip()

    def look(self) -> None:
        """Only see how things stand."""

    def stop(self) -> None:
        if job := self.job:
            job["stopping"] = True

    def open(self, project: str) -> None:
        """Put a project on the screen. Opening it is all there is to do."""

    def new(self, title: str, text: str) -> None:
        idea = self.typed(text)
        self.opened = self.engine.start_project(title)
        self.start(self.engine.brainstorm, self.opened, idea)

    def plan(self, project: str, text: str) -> None:
        self.start(self.engine.brainstorm, project, self.typed(text))

    def switch(self, project: str, start: str) -> None:
        """Let it start from another page, or run in the terminal."""
        ollama.check_ready(self.engine.model)
        self.start(self.engine.switch, project, start)

    def approve(self, project: str) -> None:
        self.engine.approve_plan(project)
        self.start(self.engine.draft, project)

    def steps(self, project: str, text: str = "") -> None:
        """Ask for steps: for a new plan, for a change to a finished project, or again with more to go on."""
        last = self.engine.project(project)["draft"] or {}
        request = "\n".join(filter(None, [last.get("request"), text and self.typed(text)]))
        self.start(partial(self.engine.draft, part=bool(last.get("milestone"))), project, request)

    def change(self, project: str, step: int, text: str) -> None:
        self.start(self.engine.change_step, project, self.drafted(project), step, self.typed(text))

    def rewrite(self, project: str, step: int, text: str) -> None:
        self.engine.rewrite_step(project, step, text)

    def drop(self, project: str, step: int) -> None:
        self.engine.drop_step(project, step)

    def build(self, project: str, alone: bool = False, more: bool = False) -> None:
        """Queue the steps. Then start, let the team work alone, or plan the next part first."""
        self.engine.approve_steps(project, self.drafted(project))
        if more:
            self.part(project)
        else:
            self.work(project, alone)

    def part(self, project: str) -> None:
        ollama.check_ready(self.engine.model)
        self.start(partial(self.engine.draft, part=True), project)

    def skip_part(self, project: str) -> None:
        self.engine.skip_part(project)

    def drafted(self, project: str) -> list[dict]:
        draft = self.engine.project(project)["draft"]
        if not draft:
            raise Refused("There are no steps to read.")
        return draft["steps"]

    def allow(self, project: str, alone: bool = False) -> None:
        self.engine.allow(project)
        self.work(project, alone)

    def work(self, project: str, alone: bool = False) -> None:
        if alone and self.engine.project(project)["allowed"]:
            self.engine.start_shift(project)
        self.carry_on(project)

    def decide(self, project: str, task: int, choice: str) -> None:
        if choice not in CHOICES:
            raise Refused("There is nothing by that name.")
        getattr(self.engine, choice)(task)
        self.carry_on(project)

    def wrong(self, project: str, task: int, check: int) -> None:
        self.engine.drop_check(task, check)

    def problem(self, project: str, task: int, text: str) -> None:
        """Say what is wrong. Finished work needs a new check first, and so does a new check that is wrong itself."""
        found = self.engine.task(task)
        if found["state"] == "stopped":  # The checks that fail now will prove the fix.
            self.engine.reject(task, self.typed(text))
            self.carry_on(project)
        elif found["draft"] and found["draft"]["checks"]:
            self.start(self.engine.checks_for, task, found["draft"]["why"], self.typed(text))
        else:
            self.start(self.engine.checks_for, task, self.typed(text))

    def prove(self, project: str, task: int, text: str, screen: bool) -> None:
        self.engine.prove(task, text, screen)

    def pick(self, project: str, kind: str, about: dict, step: int | None = None, task: int | None = None) -> None:
        """Judge a drafted step, or the fix for a problem, by the kind of check that the player picked."""
        if task is None:
            self.engine.pick_check(project, step, kind, about)
        else:
            self.engine.pick_proof(task, kind, about)

    def open_page(self, project: str) -> dict:
        return {"opened": self.engine.open_page(project)}

    def save_page(self, project: str, saved: dict) -> None:
        """Keep what the player enters on their page, even while the team works."""
        self.engine.save_page(project, saved)

    def show_wrong(self, project: str, saved: dict, now: int, steps: list[dict], words: str, shown: bool) -> None:
        self.engine.show_wrong(project, saved, now, steps, words, shown)

    def export(self, project: str) -> dict:
        return {"file": str(self.engine.export(project))}

    def send(self, project: str, task: int, proof: bool) -> None:
        """Send work back, with or without the new check that proves the fix."""
        draft = self.engine.task(task)["draft"]
        if not draft:
            raise Refused("Say what is wrong first.")
        self.engine.reject(task, draft["why"], draft["checks"] if proof else [])
        self.carry_on(project)

    def forget(self, project: str) -> None:
        self.engine.forget(project)

    def undo(self, project: str) -> None:
        self.engine.undo(project)

    def try_out(self, project: str, typed: list[str], seed: int) -> dict:
        return {"tried": self.engine.try_out(project, typed, seed)}

    # ---------- what the player sees ----------

    def agent(self, agent: str) -> dict:
        """Everything on record about one agent."""
        titles = {project["name"]: project["title"] for project in self.engine.projects()}
        keep = ("title", "state", "tries", "model")
        return {"record": [{**{key: task[key] for key in keep}, "project": titles[task["project"]], "answers": task["answers"]} for task in self.engine.record(agent)]}

    def status(self) -> dict:
        job = self.job
        return {
            "model": self.engine.model, "trouble": self.trouble, "starts": START_LIST, "does": DOES, "works": WORKS, "counts": COUNTS,
            "busy": {"text": job["text"], "seconds": int(time.monotonic() - job["since"]), "stopping": job["stopping"]} if job else None,
            "projects": [{**{key: project[key] for key in ("name", "title", "done")}, "folder": str(self.engine.code(project["name"]).root)} for project in self.engine.projects()],
            "open": self.details(self.opened, bool(job and job["planning"])) if self.opened else None,
        }

    def details(self, name: str, planning: bool) -> dict:
        project, tasks = self.engine.project(name), self.engine.tasks(name)
        draft, plan, page = project["draft"], project["plan"], project["kind"] == "page"
        working = next((task for task in tasks if task["state"] in BUSY), None) or self.engine.next_step(name)
        parts = self.engine.milestones(name)
        following = self.engine.next_part(name)
        asks = (plan and not project["approved"]) or draft or any(task["draft"] for task in tasks)
        return {
            **{key: project[key] for key in ("name", "title", "plan")}, "allowed": bool(project["allowed"]), "approved": bool(project["approved"]),
            "page": page, "start": self.engine.start(name), "permission": PAGE_PERMISSION if page else PERMISSION, "form": known_form(tasks, draft) if page else [],
            "problems": plan_problems(plan) if plan else [], "lost": self.engine.lost(name), "shift": bool(project["shift"]), "current": working and working["id"], "most_alone": shift.MOST_ALONE,
            "part": following and {"features": following["features"], "number": parts.index(following) + 1, "of": len(parts)},
            "draft": {"problems": draft["problems"], "steps": [readable(step, plan) for step in draft["steps"]]} if draft else None,
            "tasks": [
                {**{key: task[key] for key in ("id", "state", "note", "tries")}, **readable(task, plan), "report": task["report"] and read_report(task),
                 "needing": [other["title"] for other in shift.needing(task["id"], tasks)],
                 "draft": task["draft"] and {"why": task["draft"]["why"], "checks": in_words(task["draft"]["checks"])}}
                for task in tasks
            ],
            "people": self.engine.agents(name) | {
                "manager": "working" if planning else "needs you" if asks else "idle",
                "reviewer": "in review" if any(task["state"] == "in review" for task in tasks) else "idle",
            },
            "program": self.engine.program(name)[0], "folder": str(self.engine.code(name).root),
            "undo": next((task["title"] for task in reversed(tasks) if task["saved"] and task["state"] in ("done", "kept")), None),
            "history": self.engine.history(name),
        }


def known_form(tasks: list[dict], draft: dict | None) -> list[dict]:
    """The fields of a page, for picking a check. They come from its latest check, with the fields that steps add."""
    checks = [check for step in [*tasks, *(draft["steps"] if draft else [])] if step.get("state") not in ("rejected", "skipped", "undone") for check in step["checks"] if "form" in check]
    if not checks:
        return []
    form = checks[-1]["form"]
    return form + [check["new"] for check in checks if "new" in check and check["new"]["name"] not in {field["name"] for field in form}]


def in_words(checks: list[dict]) -> list[str]:
    return shorten(list(map(describe, checks)))


def readable(step: dict, plan: str) -> dict:
    """A step the way the player reads it: the goal, then a sample screen or a list of checks."""
    goal, _, screen = step["goal"].replace(f"\n\nThe approved plan:\n\n{plan}", "").partition(f"\n\n{SCREEN}\n")
    differs = open_ended(step)
    if differs and step.get("report"):  # What the real program showed is better than an example.
        screen = next((check["screen"] for check in step["report"]["checks"] if check["screen"] and not check["problem"]), screen).replace(NOTHING_LEFT, "").strip()
    return {"title": step["title"], "agent": step["agent"], "files": step["files"], "goal": goal, "screen": screen, "differs": differs, "checks": in_words(step["checks"])}


def read_report(task: dict) -> dict:
    """A review the way the player reads it. Checks from earlier steps that still pass are only counted."""
    report = task["report"]
    names = shorten([check["name"] for check in report["checks"]])
    checks = [
        {**check, "number": number, "name": check["name"] if check["earlier"] else names[number], "suspect": number + 1 in report.get("suspects", [])}
        for number, check in enumerate(report["checks"])
    ]
    still = [check for check in checks if check["earlier"] and not (check["problem"] or check.get("outdated") or check.get("replaced"))]
    shown = [check for check in checks if check not in still and check.get("replaced") in (None, task["id"])]
    return {**report, "checks": shown, "still": len(still), "sides": sides(report["checks"]) if report.get("asks") else []}


def sides(checks: list[dict]) -> list[dict]:
    """What earlier steps did before, next to what they do now. Checks of one screen share it, and all calls fit on one."""
    failed = [check for check in checks if check["problem"]]
    pairs = list(dict.fromkeys((check["was"], check["now"]) for check in failed if check["screen"]))
    if calls := [(check["was"], check["now"]) for check in failed if not check["screen"]]:
        pairs.append(["\n".join(lines) for lines in zip(*calls)])
    return [{"was": was.replace(NOTHING_LEFT, ""), "now": now.replace(NOTHING_LEFT, "")} for was, now in pairs]
