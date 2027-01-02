"""The engine: one queue of tasks, one agent at a time, and a record of everything that happened.

It knows nothing about screens. It sends events, and the office or a terminal shows them.
"""
import contextlib
import json
import re
import sqlite3
import threading
import time
from collections.abc import Callable, Iterator
from datetime import datetime, timezone
from functools import partial
from pathlib import Path

from . import ollama, pages, shift
from .agent import NAMES, fix_messages, keep_rest, read_reply, task_messages
from .features import can_repeat, describe_feature, make_check, one_file, page_problem, read_form, remake
from .javascript import never_used, never_works
from .libraries import license_for
from .manager import PLAN_RULES, add_words, assign, change_step, draft_checks, draft_steps, open_ended, plan_problems, read_checks, rewrite_step, step_problems
from .project import PAGE, Project, Refused, merge, safe_name
from .review import compare, describe, difference, false_claims, look, put_into_words, run_checks, shorten, try_program, untested
from .starts import STARTS, TERMINAL, Start, suggest

MOST_FIXES = 3
SECOND_TRIES = 3  # Answers from the second model, which starts over when the first one is stuck.
DRAFTS = (0.2, 0.6, 0.9)  # How random each answer is when an agent may give more than one before the first fix.
MOST_DONE = 200  # Steps that the player took on a page before they saw a mistake.
BUSY = ("working", "fixing", "in review")
PERMISSION = "This runs AI-written code on your computer with your own permissions. It is not in a sandbox. It is stopped if it takes too long."
PAGE_PERMISSION = "This opens AI-written pages in a browser that is already on your computer. They are locked in: they can't reach your files, the internet, or this app. A page is stopped if it takes too long."
JSON_COLUMNS = ("talk", "files", "checks", "base", "result", "report", "draft", "needs", "features")


def claim(folder: Path) -> sqlite3.Connection:
    """Keep a second program from running the same agents. Hold on to the result: the claim ends when it closes, even after a crash."""
    folder.mkdir(parents=True, exist_ok=True)
    lock = sqlite3.connect(folder / "open.db", timeout=0, isolation_level=None)
    try:
        lock.execute("BEGIN EXCLUSIVE")
    except sqlite3.OperationalError:
        lock.close()
        raise Refused("Your team is already open in another window. Close that one first.") from None
    return lock


