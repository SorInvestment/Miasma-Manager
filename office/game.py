"""Quests: the player's code, the checks it has to pass, and saved progress."""
import contextlib
import difflib
import json
import re
import sqlite3
import subprocess
import sys
import tempfile
import threading
from collections.abc import Iterator
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

HERE = Path(__file__).parent
TIME_LIMIT = 10
OUTPUT_LIMIT = 20_000
WAITING = 75
APP = ("-c", "user.name=Miasma Manager", "-c", "user.email=office@localhost")
PLAYER = ("-c", "user.name=Player", "-c", "user.email=player@localhost")


def load(file: Path) -> dict:
    code = {name: path.read_text(encoding="utf-8") for name in ("start", "before") if (path := file.with_name(f"{name}.py")).exists()}
    return json.loads(file.read_text(encoding="utf-8")) | code | {"id": file.parent.name}


QUESTS = {quest["id"]: quest for quest in sorted(map(load, (HERE / "quests").glob("*/quest.json")), key=lambda quest: quest["number"])}


class Refused(Exception):
    """Something the player asked for can't be done. The message is written for them."""


class Game:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.reviewing = threading.Lock()

    @contextlib.contextmanager
    def database(self) -> Iterator[sqlite3.Connection]:
        self.folder.mkdir(parents=True, exist_ok=True)
        with contextlib.closing(sqlite3.connect(self.folder / "progress.db")) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("""
                CREATE TABLE IF NOT EXISTS progress (
                    quest TEXT PRIMARY KEY, code TEXT NOT NULL, allowed INTEGER DEFAULT 0, played INTEGER DEFAULT 0,
                    reviews INTEGER DEFAULT 0, review TEXT, approved TEXT, finished TEXT, shown INTEGER DEFAULT 0,
                    prediction TEXT, proof TEXT, why TEXT
                )""")
            # Progress saved by an earlier version has fewer columns.
            known = {column["name"] for column in db.execute("PRAGMA table_info(progress)")}
            for column in ("prediction", "proof", "why"):
                if column not in known:
                    db.execute(f"ALTER TABLE progress ADD COLUMN {column} TEXT")
            yield db

    def saved(self, quest: str) -> sqlite3.Row:
        with self.database() as db:
            row = db.execute("SELECT * FROM progress WHERE quest = ?", (quest,)).fetchone()
        if not row:
            raise Refused("Take the quest first.")
        return row

    def change(self, quest: str, assignments: str, *values) -> None:
        with self.database() as db:
            db.execute(f"UPDATE progress SET {assignments} WHERE quest = ?", (*values, quest))

    def status(self) -> dict:
        with self.database() as db:
            rows = {row["quest"]: row for row in db.execute("SELECT * FROM progress")}
        quests = [self.describe(quest, rows.get(name)) for name, quest in QUESTS.items()]
        for earlier, quest in zip([None, *quests], quests):
            quest["locked"] = bool(earlier and not earlier["finished"])
        return {"xp": sum(quest["xp"] for quest in quests if quest["finished"]), "quests": quests}

    def describe(self, quest: dict, row: sqlite3.Row | None) -> dict:
        started = row is not None
        row = dict(row) if row else dict.fromkeys(("code", "allowed", "played", "reviews", "review", "approved", "finished", "shown", "prediction", "proof", "why"))
        done = [started, bool(row["played"]), bool(row["finished"]), bool(row["shown"])]
        coming = done.index(False) if False in done else len(done)
        if row["finished"]:
            coming = max(coming, 3)
        states = ["Done" if finished else "Skipped" if n < coming else "Next" if n == coming else "Later" for n, finished in enumerate(done)]
        return {
            **{key: quest[key] for key in ("id", "title", "file", "xp", "offer", "task", "goal", "try", "run", "next", "hints", "start")},
            "predict": {key: quest["predict"][key] for key in ("question", "after")} if "predict" in quest else None,
            "prediction": json.loads(row["prediction"]) if row["prediction"] else None,
            "proposal": quest["proposal"] | {"diff": difference(quest["before"], quest["start"], 999)} if "proposal" in quest else None,
            "proof": json.loads(row["proof"]) if row["proof"] else None, "why": row["why"], "ready": ready(quest, row),
            "started": started, "code": row["code"], "allowed": bool(row["allowed"]), "played": bool(row["played"]),
            "reviews": row["reviews"] or 0, "review": json.loads(row["review"]) if row["review"] else None,
            "finished": row["finished"], "shown": bool(row["shown"]),
            "steps": list(zip(quest["steps"], states)),
            "folder": str(self.project(quest)), "change": difference(quest["start"], row["approved"]) if row["approved"] else "",
        }

    def project(self, quest: dict) -> Path:
        return self.folder / "projects" / quest["title"].lower().replace(" ", "-")

    def start(self, quest: str) -> None:
        if next(found for found in self.status()["quests"] if found["id"] == quest)["locked"]:
            raise Refused("Finish the quest before this one first.")
        with self.database() as db:
            db.execute("INSERT OR IGNORE INTO progress (quest, code) VALUES (?, ?)", (quest, QUESTS[quest]["start"]))

    def save(self, quest: str, code: str | None) -> sqlite3.Row:
        """Keep the player's latest code. An old review says nothing about new code, so drop it."""
        if code is not None and code != self.saved(quest)["code"]:
            self.change(quest, "code = ?, review = NULL", code)
        return self.saved(quest)

    def permitted(self, quest: str, code: str | None) -> sqlite3.Row:
        row = self.save(quest, code)
        if not row["allowed"]:
            raise Refused("Allow this project to run code first.")
        return row

    def predict(self, quest: str, guess: str) -> dict:
        """Run the starting code and compare what it really does with the player's guess. Only the first guess counts."""
        row, asked = self.permitted(quest, None), QUESTS[quest].get("predict")
        if not asked or row["prediction"]:
            raise Refused("There is nothing to predict here.")
        if not guess.strip():
            raise Refused("Type your prediction first.")
        output, _ = execute(QUESTS[quest], QUESTS[quest]["start"], "run", asked["typed"])
        found = re.search(asked["find"], output)
        if not found:
            raise Refused("The app did not finish, so there was nothing to compare. Try again.")
        prediction = {"guess": guess.strip(), "actual": found[1], "right": same(guess, found[1])}
        self.change(quest, "prediction = ?, played = 1", json.dumps(prediction))
        return {"output": output, "prediction": prediction}

    def prove(self, quest: str, typed: list[str]) -> dict:
        """Try to break the proposed change. Tries are free, and the first one that breaks it is kept."""
        row, project = self.permitted(quest, None), QUESTS[quest]
        if "proposal" not in project or row["proof"]:
            raise Refused("There is no change to test here.")
        output, _ = execute(project, project["start"], "run", typed)
        result = json.loads(execute(project, project["start"], "prove", typed)[0])
        if result["proved"]:
            self.change(quest, "proof = ?", json.dumps(typed))
        return {"output": output, **result}

    def explain(self, quest: str, why: str) -> None:
        row, why = self.saved(quest), " ".join(why.split())
        if not row["proof"] or row["why"]:
            raise Refused("There is nothing to explain here.")
        if not why:
            raise Refused("Write your explanation first.")
        self.change(quest, "why = ?, played = 1", why)

    def unlocked(self, quest: str, code: str | None) -> sqlite3.Row:
        row = self.permitted(quest, code)
        if not ready(QUESTS[quest], row):
            raise Refused(f"{QUESTS[quest]['next']['try']} first.")
        return row

    def run(self, quest: str, code: str | None, typed: list[str]) -> dict:
        row = self.unlocked(quest, code)
        output, ended = execute(QUESTS[quest], row["code"], "run", typed)
        if typed:
            self.change(quest, "played = 1")
        return {"output": output, "waiting": ended == WAITING, "stopped": ended if isinstance(ended, str) else None}

    def review(self, quest: str, code: str | None) -> dict:
        with self.reviewing:
            row = self.unlocked(quest, code)
            review = grade(QUESTS[quest], row["code"])
            review["approved"] = bool(review["checks"]) and not any(check["problem"] for check in review["checks"])
            review["earned"] = 0
            if review["approved"]:
                if row["code"] != row["approved"]:
                    review["history"] = save_project(self.project(QUESTS[quest]), QUESTS[quest], row["code"], len(review["checks"]), row["why"])
                review["earned"] = 0 if row["finished"] else QUESTS[quest]["xp"]
                self.change(quest, "approved = ?, finished = COALESCE(finished, ?)", row["code"], date.today().isoformat())
            # The code may have changed while the checks ran. Then this review is already out of date.
            self.change(quest, "reviews = reviews + 1, review = CASE WHEN code = ? THEN ? END", row["code"], json.dumps(review))
        return {"review": review}

    def show(self, quest: str) -> None:
        self.change(quest, "shown = (finished IS NOT NULL)")


