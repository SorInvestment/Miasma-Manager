"""Runs the checks of a project in a process of its own, which review.py starts."""
import ast
import builtins
import faulthandler
import importlib
import io
import json
import math
import os
import random
import re
import runpy
import secrets
import shutil
import sys
import time
import traceback
from collections.abc import Sequence
from pathlib import Path

LONGEST_OUTPUT = 20_000
LONGEST_PICTURE = 1200
LONGEST_READ = 6000  # If only the player can judge the screen, they need all of it.
LONGEST_PICKS = 200
LOOKS = 500  # Something picked at random can be right by luck, so look this often.
NOTHING_LEFT = "\n(It asked for more here, but the check types nothing else.)"
PICKED = "(The computer picks "


class TooMuch(BaseException):
    pass


class Different(Exception):
    """The code works, but does something else now. That can be on purpose, while any other problem is a mistake."""


class Screen(io.StringIO):
    """Holds what the program prints, and a picture of the screen that also shows what was typed."""

    def __init__(self) -> None:
        super().__init__()
        self.picture = ""

    def write(self, text: str) -> int:
        if self.tell() > LONGEST_OUTPUT:
            raise TooMuch
        self.picture += text
        return super().write(text)

    def note(self, pick: str) -> None:
        """Show what the computer picks, on a line that the program does not print."""
        above, newline, unfinished = self.picture.rpartition("\n")
        line = above.rpartition("\n")[2]
        if not line.startswith(PICKED):
            above += f"{newline}{PICKED}{pick}.)"
        elif len(line) < LONGEST_PICKS:
            above = f"{above[:-2]}, {pick}.)"
        elif not line.endswith("...)"):
            above = f"{above[:-2]}, ...)"
        self.picture = f"{above}\n{unfinished}"


class Keyboard(io.StringIO):
    """Types the lines of a check, one for each question."""

    def __init__(self, lines: list[str], screen: Screen) -> None:
        super().__init__("".join(f"{line}\n" for line in lines))
        self.screen = screen

    def readline(self, *size: int) -> str:
        line = super().readline(*size)
        if line:
            self.screen.picture += f"<{line.rstrip()}>\n"
        elif not self.screen.picture.endswith(NOTHING_LEFT):
            self.screen.picture += NOTHING_LEFT
        return line


def label(part: object) -> str:
    """How a pick is written: on one line, without the commas and the dot that the line itself has."""
    text = " ".join(str(part).split())
    return text.replace(",", "").rstrip(".") or text or "?"


def names(option: object) -> list[str]:
    """The ways to write a pick, best one first. A card has a rank and a suit, and a question may come with its answer."""
    if isinstance(option, dict):
        option = list(option.values())
    parts = list(map(label, option if isinstance(option, (list, tuple)) and option else [option]))
    whole = " ".join(parts)
    return [whole, *parts] if len(whole) <= 20 else [*parts, whole]


class Luck:
    """Makes random picks come out the way a check says, in the same order, and shows them on the screen.

    The real functions still run, so a mistake in the program gives the same error as always.
    """

    def __init__(self, picks: list[str], screen: Screen) -> None:
        self.picks = list(picks)
        self.screen = screen
        self.mixer = random.Random(0)
        self.real = {name: getattr(random, name) for name in ("choice", "choices", "randint", "randrange", "sample", "shuffle")}
        for name in self.real:
            setattr(random, name, getattr(self, name))
        self.secret, secrets.choice = secrets.choice, self.choice  # Good password programs use this one.

    def end(self) -> None:
        vars(random).update(self.real)
        secrets.choice = self.secret

    def choice(self, seq: Sequence) -> object:
        return self.pick(seq, self.real["choice"](seq))

    def choices(self, population: Sequence, *weights: object, **named: object) -> list:
        return [self.pick(population, other) for other in self.real["choices"](population, *weights, **named)]

    def randint(self, a: int, b: int) -> int:
        return self.pick(range(a, b + 1), self.real["randint"](a, b))

    def randrange(self, *limits: int) -> int:
        return self.pick(range(*limits), self.real["randrange"](*limits))

    def sample(self, population: Sequence, k: int, **named: object) -> list:
        left, chosen = list(population), []
        for other in self.real["sample"](population, k, **named):
            chosen.append(self.pick(left, other if other in left else left[0]))
            left.remove(chosen[-1])
        return chosen

    def shuffle(self, x: list) -> None:
        """Mix it the same way every time. A deck of cards is too long to show, but the ones that a check wants come first."""
        self.mixer.shuffle(x)
        for at in range(len(x)):
            if (place := self.find(x[at:])) is None:
                break
            x.insert(at, x.pop(at + place))
            self.screen.note(names(x[at])[0])

    def pick(self, options: Sequence, other: object) -> object:
        if isinstance(options, range):  # It can be far too long to go through.
            options = [int(wanted) for wanted in self.picks[:1] if re.fullmatch(r"-?\d+", wanted) and int(wanted) in options]
        options = [other, *options]
        chosen = options[self.find(options) or 0]
        self.screen.note(names(chosen)[0])
        return chosen

    def find(self, options: list) -> int | None:
        """Where the next pick is among the options. Once it is found, it is crossed off."""
        for same in (str, str.lower) if self.picks else ():
            for place, option in enumerate(options):
                if same(label(self.picks[0])) in map(same, names(option)):
                    self.picks.pop(0)
                    return place
        return None