class Engine:
    def __init__(self, folder: Path, model: str = ollama.DEFAULT_MODEL, chat: Callable = ollama.chat, listen: Callable[[dict], None] = lambda event: None) -> None:
        self.folder = folder
        self.model = model
        self.ask, self.chat = chat, partial(chat, model)
        self.second = None  # Another model for steps that the first one can't do.
        self.listen = listen
        self.drafts = None  # How many answers an agent may give before the first fix. None: 3 for a web page, where that was worth the time, and 1 in the terminal.
        self.turn = threading.Lock()
        with self.database() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS projects (
                    name TEXT PRIMARY KEY, title TEXT NOT NULL, allowed INTEGER DEFAULT 0,
                    talk TEXT DEFAULT '[]', plan TEXT, approved INTEGER DEFAULT 0, draft TEXT, kind TEXT DEFAULT 'terminal', start TEXT DEFAULT 'tracker'
                );
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY, project TEXT NOT NULL, place REAL NOT NULL, agent TEXT NOT NULL, title TEXT NOT NULL,
                    goal TEXT NOT NULL, files TEXT NOT NULL, checks TEXT NOT NULL, state TEXT NOT NULL, note TEXT DEFAULT '',
                    tries INTEGER DEFAULT 0, model TEXT, base TEXT, result TEXT, report TEXT, saved TEXT, draft TEXT
                );
                CREATE TABLE IF NOT EXISTS answers (
                    id INTEGER PRIMARY KEY, task INTEGER NOT NULL, model TEXT NOT NULL, seconds REAL NOT NULL, text TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS milestones (
                    id INTEGER PRIMARY KEY, project TEXT NOT NULL, features TEXT NOT NULL, state TEXT DEFAULT 'open'
                );
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY, time TEXT NOT NULL, project TEXT, task INTEGER, who TEXT NOT NULL, state TEXT, text TEXT NOT NULL
                );""")
            # Records saved by an earlier version have no drafts. Their projects run in the terminal, or started from the expense tracker.
            for table, column, what in (("projects", "draft", "TEXT"), ("tasks", "draft", "TEXT"), ("projects", "kind", "TEXT DEFAULT 'terminal'"), ("projects", "start", "TEXT DEFAULT 'tracker'"),
                                        ("projects", "shift", "INTEGER DEFAULT 0"), ("tasks", "needs", "TEXT"), ("tasks", "milestone", "INTEGER"), ("tasks", "split", "INTEGER DEFAULT 0")):
                if column not in {known["name"] for known in db.execute(f"PRAGMA table_info({table})")}:
                    db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {what}")
            # Work that was cut off when the engine last closed starts again from the beginning.
            db.execute(f"UPDATE tasks SET state = 'waiting' WHERE state IN {BUSY}")

    # ---------- saved records ----------

    @contextlib.contextmanager
    def database(self) -> Iterator[sqlite3.Connection]:
        self.folder.mkdir(parents=True, exist_ok=True)
        with contextlib.closing(sqlite3.connect(self.folder / "engine.db")) as db, db:
            db.row_factory = sqlite3.Row
            yield db

    def rows(self, query: str, *values) -> list[dict]:
        with self.database() as db:
            found = [dict(row) for row in db.execute(query, values)]
        return [{key: json.loads(value) if key in JSON_COLUMNS and value else value for key, value in row.items()} for row in found]

    def update(self, table: str, key: str | int, **values) -> None:
        names = ", ".join(f"{name} = ?" for name in values)
        packed = [json.dumps(value) if name in JSON_COLUMNS else value for name, value in values.items()]
        with self.database() as db:
            db.execute(f"UPDATE {table} SET {names} WHERE {'name' if table == 'projects' else 'id'} = ?", (*packed, key))

    def tell(self, who: str, text: str, project: str | None = None, task: int | None = None, state: str | None = None) -> int:
        event = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "project": project, "task": task, "who": who, "state": state, "text": text}
        with self.database() as db:
            number = db.execute("INSERT INTO events (time, project, task, who, state, text) VALUES (:time, :project, :task, :who, :state, :text)", event).lastrowid
        self.listen({"id": number, **event})
        return number

    @contextlib.contextmanager
    def one_at_a_time(self) -> Iterator[None]:
        """The computer runs one model at a time, so everyone who needs it takes turns."""
        if not self.turn.acquire(blocking=False):
            raise Refused("Someone is already working. They take turns.")
        try:
            yield
        finally:
            self.turn.release()

    @contextlib.contextmanager
    def planning(self, project: str, text: str) -> Iterator[int]:
        """Show the Manager at work. Gives a new number each time, so asking again gets a different answer."""
        with self.one_at_a_time():
            number = self.tell("Manager", text, project, state="working")
            try:
                yield number
            except BaseException:
                self.tell("Manager", "Stopped before finishing.", project, state="idle")
                raise

    def move(self, task: dict, state: str, text: str, who: str | None = None, **values) -> None:
        """Change a task's state and send the event for it. Nothing else changes a state."""
        self.update("tasks", task["id"], state=state, draft=None, **values)
        self.tell(who or NAMES[task["agent"]], text, task["project"], task["id"], state)

    def project(self, name: str) -> dict:
        found = self.rows("SELECT * FROM projects WHERE name = ?", name)
        if not found:
            raise Refused("There is no project with that name.")
        return found[0]

    def projects(self) -> list[dict]:
        return self.rows("SELECT *, (SELECT COUNT(*) FROM tasks WHERE project = name AND state = 'done') AS done FROM projects ORDER BY rowid")

    def task(self, number: int, *states: str) -> dict:
        found = self.rows("SELECT * FROM tasks WHERE id = ?", number)
        if not found:
            raise Refused("There is no task with that number.")
        if states and found[0]["state"] not in states:
            raise Refused(f"That can't be done now. The task is: {found[0]['state']}.")
        return found[0]

    def tasks(self, project: str) -> list[dict]:
        return self.rows("SELECT * FROM tasks WHERE project = ? ORDER BY place", project)

    def answers(self, number: int) -> list[dict]:
        """Everything an agent wrote for a task, word for word."""
        return self.rows("SELECT * FROM answers WHERE task = ? ORDER BY id", number)

    def record(self, agent: str, last: int = 20) -> list[dict]:
        """An agent's latest tasks in every project, newest first, with everything it wrote for each."""
        tasks = self.rows("SELECT * FROM tasks WHERE agent = ? ORDER BY id DESC LIMIT ?", agent, last)
        return [task | {"answers": self.answers(task["id"])} for task in tasks]

    def events(self, after: int = 0) -> list[dict]:
        return self.rows("SELECT * FROM events WHERE id > ? ORDER BY id", after)

    def history(self, project: str, last: int = 50) -> list[dict]:
        """The latest events of one project, newest first."""
        return self.rows("SELECT * FROM events WHERE project = ? ORDER BY id DESC LIMIT ?", project, last)

    def agents(self, project: str) -> dict[str, str]:
        """What each agent is doing right now, read from its tasks."""
        states = {name: "idle" for name in NAMES}
        order = ("idle", "waiting", "needs you", *BUSY)
        for row in self.rows("SELECT agent, state FROM tasks WHERE project = ? AND state IN ('waiting', 'needs you', 'stopped', 'working', 'fixing', 'in review')", project):
            state = "needs you" if row["state"] == "stopped" else row["state"]
            states[row["agent"]] = max(states[row["agent"]], state, key=order.index)
        return states

    def code(self, name: str) -> Project:
        found = self.rows("SELECT kind FROM projects WHERE name = ?", name)
        return Project(self.folder / "builds" / name, bool(found) and found[0]["kind"] == "page")

    # ---------- planning: only text, no files ----------

    def start_project(self, title: str) -> str:
        name = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40].strip("-")
        if not name:
            raise Refused("Give the project a name with letters or numbers in it.")
        self.code(name).create()
        with self.database() as db:
            db.execute("INSERT INTO projects (name, title) VALUES (?, ?)", (name, title.strip()))
        self.tell("Manager", f"Started the project {title.strip()}.", name)
        return name

    def brainstorm(self, name: str, message: str) -> tuple[str, list[str]]:
        """Talk about the idea. Every reply is a full plan, and a changed plan has to be approved again."""
        project = self.project(name)
        start = suggest(message) if not project["talk"] else self.start(name)
        return self.write_plan(name, [*project["talk"], {"role": "user", "content": message}], start)

    def lost(self, name: str) -> list[str]:
        """What the player said and the plan doesn't. Only for pages: a plan for the terminal says everything in its own words."""
        project = self.project(name)
        return shift.lost(project["talk"]) if project["kind"] == "page" and project["plan"] else []

    def start(self, name: str) -> str:
        """The page that a project starts from, or the terminal."""
        project = self.project(name)
        return project["start"] if project["kind"] == "page" else TERMINAL

    def switch(self, name: str, start: str) -> tuple[str, list[str]]:
        """Let the project start from another page, or run in the terminal, and plan it again."""
        if start not in (*STARTS, TERMINAL):
            raise Refused("There is no such starting point.")
        project = self.project(name)
        if self.tasks(name) or not project["talk"]:
            raise Refused("Where a project runs can only change before its plan is approved.")
        said = "\n".join(message["content"] for message in project["talk"] if message["role"] == "user")
        return self.write_plan(name, [{"role": "user", "content": said}], start)

    def write_plan(self, name: str, talk: list[dict], start: str) -> tuple[str, list[str]]:
        with self.planning(name, "Writing a plan.") as seed:
            # The first message is the idea, and the last plan already holds everything decided since.
            rules = pages.plan_rules(STARTS[start], talk[0]["content"]) if start in STARTS else PLAN_RULES
            reply = self.chat([{"role": "system", "content": rules}, *talk[:1], *talk[1:][-2:]], seed=seed).text.strip()
        if start in STARTS and len(talk) == 1 and (wishes := shift.listed(talk[0]["content"])):
            reply = shift.with_features(reply, wishes)
        self.update("projects", name, talk=[*talk, {"role": "assistant", "content": reply}], plan=reply, approved=0, kind="page" if start in STARTS else TERMINAL, start=start if start in STARTS else "tracker")
        self.tell("Manager", "The plan is ready for you to read.", name, state="needs you")
        return reply, plan_problems(reply)

    def approve_plan(self, name: str) -> None:
        plan = self.project(name)["plan"]
        if not plan:
            raise Refused("There is no plan to approve yet.")
        if problems := plan_problems(plan):
            raise Refused(f"This plan can't be used yet. {problems[0]} Say what to change, or ask for the plan again.")
        if self.project(name)["kind"] == "page" and not self.tasks(name):
            self.start_page(name, STARTS[self.start(name)])
            with self.database() as db:
                db.executemany("INSERT INTO milestones (project, features) VALUES (?, ?)", [(name, json.dumps(part)) for part in shift.parts(plan)])
        self.update("projects", name, approved=1)
        self.tell("Manager", "You approved the plan.", name, state="idle")

    def start_page(self, name: str, start: Start) -> None:
        """Put the page that it starts from into the project, with its checks. Later steps have to keep them passing."""
        files = start.files
        form = read_form(files)
        self.code(name).start_page(files)
        checks = [make_check(kind, form, **about) | {"files": PAGE} for kind, about in start.checks]
        with self.database() as db:
            db.execute(
                "INSERT INTO tasks (project, place, agent, title, goal, files, checks, state) VALUES (?, 0, 'manager', ?, ?, ?, ?, 'start')",
                (name, pages.START_TITLE, "\n".join(start.already), json.dumps(PAGE), json.dumps(checks)),
            )

    def milestones(self, name: str) -> list[dict]:
        """The parts of a big plan. A small one has none."""
        return self.rows("SELECT * FROM milestones WHERE project = ? ORDER BY id", name)

    def next_part(self, name: str) -> dict | None:
        return next((part for part in self.milestones(name) if part["state"] == "open"), None)

    def skip_part(self, name: str) -> None:
        """Leave out the next part of the plan."""
        if not (part := self.next_part(name)):
            raise Refused("There is no other part.")
        self.update("milestones", part["id"], state="skipped")
        self.tell("You", f"Left out a part of the plan: {'; '.join(part['features'])}", name)

    def draft(self, name: str, request: str = "", part: bool = False) -> tuple[list[dict], list[str]]:
        """Turn the approved plan, its next part, or a change to a project that exists, into steps for the player to read. They are saved, but not queued yet."""
        project = self.project(name)
        if not project["approved"]:
            raise Refused("Approve the plan first.")
        files = self.code(name).files()
        if project["kind"] == "page":
            return self.draft_page(project, files, request, part)
        about = f"The approved plan:\n\n{project['plan']}"
        if request:
            about = f"This project already exists. Make only this change, and check only what changes: {request}" if files else f"{about}\n\nThe person also asked: {request}"
        with self.planning(name, "Splitting the work into steps.") as seed:
            fails = self.fails(files) if files and project["allowed"] else None
            shows = (lambda names, check: look(files, check | {"files": names})) if fails else None
            steps, problems = draft_steps(self.chat, about, files, seed, request, self.screens(name, files), fails, shows, lambda text: self.tell("Manager", text, name, state="working"))
        for file in sorted({file for step in steps for file in step["files"]} - files.keys()):
            plain = file.removeprefix("my_")
            if plain != file and safe_name(plain) == file:
                self.tell("Manager", f"I used the name {file}, because {plain} would hide a part of Python.", name)
        return self.offer(name, request, steps, problems)

    def draft_page(self, project: dict, files: dict[str, str], request: str, part: bool) -> tuple[list[dict], list[str]]:
        """Steps that wait can be planned on, so a shift can hold more than one part."""
        name, tasks = project["name"], self.tasks(project["name"])
        coming, done = [task for task in tasks if task["state"] in shift.OPEN], [task["title"] for task in tasks if task["state"] in ("done", "kept", *shift.OPEN)]
        now = self.next_part(name) if part or not done else None
        about = f"Make only this change: {request}" if done and not now else f"The approved plan:\n\n{project['plan']}" + (f"\n\nThe person also asked: {request}" if request else "")
        if now:
            about = "Build only these parts of the plan now:\n" + "\n".join(f"- {feature}" for feature in now["features"]) + (f"\n\nThe person also asked: {request}" if request else "")
        if request:
            wishes = [request] if done and not now else []
        else:
            wishes = now["features"] if now else [] if done else shift.features(project["plan"])
        each = now or not done and (len(wishes) == 1 or wishes == shift.listed(project["talk"][0]["content"]))
        self.may_open(project, files)
        with self.planning(name, "Splitting the work into steps.") as seed:
            steps = pages.draft_steps(self.chat, STARTS[project["start"]], about, done, pages.with_new(read_form(files), coming), seed, self.fails_on(files), lambda text: self.tell("Manager", text, name, state="working"), wishes, len(wishes) if each else 0)
        return self.offer(name, request, steps, step_problems(steps, page=True), now and now["id"])

    def may_open(self, project: dict, files: dict[str, str]) -> None:
        """The pages that projects start from are part of this app. Any other page needs the player's permission."""
        if not project["allowed"] and files != STARTS[project["start"]].files:
            raise Refused("Allow this project to run code first.")

    @staticmethod
    def fails_on(files: dict[str, str]) -> Callable[[list[dict]], bool]:
        return lambda checks: any(result["problem"] for result in run_checks(files, checks))

    def offer(self, name: str, request: str, steps: list[dict], problems: list[str], milestone: int | None = None) -> tuple[list[dict], list[str]]:
        """Save drafted steps until the player decides, so closing the program loses nothing."""
        milestone = milestone or (self.project(name)["draft"] or {}).get("milestone")
        self.update("projects", name, draft={"request": request, "steps": steps, "problems": problems} | ({"milestone": milestone} if milestone else {}))
        self.tell("Manager", "The steps are ready for you to read." if not problems else "Could not make steps that can be checked.", name, state="needs you")
        return steps, problems

    def screens(self, name: str, files: dict[str, str]) -> dict[str, list[str]]:
        """What each finished program shows now, when someone uses it the way its last sample did."""
        if not self.project(name)["allowed"]:
            return {}
        used = {file: check for task in self.finished(name) for check in task["checks"] if "typed" in check for file in check["files"]}
        return {file: look(files, check) for file, check in used.items()}

    @staticmethod
    def fails(files: dict[str, str]) -> Callable[[list[str], list[dict]], bool]:
        """Tells whether any check fails on the code as it is now."""
        return lambda names, checks: any(result["problem"] for result in run_checks(files, [check | {"files": names} for check in checks]))

    def change_step(self, name: str, steps: list[dict], number: int, change: str) -> tuple[list[dict], list[str]]:
        """Change one drafted step the way the player says. Counting starts at 1."""
        files = self.code(name).files()
        if self.project(name)["kind"] == "page":
            return self.change_page_step(name, files, steps, number, change)
        with self.planning(name, f"Changing step {number}.") as seed:
            steps = change_step(self.chat, steps, number, change, files, seed, "" if files else f"The approved plan:\n\n{self.project(name)['plan']}")
        return self.offer(name, (self.project(name)["draft"] or {}).get("request", ""), steps, step_problems(steps))

    def change_page_step(self, name: str, files: dict[str, str], steps: list[dict], number: int, change: str) -> tuple[list[dict], list[str]]:
        """Keep the player's words with the step, and let the Manager pick its check again."""
        step = add_words(steps[number - 1], change)
        self.may_open(self.project(name), files)
        with self.planning(name, f"Changing step {number}.") as seed:
            checks = pages.find_check(self.chat, STARTS[self.start(name)], f"{step['title']}. {step['goal']}", pages.with_new(read_form(files), steps[:number - 1]), seed, self.fails_on(files))
        steps = [*steps[:number - 1], step | {"checks": checks}, *steps[number:]]
        return self.offer(name, (self.project(name)["draft"] or {}).get("request", ""), steps, step_problems(steps, page=True))

    def pick_check(self, name: str, number: int, kind: str, about: dict) -> tuple[list[dict], list[str]]:
        """Judge one drafted step of a page by the kind of check that the player picked. Counting starts at 1."""
        draft = self.project(name)["draft"]
        if not draft or not 1 <= number <= len(draft["steps"]):
            raise Refused("There is no such step.")
        steps, files = draft["steps"], self.code(name).files()
        self.may_open(self.project(name), files)
        check = make_check(kind, pages.with_new(read_form(files), steps[:number - 1]), **about)
        if not self.fails_on(files)([check]):
            raise Refused("The page does this already, so it can't show that something was added. Pick another check, or leave this step out.")
        steps = [*steps[:number - 1], steps[number - 1] | {"checks": [check]}, *steps[number:]]
        self.tell("You", f"Picked how to test a step: {steps[number - 1]['title']}", name)
        return self.offer(name, draft["request"], steps, step_problems(steps, page=True))

    def rewrite_step(self, name: str, number: int, text: str) -> tuple[list[dict], list[str]]:
        """Judge one drafted step by the sample or the checks the player wrote. Counting starts at 1."""
        draft = self.project(name)["draft"]
        if not draft or not 1 <= number <= len(draft["steps"]):
            raise Refused("There is no such step.")
        steps = rewrite_step(draft["steps"], number, text)
        self.tell("You", f"Rewrote how to test a step: {steps[number - 1]['title']}", name)
        return self.offer(name, draft["request"], steps, step_problems(steps))

    def drop_step(self, name: str, number: int) -> tuple[list[dict], list[str]]:
        """Leave one drafted step out. Counting starts at 1."""
        draft = self.project(name)["draft"]
        if not draft or not 1 <= number <= len(draft["steps"]) > 1:
            raise Refused("There is no step to leave out.")
        steps = draft["steps"][:number - 1] + draft["steps"][number:]
        self.tell("You", f"Left out a step: {draft['steps'][number - 1]['title']}", name)
        return self.offer(name, draft["request"], steps, step_problems(steps, page=steps[0]["files"] == PAGE))

    def forget(self, name: str) -> None:
        """Throw away drafted steps and checks, because the player changed their mind."""
        self.update("projects", name, draft=None)
        for task in self.tasks(name):
            self.update("tasks", task["id"], draft=None)
        self.tell("Manager", "You changed your mind.", name, state="idle")

    def approve_steps(self, name: str, steps: list[dict]) -> list[int]:
        """Queue steps the player has agreed to. The player may have edited them, so they are checked again."""
        if not self.project(name)["approved"]:
            raise Refused("Approve the plan first.")
        existing = set(self.code(name).files())
        steps = assign(steps, existing)
        if problems := step_problems(steps, page=self.project(name)["kind"] == "page"):
            raise Refused(problems[0])
        milestone, page = (self.project(name)["draft"] or {}).get("milestone"), self.project(name)["kind"] == "page"
        if milestone:
            self.update("milestones", milestone, state="planned")
        self.update("projects", name, draft=None)
        self.tell("Manager", "You approved the steps.", name, state="idle")
        before, numbers = [task for task in self.tasks(name) if task["state"] in shift.OPEN], []
        for step in steps:
            numbers.append(self.queue(name, **step, needs=shift.needs(step, before) if page else None, milestone=milestone))
            before.append(step | {"id": numbers[-1]})
        return numbers

    def queue(self, project: str, agent: str, title: str, goal: str, files: list[str], checks: list[dict], place: float | None = None, needs: list[int] | None = None, milestone: int | None = None, split: bool = False) -> int:
        """Add one task. Without checks it can still be done, but it will say "not tested"."""
        with self.database() as db:
            last = db.execute("SELECT COALESCE(MAX(place), 0) FROM tasks").fetchone()[0]
            checks = [{**check, "files": files} for check in checks]
            number = db.execute(
                "INSERT INTO tasks (project, place, agent, title, goal, files, checks, state, needs, milestone, split) VALUES (?, ?, ?, ?, ?, ?, ?, 'waiting', ?, ?, ?)",
                (project, place or last + 1, agent, title, goal, json.dumps(files), json.dumps(checks), None if needs is None else json.dumps(needs), milestone, split),
            ).lastrowid
        self.tell(NAMES[agent], f"Waiting to start: {title}", project, number, "waiting")
        return number

    def allow(self, name: str) -> None:
        self.update("projects", name, allowed=1)
        self.tell("You", "Allowed this project to run code.", name)

    # ---------- building ----------

    def work(self, name: str) -> dict | None:
        """Do a project's next task until the player has to decide something. Returns that task, or None if nothing is left."""
        with self.one_at_a_time():
            task = self.next_step(name)
            if not task:
                return None
            if task["state"] != "waiting":
                raise Refused(f"Decide what to do with \"{task['title']}\" first.")
            if task["checks"] and not self.project(name)["allowed"]:
                raise Refused("Allow this project to run code first.")
            try:
                self.attempt(task)
            except BaseException:
                self.move(task, "waiting", "Stopped before finishing. It will start again from the beginning.")
                raise
            return self.task(task["id"])

    def next_step(self, name: str) -> dict | None:
        return shift.next_step(self.tasks(name), bool(self.project(name)["shift"]))

    def go_on(self, name: str) -> None:
        """Work until the player has to decide something. During a shift, that is when nothing is left that the team can do alone."""
        while (task := self.next_step(name)) and task["state"] == "waiting":
            task = self.work(name)
            if task["state"] == "stopped" and not task["report"]["asks"] and not task["split"] and (task["files"] == PAGE or self.project(name)["shift"]):
                with self.one_at_a_time():
                    self.split(task)
        if self.project(name)["shift"]:
            self.end_shift(name)

    def start_shift(self, name: str) -> None:
        """Let the team do all steps that wait, one after the other, while the player is away. The project itself doesn't change before they accept something."""
        steps = [task for task in self.tasks(name) if task["state"] == "waiting"]
        if not self.project(name)["allowed"]:
            raise Refused("Allow this project to run code first.")
        if not steps or any(task["state"] == "needs you" for task in self.tasks(name)):
            raise Refused("Decide about the finished steps first." if steps else "No step is waiting.")
        if len(steps) > shift.MOST_ALONE:
            raise Refused(f"The team does up to {shift.MOST_ALONE} steps alone. More would build on things that you haven't seen.")
        if any(not task["checks"] for task in steps):
            raise Refused("Every step needs a check, because nobody is there to look.")
        self.update("projects", name, shift=1)
        self.tell("You", f"Started a shift with {len(steps)} {'step' if len(steps) == 1 else 'steps'}.", name)

    def end_shift(self, name: str, why: str = "The shift is over.") -> None:
        states = [task["state"] for task in self.tasks(name)]
        self.update("projects", name, shift=0)
        self.tell("Manager", f"{why} {states.count('needs you')} finished, {states.count('stopped')} stuck, and {states.count('waiting')} not started.", name, state="idle")

    def split(self, task: dict) -> None:
        """A step that got stuck is split in two once, without asking. The second half has to pass the checks of the whole step."""
        if task["files"] != PAGE:
            with contextlib.suppress(Refused):  # It has only one check.
                self.smaller(task["id"])
                self.update("tasks", task["id"], split=1)
            return
        before = self.latest(task)
        self.tell("Manager", f"Splitting a step that got stuck: {task['title']}", task["project"], state="working")
        start, seed = STARTS[self.project(task["project"])["start"]], task["id"] * 100 + 99
        half = pages.half(self.chat, start, [row["title"] for row in self.built_on(task) if row["state"] != "start"], task, read_form(before), seed, self.fails_on(before))
        self.update("tasks", task["id"], split=1)
        if not half:
            self.tell("Manager", "I found no smaller step that can be tested.", task["project"], state="idle")
            return
        number = self.queue(task["project"], task["agent"], task["title"], task["goal"], PAGE, task["checks"], self.place_after(task), [*(task["needs"] or []), task["id"]], task["milestone"], True)
        self.follow(task, number)
        self.move(task, "waiting", "Split into two smaller steps.", "Manager", **half, tries=0, result=None, note="")

    def place_after(self, task: dict) -> float:
        following = self.rows("SELECT MIN(place) AS place FROM tasks WHERE place > ?", task["place"])[0]["place"] or task["place"] + 2
        return (task["place"] + following) / 2

    def follow(self, task: dict, number: int) -> None:
        """Steps that need the first half of a split step need the second one too."""
        for other in self.tasks(task["project"]):
            if other["id"] != number and task["id"] in (other["needs"] or ()):
                self.update("tasks", other["id"], needs=[*other["needs"], number])

    def pending(self, task: dict) -> list[dict]:
        """Finished steps before this one that the player hasn't decided about. There are some only after a shift."""
        return [other for other in self.tasks(task["project"]) if other["place"] < task["place"] and shift.proven(other)]

    def latest(self, task: dict) -> dict[str, str]:
        """The files that a step builds on: the project, with every finished step before it that waits for the player."""
        files = self.code(task["project"]).files()
        for other in self.pending(task):
            files |= other["result"]
        return files

    def built_on(self, task: dict) -> list[dict]:
        """The steps whose checks this one has to keep passing."""
        pending = {other["id"] for other in self.pending(task)}
        return [other for other in self.tasks(task["project"]) if other["id"] != task["id"] and (other["state"] in ("start", "done") or other["id"] in pending)]

    def settle(self, name: str) -> None:
        """After a decision, put the other finished steps on top of what the project is now. One that no longer works is done again."""
        for task in self.tasks(name):
            if task["state"] != "needs you" or not task["result"]:
                continue
            files = self.latest(task)
            if files == task["base"]:
                continue
            merged, report = merge(files, task["base"], task["base"] | task["result"]), None
            if merged and not [other for other in shift.unfinished(task, self.tasks(name)) if not shift.proven(other)]:
                report = self.review(task, files, merged, task["report"]["claim"])
            if not report or report["verdict"] == "failed":
                self.move(task, "waiting", "A step before this one changed, so I will do it again.", result=None, note="")
            else:
                self.update("tasks", task["id"], base=files, result={file: merged[file] for file in merged if merged[file] != files.get(file)}, report=task["report"] | report)

    def leave_out(self, task: dict) -> None:
        """A step is gone for good, so the ones that need it can't be done either."""
        for other in shift.needing(task["id"], self.tasks(task["project"])):
            self.move(other, "skipped", f"Left out, because it needs \"{task['title']}\": {other['title']}", "Manager")
        self.settle(task["project"])

    def finished(self, project: str) -> list[dict]:
        """Work whose checks have to keep passing. The page that a project starts from counts too."""
        return [task for task in self.tasks(project) if task["state"] in ("start", "done")]

    def attempt(self, task: dict) -> None:
        before = self.latest(task)
        if task["files"] == PAGE:
            self.fit_checks(task, before)
        older, task["base"] = task["base"], before
        self.move(task, "working", f"Started: {task['title']}", base=before, model=self.model, report=None)
        # On another try, carry on from the last version instead of starting over.
        start, settled = before | (task["result"] or {}), []
        if task["result"] and older != before:
            start = merge(before, older, older | task["result"]) or before
        now = self.review(task, before, start, "")
        if now["asks"]:
            # The player has seen these changes and wants the old way back. Leaving code alone is easier than restoring it, so start over.
            start, settled = before, [row["name"] for row in now["checks"] if row["problem"]]
            now = self.review(task, before, start, "")
        if now["verdict"] == "passed" and not task["note"] and not task["tries"]:
            self.move(task, "needs you", "Every check for this step already passes, so I changed nothing.", "Reviewer", result={}, report=now)
            return
        first = messages = task_messages(task, start, now["problems"], settled)
        # In the benchmark, no good answer was longer than 600 tokens, and a whole menu needs about twice that. Anything longer is rambling, unless it is a whole program.
        longest = ollama.LONGEST_REPLY if open_ended(task) else min(ollama.LONGEST_REPLY, 1200 + sum(len(start.get(name, "")) for name in task["files"]) // 2)
        always, best = None, None
        work, changed, repeated, tries = dict(start), {}, False, task["tries"]
        drafts = self.drafts or (len(DRAFTS) if task["files"] == PAGE else 1)
        model, first_part = self.model, drafts + MOST_FIXES
        for turn in range(first_part + SECOND_TRIES):
            fixes = max(0, turn - drafts + 1)
            if turn == first_part:
                if not self.second or self.second not in ollama.installed():
                    break
                # What the first model tried is usually wrong from the start, so the second one never sees it.
                model, start, repeated = self.second, before, False
                work, first = dict(before), task_messages(task, before, self.review(task, before, before, "")["problems"], settled)
                messages = first
                self.move(task, "working", f"Stopped after {MOST_FIXES} fixes. {model} starts over.", model=model)
            elif turn > first_part:
                self.move(task, "fixing", f"Fixing it, try {turn - first_part} of {SECOND_TRIES - 1}.")
            elif 0 < turn < drafts:
                self.move(task, "working", f"Trying another way, {turn + 1} of {drafts}.")
            elif fixes:
                self.move(task, "fixing", f"Fixing it, try {fixes} of {MOST_FIXES}.")
            tries += 1
            # A model that repeats itself needs more randomness to get unstuck.
            started = time.monotonic()
            try:
                reply = self.ask(model, messages, seed=task["id"] * 100 + tries, temperature=DRAFTS[turn] if turn < drafts else 0.8 if repeated else 0.2, longest=longest)
            except ollama.ModelError as error:
                if model == self.model:
                    raise
                self.tell("Reviewer", f"{model} could not help. {error}", task["project"], task["id"])  # It can need more memory than there is.
                break
            with self.database() as db:
                db.execute("INSERT INTO answers (task, model, seconds, text) VALUES (?, ?, ?, ?)", (task["id"], model, round(time.monotonic() - started, 1), reply.text))
            files, explanation = read_reply(reply.text, task["files"])
            given, kept = dict(work), []
            for name in files:
                files[name], left_out = keep_rest(work.get(name, ""), files[name], name, f"{task['title']}. {task['goal']}")
                kept += [f"{name}: {part}" for part in left_out]
            repeated = bool(fixes and files) and all(work.get(name) == code for name, code in files.items())
            work |= files
            changed = {name: work[name] for name in task["files"] if name in work and work[name] != before.get(name)}
            self.move(task, "in review", "Checking the work.", "Reviewer", tries=tries)
            report = self.review(task, before, work, explanation)
            if reply.cut_off:
                report |= {"verdict": "failed", "problems": ["Your reply was too long and was cut off. Write less code."], "asks": False}
            elif not files:
                report |= {"verdict": "failed", "problems": ["I could not find any code in your reply."]}
            elif work == start:
                report |= {"verdict": "failed", "problems": ["The files are exactly the same as before.", *report["problems"]]}
            report |= {"fixes": fixes, "kept": kept}
            if files and not reply.cut_off:
                failing = {row["name"] for row in report["checks"] if row["problem"] and not row["earlier"]}
                always = failing if always is None else always & failing
                if best is None or sum(bool(row["problem"]) for row in report["checks"]) < sum(bool(row["problem"]) for row in best[1]["checks"]):
                    best = changed, report, work, reply.text, model
            if report["verdict"] != "failed":
                words = "All checks passed." if report["verdict"] == "passed" else "Not tested, because this task has no checks."
                if task["files"] == PAGE and report["untested"] and task["checks"]:
                    words = f"The checks passed, but none of them looked at this: {'; '.join(report['untested'])}. Try it yourself."
                self.move(task, "needs you", f"{words} Read the change and decide.", "Reviewer", result=changed, report=report)
                return
            self.code(task["project"]).note_failure({
                "when": datetime.now(timezone.utc).isoformat(timespec="seconds"), "model": model, "step": task["id"], "try": tries,
                **{key: task[key] for key in ("agent", "title", "goal", "note", "checks")},
                "files": given, "answer": reply.text, "problems": report["problems"], "asks": report["asks"],
            })
            if turn < drafts - 1:
                work = dict(start)
                continue
            text = reply.text
            if fixes == 0 and best:
                changed, report, work, text, _ = best
            if report["asks"]:
                report["again"] = {row["name"] for row in report["checks"] if row["problem"]}.issubset(settled)
                self.move(task, "stopped", "Something from an earlier step is different now. Which way is right?", "Reviewer", result=changed, report=report)
                return
            self.tell("Reviewer", f"Sent it back. {self.briefly(report)}", task["project"], task["id"])
            # A reply for a page has only what changed, so the whole page as it is now says more than that reply.
            messages = task_messages(task, work, report["problems"], settled, repeated) if task["files"] == PAGE else fix_messages(first, text, report["problems"], repeated, task["files"])
        # A wrong check can talk an agent into breaking good code, so keep the first of its best versions.
        words = f"Stopped after {MOST_FIXES} fixes." if model == self.model else "Two models are stuck."
        if best:
            changed, report, *_, model = best
        # A check that fails every time can be the mistake itself. Only the player can tell.
        own = zip(report["checks"], task["checks"])
        report["suspects"] = [number for number, (row, check) in enumerate(own, start=1) if row["name"] in (always or ()) and check.get("prints") != ""]
        self.move(task, "stopped", f"{words} {self.briefly(report)}", "Reviewer", result=changed, report=report, model=model)

    def fit_checks(self, task: dict, files: dict[str, str]) -> None:
        """A check can expect a new field from a step that got stuck or was left out. Make it again for the form as it is."""
        form = read_form(files)
        known = {field["name"] for field in form}
        for place, check in enumerate(task["checks"]):
            if {field["name"] for field in check.get("form", [])} - known:
                with contextlib.suppress(Refused):
                    task["checks"][place] = remake(check, form) | {"files": PAGE}
        self.update("tasks", task["id"], checks=task["checks"])

    @staticmethod
    def briefly(report: dict) -> str:
        """The first problem, without the picture of the screen."""
        return report["problems"][0].partition("\n\n")[0]

    def review(self, task: dict, before: dict[str, str], after: dict[str, str], explanation: str) -> dict:
        """Compare what the agent said with what it did. Every line comes from the real difference and real test runs."""
        own = [{**check, "step": task["id"]} for check in task["checks"]]
        # Checks from finished work must keep passing.
        built_on = self.built_on(task)
        earlier = [{**check, "step": row["id"]} for row in built_on for check in row["checks"]]
        replaces = task["files"] == PAGE and bool(pages.REPLACES.search(f"{task['title']} {task['goal']}"))
        # These checks are always the last ones, and nobody can remove them.
        always = STARTS[self.project(task["project"])["start"]].always(before, earlier, replaces) if task["files"] == PAGE else []
        results = run_checks(after, own + earlier + always)
        # What a step replaced doesn't count, unless that step was thrown away or undone. It still runs, because the next checks can build on what it saves.
        replacing = {task["id"], *(row["id"] for row in built_on), *(row["id"] for row in self.tasks(task["project"]) if row["state"] == "kept")}
        for number, result in enumerate(results):
            replaced = result.get("replaced_by") if result.get("replaced_by") in replacing else None
            result |= {"earlier": number >= len(own), "always": number >= len(own + earlier), "outdated": False, "replaced": replaced, "was": None}
            if replaced or (result.get("prints") or "kind" in result) and not result["problem"]:
                result |= {"problem": None, "screen": ""}
        if any(result["problem"] for result in results[len(own):]):
            for result, old in zip(results[len(own):], run_checks(before, earlier + always)):
                # A new day or the player's own edits can break a check before anyone starts. That is not the agent's mistake.
                if result["problem"] and old["problem"]:
                    result |= {"problem": None, "screen": "", "outdated": True}
                elif result["problem"]:
                    result["was"] = old["screen"] or result["name"]
        failed = [result for result in results if result["problem"]]
        # A new feature can be meant to change what worked before. Only the player knows, so an agent isn't told that it is a mistake. A crash is never meant.
        # Two messages in one place are no choice either: both of them can be there.
        wrong = [result for result in failed if not (result["earlier"] and result["now"]) or not replaces and "Give it an element of its own in" in result["problem"]]
        changes = compare(before, after)
        # These lines fail as soon as they run. The checks only notice if they get there, and none of them clicks a new button.
        broken = [name for name in never_works(after["script.js"]) if name not in never_works(before["script.js"])] if task["files"] == PAGE else []
        problems = put_into_words(wrong) + [f"{name} is a const, so {name} = ... always fails. Change what is in it instead, for example with {name}.splice(...)." for name in broken]
        if problems and task["files"] == PAGE:
            problems += [f"Nothing uses the function {name}, so it never runs. Use it where it has to run, for example in show()." for name in never_used(after) if name not in never_used(before)]
        return {
            "verdict": "failed" if failed or broken else "passed" if own else "not tested",
            "problems": problems,
            "asks": bool(failed) and not problems,
            "checks": [{key: result[key] for key in ("name", "problem", "earlier", "always", "outdated", "replaced", "screen", "was", "now")} for result in results],
            "changes": {key: changes[key] for key in ("added", "changed", "removed", "other")},
            # A page is checked by using it, and nobody counts which of its functions ran. So this is what the wish says and no check looks at.
            "untested": pages.untested(task["goal"], task["checks"]) if task["files"] == PAGE else untested(changes, [result for result in results if not result["replaced"]]),
            "difference": difference(before, after),
            "claim": explanation,
            "false_claims": false_claims(explanation, before, after),
        }

    def review_again(self, task: dict) -> dict:
        """Check the agent's last version once more, after its checks have changed."""
        files = self.latest(task)
        return task["report"] | self.review(task, files, files | (task["result"] or {}), task["report"]["claim"]) | {"suspects": []}

    # ---------- the player's decisions ----------

    def program(self, name: str) -> tuple[str | None, dict[str, str]]:
        """The file a person starts, and the project's files with any change that waits for a decision."""
        now, files = self.to_decide(name), self.code(name).files()
        tasks = [task for task in self.tasks(name) if task["state"] in ("done", "kept") or now and task["id"] == now["id"]]
        if now and now["result"]:
            files = merge(files, now["base"], now["base"] | now["result"]) or now["base"] | now["result"]
        if files.keys() == set(PAGE):
            return PAGE[0], files
        used = [file for task in tasks for check in task["checks"] if "typed" in check for file in check["files"]]
        return next((file for file in [*reversed(used), *files] if "__main__" in files.get(file, "")), None), files

    def to_decide(self, name: str) -> dict | None:
        """The step that waits for the player's decision now. After a shift there can be more, and they come one at a time."""
        task = self.next_step(name)
        return task if task and task["state"] != "waiting" else None

    def try_out(self, name: str, typed: list[str], seed: int) -> dict:
        """Let the player use the program before deciding. It starts from the beginning each time, with nothing saved."""
        if not self.project(name)["allowed"]:
            raise Refused("Allow this project to run code first.")
        file, files = self.program(name)
        if not file:
            raise Refused("There is no program to try yet.")
        return try_program(files, file, typed, seed)

    def page_files(self, name: str) -> dict[str, str]:
        """The player's page with any change that waits for a decision, if it can be opened."""
        file, files = self.program(name)
        if file != PAGE[0]:
            raise Refused("There is no page to open yet.")
        self.may_open(self.project(name), files)
        if problem := page_problem(files):
            raise Refused(problem)
        return files

    def deciding(self, name: str) -> bool:
        """Whether a change waits for a decision. What the player enters until then is only for trying it out."""
        task = self.to_decide(name)
        return bool(task and task["result"])

    def open_page(self, name: str) -> dict:
        return {"page": one_file(self.page_files(name)), "saved": self.code(name).saved(), "keeps": not self.deciding(name)}

    def save_page(self, name: str, saved: dict[str, str]) -> None:
        if not self.deciding(name):
            self.code(name).save(saved)

    def export(self, name: str) -> Path:
        """Write the finished page as one file that opens with a double-click, without this app and without its locks."""
        code = self.code(name)
        files = code.files()
        if not self.project(name)["allowed"]:
            raise Refused("Allow this project to run code first.")
        if files.keys() != set(PAGE) or page_problem(files):
            raise Refused("There is no page to save yet.")
        path = code.root / f"my-{name}.html"
        if path.is_symlink():
            raise Refused(f"{path} leads somewhere else, so nothing was saved.")
        path.write_text(one_file(files) + license_for(files), encoding="utf-8", newline="\n")
        return path

    def accept(self, number: int) -> None:
        """Put a finished change into the project. Only tested work counts as done."""
        task = self.task(number, "needs you")
        if before := self.pending(task):
            raise Refused(f"Decide about \"{before[0]['title']}\" first. This step was built on it.")
        project, tested = self.code(task["project"]), task["report"]["verdict"] == "passed"
        now, base = project.files(), task["base"]
        if any(now.get(name) != base.get(name) for name in task["files"]):
            self.move(task, "waiting", "You edited these files after I started, so I will do this again with your version.", result=None)
            self.settle(task["project"])
            return
        if now != base and self.review(task, now, now | task["result"], "")["verdict"] == "failed":
            self.move(task, "waiting", "You edited other files after I started, and this no longer works with them. I will do it again.", result=None)
            self.settle(task["project"])
            return
        saved = None
        if task["result"]:
            agent = (f"{NAMES[task['agent']]} (AI, {task['model']})", f"{task['agent']}@localhost")
            saved = project.apply(task["result"], task["title"], agent)
        self.move(task, "done" if tested else "kept", f"You accepted: {task['title']}" + ("" if tested else " (not tested)"), "You", saved=saved)
        self.settle(task["project"])

    def checks_for(self, number: int, why: str, wrong: str = "") -> list[dict]:
        """Turn a problem the player noticed into checks for them to read. Only checks that really fail now are returned.

        If the last check was not right either, wrong says what was wrong with it.
        """
        task = self.task(number, "needs you", "stopped")
        problem = f"{why}\nYour last check was wrong: {describe(task['draft']['checks'][0])}. {wrong}" if wrong else why
        project = self.project(task["project"])
        if not project["allowed"]:
            raise Refused("Allow this project to run code first.")
        files = self.code(project["name"]).files() | (task["result"] or {})
        if project["kind"] == "page":
            with self.planning(project["name"], "Turning that into a check.") as seed:
                checks = pages.find_check(self.chat, STARTS[project["start"]], problem, read_form(files), seed, self.fails_on(files))
            return self.prove_with(task, why, [check | {"files": PAGE} for check in checks])
        with self.planning(project["name"], "Turning that into a check.") as seed:
            used = [check for check in task["checks"] if "typed" in check]
            program = bool(used) or any("__main__" in files.get(name, "") for name in task["files"])
            screen = look(files, used[-1]) if used else []
            for turn in (seed, seed + 1):
                drafted = draft_checks(self.chat, problem, files, program, turn, screen)
                failing = self.failing(task, files, drafted)
                if failing:
                    break
                if drafted:
                    problem += f"\nThis doesn't show the problem, because the code does it already: {'; '.join(map(describe, drafted))}. Use other values."
        return self.prove_with(task, why, failing)

    def prove_with(self, task: dict, why: str, failing: list[dict]) -> list[dict]:
        """Show the player checks for the problem they reported."""
        self.update("tasks", task["id"], draft={"why": why, "checks": failing})
        self.tell("Manager", "The new check fails now, so it can prove the fix." if failing else "I could not write a check that shows this problem.", task["project"], state="needs you")
        return failing

    @staticmethod
    def failing(task: dict, files: dict[str, str], checks: list[dict]) -> list[dict]:
        checks = [check | {"files": task["files"]} for check in checks]
        return [check for check, result in zip(checks, run_checks(files, checks)) if result["problem"]]

    def prove(self, number: int, text: str, screen: bool) -> list[dict]:
        """Use the player's own checks for the problem they reported, instead of the Manager's."""
        task = self.task(number, "needs you", "stopped")
        if not task["draft"]:
            raise Refused("Say what is wrong first.")
        failing = self.failing(task, self.code(task["project"]).files() | (task["result"] or {}), read_checks(text, screen))
        if not failing:
            raise Refused("The code does all of this already, so it can't prove a fix. Write what should happen instead.")
        self.update("tasks", number, draft=task["draft"] | {"checks": failing})
        self.tell("You", "Wrote a check that fails now, so it can prove the fix.", task["project"])
        return failing

    def pick_proof(self, number: int, kind: str, about: dict) -> list[dict]:
        """Use the kind of check that the player picked for the problem they reported."""
        task = self.task(number, "needs you", "stopped")
        if not task["draft"]:
            raise Refused("Say what is wrong first.")
        files = self.code(task["project"]).files() | (task["result"] or {})
        self.may_open(self.project(task["project"]), files)
        check = make_check(kind, read_form(files), **about) | {"files": PAGE}
        if not self.fails_on(files)([check]):
            raise Refused("The page does this already, so it can't prove a fix. Pick another check.")
        self.update("tasks", number, draft=task["draft"] | {"checks": [check]})
        self.tell("You", "Picked a check that fails now, so it can prove the fix.", task["project"])
        return [check]

    def show_wrong(self, name: str, saved: dict[str, str], now: int, steps: list[dict], words: str, shown: bool) -> dict:
        """Turn what the player just did on their page into a check, without any AI. Words are what the page should show then, or should not."""
        if not words.strip():
            raise Refused("Write down the words or the number first.")
        task = self.next_step(name)
        if task and task["state"] == "waiting":
            raise Refused("The team still has work to do. Show the mistake again when that is finished.")
        known = {"type": ("into", "text"), "click": ("on",), "reload": ()}
        if len(steps) > MOST_DONE or not all(step.get("do") in known and all(isinstance(step.get(part), str) for part in known[step["do"]]) for step in steps):
            raise Refused("This is too much to do again. Open the page again, and show the mistake in fewer steps.")
        files, check = self.page_files(name), {"kind": "own", "saved": saved, "now": now, "steps": steps, "words": words.strip(), "shown": shown, "files": PAGE}
        if not can_repeat(files, check):
            raise Refused("I could not do the same on the page again, so this can't become a check. Open the page again, and show the mistake in fewer steps.")
        if not self.fails_on(files)([check]):
            raise Refused(f"I did the same again, and the page {'shows' if shown else 'does not show'} {words.strip()!r}. Write exactly what should be different.")
        self.tell("You", f"Showed a mistake on the page: {describe_feature(check)}", name)
        if task:
            self.prove_with(task, describe_feature(check), [check])
        else:
            goal = "Someone used the page and found a mistake. Find its cause and repair only that."
            self.offer(name, "", [{"title": "Fix a mistake you found", "agent": "fixer", "files": PAGE, "goal": goal, "checks": [check]}], [])
        return check

    def reject(self, number: int, why: str = "", checks: list[dict] = []) -> None:
        """Turn work down. With a reason, the agent tries again, and any new checks must pass too. Without one, the task ends."""
        task = self.task(number, "needs you", "stopped")
        if why.strip():
            self.move(task, "waiting", f"You sent it back: {why.strip()}", "You", note=why.strip(), checks=task["checks"] + checks)
            self.settle(task["project"])
        else:
            self.move(task, "rejected", f"You rejected: {task['title']}", "You")
            self.leave_out(task)

    def again(self, number: int) -> None:
        """Another try. After a question, this means that the old way is right."""
        task = self.task(number, "stopped")
        self.move(task, "waiting", "You said the old way is right." if task["report"].get("asks") else "You asked for another try.", "You")

    def replace(self, number: int) -> None:
        """The new way is right, so this step replaces the older checks that fail now."""
        task = self.task(number, "stopped")
        if not task["report"].get("asks"):
            raise Refused("There is no question to answer.")
        rows = task["report"]["checks"]
        failed = [which for which, row in enumerate(rows) if row["problem"]]
        old = [check for row in self.built_on(task) for check in row["checks"]]
        self.retire(task, failed, "You said the new way is right. This step replaces")
        if task["files"] == PAGE:
            self.carry_over(number, [old[which - sum(not row["earlier"] for row in rows)] for which in failed if rows[which]["earlier"]])

    def carry_over(self, number: int, checks: list[dict]) -> None:
        """A form that is different now can break checks that are still right, such as when something new has to be filled in. Make those again for the new form."""
        task = self.task(number)
        files = self.code(task["project"]).files() | (task["result"] or {})
        form, made = read_form(files), []
        for check in checks:
            with contextlib.suppress(Refused):
                made += [remake(check, form) | {"files": PAGE}] if check["kind"] != "own" else []
        if good := [check for check, result in zip(made, run_checks(files, made)) if not result["problem"]]:
            task["checks"] += good
            self.update("tasks", number, checks=task["checks"], report=self.review_again(task))

    def skip(self, number: int) -> None:
        task = self.task(number, "waiting", "needs you", "stopped")
        self.move(task, "skipped", f"You skipped: {task['title']}", "You")
        self.leave_out(task)

    def smaller(self, number: int) -> None:
        """Split a task that got stuck. Working parts are kept, and what still fails becomes its own task."""
        task = self.task(number, "stopped")
        rows = task["report"]["checks"]
        own = list(zip(task["checks"], [row["problem"] for row in rows if not row["earlier"]]))
        works, fails = [check for check, problem in own if not problem], [check for check, problem in own if problem]
        broken = any(row["problem"] for row in rows if row["earlier"])
        middle, after = self.place_after(task), {"needs": None if task["needs"] is None else [*task["needs"], number], "milestone": task["milestone"], "split": True}
        if works and fails and not broken:
            report = self.review_again(task | {"checks": works})
            goal = f"{task['goal']}\n\nMost of this works already. Only this is still wrong: {'; '.join(shorten(list(map(describe, fails))))}"
            self.follow(task, self.queue(task["project"], "fixer", f"Finish: {task['title']}", goal, task["files"], fails, middle, **after))
            self.move(task, "needs you", f"{len(works)} of {len(own)} checks pass. You can keep that part, and the rest is now its own task.", "Reviewer", checks=works, report=report)
        elif len(own) > 1:
            first, *rest = [check for check, _ in own]
            self.follow(task, self.queue(task["project"], "upgrader" if task["agent"] == "builder" else task["agent"], f"Finish: {task['title']}", task["goal"], task["files"], rest, middle, **after))
            goal = f"{task['goal']}\n\nFor now, do only enough for this to work: {describe(first)}"
            self.move(task, "waiting", "Split into two smaller tasks.", "Manager", checks=[first], goal=goal, tries=0, result=None)
        else:
            raise Refused("This task has only one check, so it can't be made smaller. Say what to do differently, or write this part yourself.")

    def drop_check(self, number: int, which: int) -> None:
        """Remove a check the player says is wrong, or out of date after a change. The record keeps who removed it."""
        self.retire(self.task(number, "stopped"), [which], "You removed a check")

    def retire(self, task: dict, which: list[int], why: str) -> None:
        """Stop counting some checks of the last report. One from an earlier step counts again if this step is thrown away or undone."""
        rows = task["report"]["checks"]
        owners = [(owner, place) for owner in [task, *self.built_on(task)] for place in range(len(owner["checks"]))]
        if not all(0 <= number < min(len(rows), len(owners)) for number in which):
            raise Refused("There is no check with that number.")
        names = [describe(owners[number][0]["checks"][owners[number][1]]) for number in which]
        if names != [rows[number]["name"] for number in which]:
            raise Refused("The project has changed since these checks ran. Let the agent try again first.")
        for owner, place in [owners[number] for number in which]:
            if owner is task:
                # The agent reads the sample screen in the goal, so a wrong line has to go from there too.
                wrong = owner["checks"].pop(place).get("prints")
                owner["goal"] = "\n".join(line for line in owner["goal"].split("\n") if line.strip() != wrong)
            else:
                owner["checks"][place]["replaced_by"] = task["id"]
            self.update("tasks", owner["id"], checks=owner["checks"], goal=owner["goal"])
        report = self.review_again(task)
        self.move(task, "stopped" if report["verdict"] == "failed" or not task["result"] else "needs you", f"{why}: {'; '.join(shorten(names))}", "You", report=report)

    def undo(self, name: str) -> str:
        """Take out the last accepted change. Returns its title."""
        changes = [task for task in self.tasks(name) if task["saved"] and task["state"] in ("done", "kept")]
        if not changes:
            raise Refused("There is nothing to undo.")
        last = changes[-1]
        self.code(name).undo(last["saved"], f"Undo: {last['title']}")
        self.move(last, "undone", f"You undid: {last['title']}", "You")
        self.settle(name)
        return last["title"]
