"""A project folder: safe file access, checkpoints, and undo."""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

APP = ("Homegrown", "office@localhost")
PLAYER = ("Player", "player@localhost")
PAGE = ["index.html", "style.css", "script.js"]  # A project for the browser has exactly these files.
SAVED = "saved.json"  # What the player has entered on their page. It never goes into Git.
FAILURES = "failures.jsonl"  # Every wrong answer of an agent, one on each line. It never goes into Git either.
MOST_SAVED = 5_000_000  # A browser stops a page at about the same size.


class Refused(Exception):
    """Something can't be done. The message is written for the player."""


PART_OF_PYTHON = {module.lower() for module in sys.stdlib_module_names}


def safe_name(name: str) -> str:
    """A file called math.py would hide Python's own math, so call it my_math.py."""
    return f"my_{name}" if name.removesuffix(".py").lower() in PART_OF_PYTHON else name


def file_problem(name: str, page: bool = False) -> str | None:
    """Say what is wrong with a file name an agent wants to use, or None if it is fine."""
    if page:
        return None if name in PAGE else f"{name!r} is not one of the page's files: {', '.join(PAGE)}."
    if not re.fullmatch(r"[A-Za-z_]\w*\.py", name, re.ASCII):
        return f"{name!r} is not a plain Python file name, such as game.py."
    if safe_name(name) != name:
        return f"{name} has the same name as a part of Python, which would break imports."
    return None


def texts(saved: object) -> dict[str, str]:
    """Make sure that this is what a page can save."""
    if not isinstance(saved, dict) or not all(isinstance(value, str) for value in saved.values()):
        raise ValueError("A page saves only texts.")
    return saved


def merge(now: dict[str, str], base: dict[str, str], after: dict[str, str]) -> dict[str, str] | None:
    """Make the change from base to after in files that look different by now. None if both changed the same lines."""
    merged = dict(now)
    for name in after:
        old, new = base.get(name, ""), after[name]
        if new == old or now.get(name) == new:
            continue
        if now.get(name, "") == old:
            merged[name] = new
            continue
        with tempfile.TemporaryDirectory(prefix="homegrown-") as folder:
            paths = [Path(folder) / part for part in ("now", "base", "after")]
            for path, code in zip(paths, (now.get(name, ""), old, new)):
                path.write_text(code, encoding="utf-8", newline="\n")
            result = subprocess.run(["git", "merge-file", "-p", *map(str, paths)], stdin=subprocess.DEVNULL, capture_output=True)
        if result.returncode:
            return None
        merged[name] = result.stdout.decode("utf-8")
    return merged