def skip_waiting() -> None:
    """Nobody waits for a timer in a check. The clock moves on instead, so the timer still ends."""
    skipped = 0

    def sleep(seconds: float) -> None:
        nonlocal skipped
        if not isinstance(seconds, (int, float)) or seconds < 0:
            wait(seconds)  # It gives the same error as always.
        skipped += seconds

    wait, time.sleep = time.sleep, sleep
    for name in ("time", "monotonic", "perf_counter"):
        setattr(time, name, lambda real=getattr(time, name): real() + skipped)


def matches(value: object, expected: object) -> bool:
    if isinstance(value, float) and isinstance(expected, (int, float)):
        return math.isclose(value, expected, abs_tol=1e-9)
    if isinstance(value, (list, tuple)) and isinstance(expected, (list, tuple)):  # The Manager mixes these up, and a beginner sees no difference.
        return len(value) == len(expected) and all(map(matches, value, expected))
    if isinstance(value, dict) and isinstance(expected, dict):
        return value.keys() == expected.keys() and all(matches(value[key], expected[key]) for key in expected)
    return value == expected


def plain(text: str) -> str:
    """Write 30, 30.0, and 30.00 the same way, because a check is about the answer and not its zeros."""
    return re.sub(r"(\d)(?:\.0+|(\.\d*[1-9])0+)(?!\d)", r"\1\2", text)


def shows(printed: str, expected: str) -> bool:
    # A whole number has to match, so 5 is not found inside 25 or 5.5.
    start = r"(?<!\d)(?<!\d\.)" if expected[0].isdigit() else ""
    end = r"(?!\.?\d)" if expected[-1].isdigit() else ""
    return bool(re.search(start + re.escape(plain(expected)) + end, plain(printed)))


def explain(error: BaseException, folder: Path) -> str:
    """Show the error the way Python does, without temporary paths or lines that belong to this app."""
    frames = [
        traceback.FrameSummary(Path(frame.filename).name, frame.lineno, frame.name, line=frame.line)
        for frame in traceback.extract_tb(error.__traceback__) if Path(frame.filename).parent == folder
    ]
    if isinstance(error, SyntaxError) and error.filename:
        error.filename = Path(error.filename).name
    text = "".join(traceback.format_list(frames[-3:]) + traceback.format_exception_only(type(error), error)).rstrip()
    if isinstance(error, UnboundLocalError):  # Python's own words don't say what to do, and small models never found out.
        name = re.search(r"'(\w+)'", str(error))[1]
        *_, (frame, _) = traceback.walk_tb(error.__traceback__)
        if name in frame.f_globals:
            text += f"\n{name} gets its value outside this function, but the function changes it. Copy it into a new variable at the start of the function, and use only that one from then on."
    return text


def try_call(check: dict) -> str | None:
    code, names = ast.parse(check["call"]), {}
    found = [node for node in ast.walk(code) if isinstance(node, ast.Name)]
    own = {(alias.asname or alias.name).partition(".")[0] for node in ast.walk(code) if isinstance(node, (ast.Import, ast.ImportFrom)) for alias in node.names}
    own |= {node.id for node in found if isinstance(node.ctx, ast.Store)} | vars(builtins).keys()
    for file in reversed(check["files"]):
        if Path(file).exists() and any(node.id not in own for node in found):  # A check can also start the program itself.
            try:
                names |= vars(importlib.import_module(Path(file).stem))
            except EOFError:
                return f"{file} asks a question as soon as it is imported. Put that part under: if __name__ == \"__main__\":"
    if missing := [node.id for node in found if node.id not in names.keys() | own]:
        return f"{missing[0]} is missing from {' and '.join(check['files'])}."
    # A check can do something first, such as saving. Only the last part is compared.
    last = ast.Expression(code.body.pop().value)
    exec(compile(code, "check", "exec"), names)
    lucky = isinstance(last.body, ast.Compare) and any("random" in Path(file).read_text(encoding="utf-8") for file in check["files"] if Path(file).exists())
    enough = time.process_time() + 1
    for _ in range(LOOKS if lucky else 1):
        value, expected = eval(compile(last, "check", "eval"), names), ast.literal_eval(check["gives"])
        if not matches(value, expected):
            raise Different(f"{check['call']} gave {value!r}, but it should {'always ' if lucky else ''}give {expected!r}.", f"{check['call']} gives {value!r}")
        if time.process_time() > enough:
            break
        sys.stdout = io.StringIO()  # What it prints only counts once.
    return None