def ready(quest: dict, row: sqlite3.Row | dict) -> bool:
    """Some quests ask for something before the editor unlocks: a prediction, or what is wrong with a change."""
    return bool(("predict" not in quest or row["prediction"]) and ("proposal" not in quest or row["why"]))


def execute(quest: dict, code: str, mode: str, typed: list[str]) -> tuple[str, int | str]:
    """Run code in its own process and a temporary folder. Returns the output, and the exit code or why it was stopped."""
    stopped = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        write(Path(folder, quest["file"]), code)
        write(Path(folder, "typed.json"), json.dumps(typed))
        checks = HERE / "quests" / quest["id"] / "checks.py"
        process = subprocess.Popen(
            [sys.executable, "-I", "-B", "-X", "utf8", str(HERE / "runner.py"), mode, quest["file"], str(checks)],
            cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )

        def stop(reason: str) -> None:
            stopped.append(reason)
            process.kill()

        timer = threading.Timer(TIME_LIMIT, stop, ["time"])
        timer.start()
        with process:
            # Reading only this much keeps a loop that prints forever from filling the computer's memory.
            output = process.stdout.read(OUTPUT_LIMIT + 1)
            if len(output) > OUTPUT_LIMIT:
                stop("output")
        timer.cancel()
    text = output[:OUTPUT_LIMIT].decode("utf-8", "replace").replace("\r\n", "\n")
    return text, stopped[0] if stopped else process.returncode