class Project:
    def __init__(self, root: Path, page: bool = False) -> None:
        self.root = root
        self.page = page

    def git(self, *args: str, check: bool = True) -> str:
        # Name the repository exactly. Otherwise Git could pick one from a folder above this one.
        command = ["git", f"--git-dir={self.root / '.git'}", f"--work-tree={self.root}", "-c", "commit.gpgsign=false", *args]
        if not self.root.is_dir():
            raise Refused(f"This project's folder is gone: {self.root}")
        result = subprocess.run(command, cwd=self.root, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8")
        if check and result.returncode:
            raise Refused(f"Git could not do that: {result.stderr.strip() or result.stdout.strip()}")
        return result.stdout.strip()

    def create(self) -> None:
        if self.root.exists():
            raise Refused("There is already a project with that name.")
        if not shutil.which("git"):
            raise Refused("Git is needed to save and undo changes. Install it from https://git-scm.com, then try again.")
        self.root.mkdir(parents=True)
        self.git("init", "-q", "-b", "main")
        self.git("config", "core.autocrlf", "false")
        (self.root / ".gitignore").write_text("__pycache__/\n", encoding="utf-8", newline="\n")
        self.commit("Start the project", APP)

    def start_page(self, files: dict[str, str]) -> None:
        """Write the page that a project for the browser starts from. What the player enters or exports stays out of Git."""
        (self.root / ".gitignore").write_text(f"{SAVED}\n{SAVED}.new\nmy-*.html\n", encoding="utf-8", newline="\n")
        self.apply(files, "Start with a page that works", APP)

    def saved(self) -> dict[str, str]:
        """What the page has saved, the way a browser keeps it: texts by name."""
        path = self.root / SAVED
        if path.is_symlink() or not path.is_file():
            return {}
        try:
            return texts(json.loads(path.read_text(encoding="utf-8")))
        except ValueError:
            raise Refused(f"{path} can't be read, so your page was not opened. Repair that file, or move it away to start empty.") from None

    def save(self, saved: dict[str, str]) -> None:
        path, text = self.root / SAVED, json.dumps(texts(saved), ensure_ascii=False, indent=1)
        if path.is_symlink() or len(text) > MOST_SAVED:
            raise Refused("This is too much to save for one page." if not path.is_symlink() else f"{path} leads somewhere else, so nothing was saved.")
        # A half written file would lose everything, so only a complete one takes its place.
        new = path.with_name(f"{SAVED}.new")
        new.write_text(text, encoding="utf-8")
        new.replace(path)

    def note_failure(self, failure: dict) -> None:
        """Keep a wrong answer with everything that is needed to try the same task again."""
        path, hidden = self.root / FAILURES, self.root / ".git" / "info" / "exclude"
        if path.is_symlink():
            return
        # Projects from before this file existed don't have it in their .gitignore, and that one belongs to the player.
        known = hidden.read_text(encoding="utf-8") if hidden.is_file() else ""
        if FAILURES not in known.splitlines():
            hidden.parent.mkdir(exist_ok=True)
            hidden.write_text(f"{known.rstrip()}\n{FAILURES}\n".lstrip(), encoding="utf-8", newline="\n")
        with path.open("a", encoding="utf-8", newline="\n") as file:
            file.write(json.dumps(failure, ensure_ascii=False) + "\n")

    def path(self, name: str) -> Path:
        """Turn a file name into a path that is certain to be inside this project."""
        path = self.root / name
        inside = path.resolve().parent == self.root.resolve()
        if file_problem(name, self.page) or path.is_symlink() or not inside:
            raise Refused(f"{name!r} is outside this project, so it was not opened.")
        return path

    def files(self) -> dict[str, str]:
        """Every Python file directly in the project, or the files of its page. Links that lead somewhere else are left out."""
        paths = [self.root / name for name in PAGE] if self.page else sorted(self.root.glob("*.py"))
        found = [path for path in paths if path.is_file() and not path.is_symlink()]
        return {path.name: path.read_text(encoding="utf-8") for path in found}

    def commit(self, message: str, author: tuple[str, str] | None = None) -> str:
        """Save everything as it is now. Returns the newest checkpoint, new or not."""
        self.git("add", "-A")
        if self.git("status", "--porcelain"):
            known = self.git("config", "user.email", check=False)
            who = () if known else ("-c", f"user.name={PLAYER[0]}", "-c", f"user.email={PLAYER[1]}")
            by = (f"--author={author[0]} <{author[1]}>",) if author else ()
            self.git(*who, "commit", "-q", "--no-verify", *by, "-m", message)
        return self.git("rev-parse", "HEAD")

    def apply(self, files: dict[str, str], message: str, author: tuple[str, str]) -> str:
        """Save a checkpoint, then write the files and save them as one change that can be undone."""
        paths = {self.path(name): code for name, code in files.items()}
        self.commit("Save my own changes")
        for path, code in paths.items():
            path.write_text(code, encoding="utf-8", newline="\n")
        return self.commit(message, author)

    def undo(self, change: str, message: str) -> None:
        """Take one change back out. Anything the player did after it stays."""
        self.commit("Save my own changes")
        try:
            self.git("revert", "--no-commit", change)
        except Refused:
            self.git("reset", "-q", "--hard", "HEAD")
            raise Refused("You have edited the same lines since then, so undoing would lose your work. Nothing was changed.") from None
        self.commit(message)
