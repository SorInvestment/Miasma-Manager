"""A project folder: safe file access, checkpoints, and undo."""
import re
import shutil
import subprocess
import sys
from pathlib import Path

APP = ("Miasma Manager", "office@localhost")
PLAYER = ("Player", "player@localhost")


class Refused(Exception):
    """Something can't be done. The message is written for the player."""


PART_OF_PYTHON = {module.lower() for module in sys.stdlib_module_names}


def safe_name(name: str) -> str:
    """A file called math.py would hide Python's own math, so call it my_math.py."""
    return f"my_{name}" if name.removesuffix(".py").lower() in PART_OF_PYTHON else name


def file_problem(name: str) -> str | None:
    """Say what is wrong with a file name an agent wants to use, or None if it is fine."""
    if not re.fullmatch(r"[A-Za-z_]\w*\.py", name, re.ASCII):
        return f"{name!r} is not a plain Python file name, such as game.py."
    if safe_name(name) != name:
        return f"{name} has the same name as a part of Python, which would break imports."
    return None


class Project:
    def __init__(self, root: Path) -> None:
        self.root = root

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

    def path(self, name: str) -> Path:
        """Turn a file name into a path that is certain to be inside this project."""
        path = self.root / name
        inside = path.resolve().parent == self.root.resolve()
        if file_problem(name) or path.is_symlink() or not inside:
            raise Refused(f"{name!r} is outside this project, so it was not opened.")
        return path

    def files(self) -> dict[str, str]:
        """Every Python file directly in the project. Links that lead somewhere else are left out."""
        found = sorted(path for path in self.root.glob("*.py") if path.is_file() and not path.is_symlink())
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