def grade(quest: dict, code: str) -> dict:
    output, ended = execute(quest, code, "check", [])
    if ended == "time":
        return {"error": f"The code was still running after {TIME_LIMIT} seconds, so it was stopped. Look for a loop that never ends.", "checks": []}
    try:
        return json.loads(output)
    except json.JSONDecodeError:
        return {"error": "The code stopped before the checks finished.", "checks": []}


def same(guess: str, actual: str) -> bool:
    guess, actual = (text.strip().removeprefix("$").strip() for text in (guess, actual))
    try:
        return Decimal(guess) == Decimal(actual)
    except InvalidOperation:
        return guess.casefold() == actual.casefold()


def difference(before: str, after: str, around: int = 1) -> str:
    return "\n".join(list(difflib.unified_diff(before.splitlines(), after.splitlines(), lineterm="", n=around))[2:])


def write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")


def save_project(folder: Path, quest: dict, code: str, checks: int, why: str | None) -> bool:
    """Save approved code as a normal project folder. Returns False if it has no Git history."""
    program, readme = folder / quest["file"], folder / "README.md"
    earlier = program.exists()
    folder.mkdir(parents=True, exist_ok=True)

    def git(*args: str, check: bool = True) -> str:
        command = ["git", "-C", str(folder), "-c", "commit.gpgsign=false", *args]
        return subprocess.run(command, check=check, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8").stdout

    def commit(message: str, who: tuple[str, ...]) -> None:
        git("add", "-A")
        if git("status", "--porcelain"):
            git(*who, "commit", "-q", "-m", message)

    try:
        if not (folder / ".git").exists():
            git("init", "-q", "-b", "main")
            if not earlier:
                write(program, quest.get("before", quest["start"]))
                commit("Add the starting code from the quest", APP)
                write(program, quest["start"])
                if "before" in quest:
                    commit(quest["proposal"]["title"], APP)
        player = () if git("config", "user.email", check=False).strip() else PLAYER
        commit("Save changes made outside the office", player)
        history = True
    except (OSError, subprocess.CalledProcessError):
        history = False
    # Without Git there is no undo, so never write over a copy the player may have changed.
    if history or not earlier:
        write(program, code)
        if not readme.exists():
            problem = f"The problem, in my own words:\n\n> {why}\n\n" if why else ""
            write(readme, f"""# {quest["title"]}

{quest["about"]}

## Run it

```bash
python {quest["file"]}
```

## What I did

The starting code came from a Miasma Manager quest. {quest["did"]} It passed all {checks} checks.

{problem}My change:

```diff
{difference(quest["start"], code)}
```
""")
    if history:
        commit(quest["commit"] if not earlier else f"Update {quest['file']}", player)
    return history