def try_run(check: dict, folder: Path, screen: Screen, luck: Luck | None) -> str | None:
    program = next((file for file in check["files"] if "__main__" in Path(file).read_text(encoding="utf-8")), check["files"][0])
    sys.argv = [program]
    try:
        runpy.run_path(str(folder / program), run_name="__main__")
    except (SystemExit, EOFError):
        pass
    except TooMuch:
        if NOTHING_LEFT not in screen.picture:  # Or else it asks again and again, because nobody answers.
            raise
    if check.get("look"):
        return None
    if not check["prints"]:
        # Nobody can know what this program prints. It only has to work, and then the player reads it.
        if check["typed"] and not sys.stdin.tell():
            return f"The program never asked for anything. A person wants to type <{check['typed'][0]}> at the first question."
        return None if screen.getvalue().strip() else "The program showed nothing."
    if shows(screen.getvalue(), check["prints"]):
        return None
    problem = f"The program never printed {check['prints']!r}." + (f" It belongs right after <{check['after']}> is typed." if check.get("after") else "")
    if luck and luck.picks:
        problem += f" The computer has to pick {luck.picks[0]} in this check, but it never did. Pick numbers with random.randint(first, last), and anything else with random.choice(options)."
    raise Different(problem, "the screen")


def attempt(check: dict, folder: Path) -> dict:
    used, inside = set(), f"{folder}{os.sep}"

    def record(frame, event, _):
        if event == "call" and frame.f_code.co_filename.startswith(inside):
            used.add((Path(frame.f_code.co_filename).name, frame.f_code.co_firstlineno))

    sys.stdout = screen = Screen()
    sys.stdin = Keyboard(check.get("typed", []), screen)
    # A check gives the same result every time. Only someone who tries the program needs real luck, and brings a seed for it.
    luck = None if "seed" in check else Luck(check.get("picks", []), screen)
    random.seed(check.get("seed", 0))
    now = None
    sys.setprofile(record)
    try:
        problem = try_call(check) if "call" in check else try_run(check, folder, screen, luck)
    except Different as error:
        problem, now = error.args
    except TooMuch:
        problem = "It printed too much. Look for a loop that never ends."
    except (Exception, SystemExit) as error:
        problem = explain(error, folder)
    finally:
        sys.setprofile(None)
        if luck:
            luck.end()
    picture, note, _ = screen.picture.partition(NOTHING_LEFT)
    picture += note
    if not check.get("look"):
        picture, longest = picture.strip("\n"), LONGEST_PICTURE if problem or check.get("prints") else LONGEST_READ
        if len(picture) > longest:
            picture = "...\n" + picture[-longest:].partition("\n")[2]
    shown = (picture or "(nothing)") if "prints" in check else ""
    return {"problem": problem, "now": now and (shown or now), "used": sorted(used), "screen": shown}


def main() -> None:
    source, work = Path(sys.argv[1]), Path(sys.argv[2])
    # The app stops this process when time is up. If the app was closed first, the process has to end by itself.
    faulthandler.dump_traceback_later(float(sys.argv[3]), exit=True)
    skip_waiting()
    checks = json.loads((work / "checks.json").read_text(encoding="utf-8"))
    with open(work / "results.jsonl", "w", encoding="utf-8") as results:
        for number, check in enumerate(checks):
            result = None
            if "call" in check:
                # The Manager writes the calls of one step as a story: save something, then look at it. So saved files stay between them.
                result = run_in(work / f"story{check.get('step', '')}", source, check)
            if result is None or result["problem"]:
                # It can also be meant to stand alone. The program always is, because it starts with nothing saved.
                alone = run_in(work / str(number), source, check)
                result = alone if result is None or not alone["problem"] else result
            results.write(json.dumps(result) + "\n")
            results.flush()


def run_in(folder: Path, source: Path, check: dict) -> dict:
    """Run one check in its own folder, with fresh imports."""
    if not folder.exists():
        shutil.copytree(source, folder)
    os.chdir(folder)
    sys.path.insert(0, str(folder))
    result = attempt(check, folder)
    sys.path.remove(str(folder))
    for name in [name for name, module in sys.modules.items() if str(folder) in str(getattr(module, "__file__", ""))]:
        del sys.modules[name]
    return result


if __name__ == "__main__":
    main()
