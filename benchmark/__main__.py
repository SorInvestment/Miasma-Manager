import argparse
import json
import os
import platform
import re
import subprocess
import sys
import time
import traceback
import urllib.error
from pathlib import Path

from engine import ollama, page
from engine.__main__ import FOLDER
from engine.awake import awake
from engine.libraries import LIBRARIES
from engine.page import find_browsers

from . import libraries, project
from .changes import NEWEST, SETS, changes_id, judge, try_change
from .client import OPTIONS, ask, call, find_ollama, own_ollama, read_chip
from .coding import coding_report, rules_id, try_task
from .grade import grade, grade_code
from .memory import Peak
from .report import build_chip_report, build_page_report, build_report, build_retry_report, is_chip_better
from .retry import practice, retry, retry_id
from .tasks import Task, load_tasks, suite_id

RESULTS = Path(__file__).parent / "results"
MODELS = ["qwen2.5-coder:7b", "qwen3.5:4b", "granite4:tiny-h"]
DEFAULT = "qwen3.5:4b"
NEWER = ["nemotron-3.5-bolt:e2b"]


def read_results(suite: str, name: str = "results.jsonl") -> list[dict]:
    path = RESULTS / name
    if not path.exists():
        return []
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    return [row for row in rows if row["suite"] == suite]


def read_retries(suite: str) -> list[dict]:
    current = retry_id(load_tasks())
    return [row for row in read_results(suite, "retries.jsonl") if row["retry_rules"] == current]


def save_row(name: str, row: dict) -> None:
    with open(RESULTS / name, "a", encoding="utf-8") as file:
        file.write(json.dumps(row) + "\n")


def write_report(suite: str) -> None:
    results = read_results(suite)
    if not results:
        sys.exit("No results for the current tasks yet.")
    path = RESULTS / "REPORT.md"
    retries, pages = read_retries(suite), {name: read_results(changes_id(changes), "pages.jsonl") for name, changes in SETS.items()}
    now = [row for row in pages[NEWEST] if row["way"] == way()]
    path.write_text(build_report(results, pages=now, retries=retries) + build_retry_report(results, retries) + "".join(build_page_report(rows, name) for name, rows in pages.items()) + coding_report([row for row in read_results(suite, "coding.jsonl") if row["rules"] == rules_id()]) + build_chip_report(read_results(suite, "chip.jsonl")), encoding="utf-8")
    print(f"Report saved to {path}")


def check() -> None:
    """Prove the grader works: reference solutions pass, and unfinished code fails."""
    bad = 0
    for task in load_tasks():
        if task.group == "plan":
            passed, detail = grade(task, task.solution["plan.md"])
            start_passes = grade(task, "Sure, sounds fun!")[0]
        else:
            reply = "\n".join(f"FILE: {name}\n```python\n{code}```" for name, code in task.solution.items())
            passed, detail = grade(task, reply)
            start_passes = grade_code(task, task.start)[0] or practice(task, task.start) is None
            errors = practice(task, task.solution)
            if errors:
                passed, detail = False, f"practice tests: {errors}"
        ok = passed and not start_passes
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {task.id}" + ("" if ok else f": {detail}, unfinished code passes: {start_passes}"))
    if not find_browsers():
        print("The changes to web pages were left out, because they need Edge, Chrome, or Chromium.")
    for change in sum(SETS.values(), []) if find_browsers() else []:
        problem, start_passes = judge(change, change.solution), judge(change, change.start) is None
        bad += bool(problem) or start_passes
        print(f"{'ok  ' if not problem and not start_passes else 'FAIL'} page/{change.id}" + (f": {problem}" if problem else ": the unfinished page passes" if start_passes else ""))
    if bad:
        sys.exit(f"{bad} tasks are broken")


def connect(models: list[str]) -> tuple[str, dict[str, dict]]:
    """Return Ollama's version and the installed models, or stop with a clear message."""
    try:
        version = call("/api/version")["version"]
        installed = {item["name"]: item for item in call("/api/tags")["models"]}
    except urllib.error.URLError:
        sys.exit("Ollama is not running. Install it from https://ollama.com, open it, then try again.")
    missing = [model for model in models if model not in installed]
    if missing:
        sys.exit("Download these models first:\n" + "\n".join(f"  ollama pull {model}" for model in missing))
    return version, installed


def load(model: str) -> dict:
    """Get a model ready, and return where and how big it is."""
    call("/api/chat", {"model": model, "messages": [], "options": OPTIONS}, 600)
    return next((item for item in call("/api/ps")["models"] if item["name"] == model), {})


def attempt(task: Task, model: str, number: int, timeout: float, suite: str, version: str, loaded: dict) -> dict:
    started = time.monotonic()
    response = ask(model, task.messages(), number, timeout)
    seconds = time.monotonic() - started
    if response is None:
        reply, passed, detail = "", False, f"no answer within {timeout:.0f}s"
        response = {}
    else:
        reply = response["message"]["content"]
        passed, detail = grade(task, reply)
        if not passed and response.get("done_reason") == "length":
            detail = "reply was cut off at the length limit"
    duration = response.get("eval_duration", 0)
    print(f"  {'pass' if passed else 'FAIL'} {task.id} ({seconds:.0f}s)" + ("" if passed else f": {detail}"), flush=True)
    return {
        "suite": suite, "model": model, "task": task.id, "run": number, "passed": passed, "detail": detail,
        "seconds": round(seconds, 1),
        "tokens": response.get("eval_count", 0),
        "tokens_per_second": round(response["eval_count"] / duration * 1e9, 1) if duration else None,
        "memory_gb": round(loaded.get("size", 0) / 1e9, 1),
        "quantization": loaded.get("details", {}).get("quantization_level"),
        "digest": loaded.get("digest", "")[:12],
        "ollama": version,
        "system": f"{platform.system()} {platform.machine()}, {os.cpu_count()} threads",
        "reply": reply,
    }


def run(models: list[str], runs: int, timeout: float) -> None:
    tasks = load_tasks()
    suite = suite_id(tasks)
    version, _ = connect(models)
    RESULTS.mkdir(exist_ok=True)
    done = {(row["model"], row["task"], row["run"]) for row in read_results(suite)}
    # Finish a full pass of every model before starting the next one, so stopping early still gives a fair comparison.
    for number in range(1, runs + 1):
        for model in models:
            todo = [task for task in tasks if (model, task.id, number) not in done]
            if not todo:
                continue
            print(f"\nPass {number} of {runs}: {model} (loading)", flush=True)
            loaded = load(model)
            for task in todo:
                save_row("results.jsonl", attempt(task, model, number, timeout, suite, version, loaded))
            call("/api/generate", {"model": model, "keep_alive": 0}, 60)
    write_report(suite)


def run_retries(models: list[str] | None, timeout: float) -> None:
    tasks = {task.id: task for task in load_tasks()}
    suite, rules = suite_id(list(tasks.values())), retry_id(list(tasks.values()))
    first_answers = [row for row in read_results(suite) if tasks[row["task"]].group != "plan"]
    models = models or list(dict.fromkeys(row["model"] for row in first_answers))
    if not any(row["model"] in models for row in first_answers):
        sys.exit("Retries start from saved first answers. Run this first:\n  python -m benchmark run")
    connect(models)
    done = {(row["model"], row["task"], row["run"]) for row in read_retries(suite)}
    for model in models:
        todo = [row for row in first_answers if row["model"] == model and (model, row["task"], row["run"]) not in done]
        print(f"\nRetries: {model}, {len(todo)} saved answers to check", flush=True)
        for first in todo:
            seed = first["run"] * 100
            result = retry(
                tasks[first["task"]], first["reply"],
                lambda messages, n, temperature: ask(model, messages, seed + n, timeout, temperature),
            )
            save_row("retries.jsonl", {
                "suite": suite, "retry_rules": rules, "model": model, "task": first["task"], "run": first["run"],
                "first_passed": first["passed"], **result,
            })
            if result["fixes"] or not result["passed"]:
                before, after = ("pass" if passed else "FAIL" for passed in (first["passed"], result["passed"]))
                print(f"  {before} -> {after} {first['task']}, run {first['run']}: {result['fixes']} fixes ({result['seconds']:.0f}s)", flush=True)
        call("/api/generate", {"model": model, "keep_alive": 0}, 60)
    write_report(suite)


def way(drafts: int = 3, second: str | None = None) -> str:
    """How the engine gets to an answer. Results of different ways are never mixed."""
    return "sharper checks, " + "best of 3, then " * (drafts > 1) + "up to 3 fixes" + (f", then {second}" if second else "")


def run_pages(name: str, models: list[str], runs: int, drafts: int, second: str | None) -> None:
    """Let the app's own engine make a set of ten changes to two small pages, several times each."""
    print(f"\nThe {name} set, {way(drafts, second)}", flush=True)
    connect([*models, second] if second else models)
    changes, suite = SETS[name], changes_id(SETS[name])
    RESULTS.mkdir(exist_ok=True)
    done = {(row["model"], row["change"], row["run"]) for row in read_results(suite, "pages.jsonl") if row["way"] == way(drafts, second)}
    for number in range(1, runs + 1):
        for model in models:
            todo = [change for change in changes if (model, change.id, number) not in done]
            if todo:
                print(f"\nPass {number} of {runs}: {model}", flush=True)
            for change in todo:
                with Peak() as peak:
                    row = try_change(change, model, ollama.chat, number, drafts, second)
                save_row("pages.jsonl", {"suite": suite, "way": way(drafts, second), "memory_gb": peak.gb, **row})
                word = "pass" if row["passed"] else "WRONG, but the app said it passed" if row["accepted"] else "FAIL"
                print(f"  {word}: {change.id}, {row['fixes']} fixes ({row['seconds']:.0f}s, up to {peak.gb} GB)" + ("" if row["passed"] else f": {row['detail']}"), flush=True)
    if read_results(suite_id(load_tasks())):
        write_report(suite_id(load_tasks()))
    print(build_page_report(read_results(suite, "pages.jsonl"), name))


def models_folder(model: str) -> str:
    """Where the player's Ollama keeps its models. It can be moved in the app's settings, and a second Ollama doesn't know about that."""
    source = re.search(r"^FROM (.+)$", call("/api/show", {"model": model})["modelfile"], re.MULTILINE)
    return str(Path(source[1].strip().strip('"')).parent.parent)


def test_chip(folder: str, timeout: float) -> bool:
    """Give the default model the same tasks on the processor and on the built-in graphics chip. Say whether the chip is better."""
    tasks = load_tasks()
    suite = suite_id(tasks)
    # One task of each kind is enough for the processor, because its full results exist already. The chip also has to get them right.
    some = [task for task in tasks if task.id == next(other.id for other in tasks if other.group == task.group)]
    for place, chosen in (("processor", some), ("chip", tasks)):
        done = {row["task"] for row in read_results(suite, "chip.jsonl") if row["place"] == place}
        todo = [task for task in chosen if task.id not in done]
        if not todo:
            continue
        print(f"\n{DEFAULT} on the {'built-in graphics chip' if place == 'chip' else 'processor'} (loading)", flush=True)
        log = RESULTS / f"ollama-{place}.log"
        with own_ollama(log, OLLAMA_MODELS=folder, OLLAMA_IGPU_ENABLE="1" if place == "chip" else "0"):
            version, loaded = call("/api/version")["version"], load(DEFAULT)
            chip, layers = read_chip(log.read_text(encoding="utf-8", errors="replace"))
            if place == "chip" and not chip:
                print("  Ollama found no graphics chip that it can use, so everything stays on the processor.")
                return False
            for task in todo:
                save_row("chip.jsonl", {**attempt(task, DEFAULT, 1, timeout, suite, version, loaded), "place": place, "chip": chip, "layers": layers})
    return is_chip_better(read_results(suite, "chip.jsonl"))


def test_laptop(models: list[str], runs: int, timeout: float) -> None:
    """Everything that the next build needs to know about this laptop. Nothing in the player's own Ollama is changed."""
    _, installed = connect([DEFAULT])
    for model in models:
        if model not in installed:
            print(f"Downloading {model}", flush=True)
            subprocess.run([find_ollama(), "pull", model], check=True)
    folder = models_folder(DEFAULT)
    for loaded in call("/api/ps")["models"]:  # Only one model fits into memory.
        call("/api/generate", {"model": loaded["name"], "keep_alive": 0}, 60)
    RESULTS.mkdir(exist_ok=True)
    try:
        better = test_chip(folder, timeout)
    except OSError as error:  # A graphics driver can crash under this load. The processor still works.
        print(f"  Ollama stopped on the graphics chip: {error}")
        better = False
    print(f"\nThe newer models run on the {'built-in graphics chip' if better else 'processor'}.", flush=True)
    with own_ollama(RESULTS / "ollama-newer.log", OLLAMA_MODELS=folder, OLLAMA_IGPU_ENABLE="1" if better else "0"):
        run(models, runs, timeout)
        run_retries([*models, DEFAULT], timeout)  # The practice tests have changed, so the default model's old retries don't count anymore.
    print("\n" + (RESULTS / "REPORT.md").read_text(encoding="utf-8").partition("\n## Failures")[0])
    print(build_chip_report(read_results(suite_id(load_tasks()), "chip.jsonl")))


def run_coding(model: str, runs: int) -> None:
    """Let the app's own engine do the coding tasks, several times each."""
    connect([model])
    tasks, suite, rules = [task for task in load_tasks() if task.group != "plan"], suite_id(load_tasks()), rules_id()
    RESULTS.mkdir(exist_ok=True)

    def saved() -> list[dict]:
        return [row for row in read_results(suite, "coding.jsonl") if row["rules"] == rules]

    done = {(row["model"], row["task"], row["run"]) for row in saved()}
    for number in range(1, runs + 1):
        for task in tasks:
            if (model, task.id, number) in done:
                continue
            row = try_task(task, model, ollama.chat, number)
            save_row("coding.jsonl", {"suite": suite, "rules": rules, **row})
            word = "pass" if row["passed"] else "WRONG, but the app said it passed" if row["accepted"] else "stuck"
            print(f"  {word}: {task.id}, run {number} of {runs}, {row['fixes']} fixes ({row['seconds']:.0f}s)", flush=True)
    print(coding_report(saved()))
    write_report(suite)


def run_project(model: str, number: int) -> None:
    """Let the team build one big project from a long wish, in parts. A new number starts a new project."""
    connect([model])
    folder = FOLDER / "tries" / f"project-{model.replace(':', '-').replace('/', '-')}-{number}"
    print(f"\nBuilding in {folder}", flush=True)
    result = project.build(folder, model, ollama.chat, lambda event: print(f"  {event['who']}: {event['text'].splitlines()[0]}", flush=True))
    report = project.project_report(result)
    (folder / "RESULTS.md").write_text(report, encoding="utf-8", newline="\n")
    print(report)


def prove_libraries() -> None:
    """Load every library and judge every scripted answer in the browser of this computer. Without that, no result of the AI means anything."""
    print("\nFirst, without the AI: does each library load here, and can this computer tell a right page from a wrong one?", flush=True)
    bad = []
    for name, library in LIBRARIES.items():
        began = time.monotonic()
        problems = libraries.prove(name)
        bad += problems
        print(f"  {'no' if problems else 'ok'}  {library.title}: {library.version} ({time.monotonic() - began:.0f}s)", flush=True)
    print(f"  in {page.works[0] if page.works and page.works[0] else 'a normal window'}")
    if bad:
        sys.exit("\nStopped before the AI did anything, because its results would be wrong on this computer:\n" + "\n".join(f"- {problem}" for problem in bad))


def run_libraries(model: str, runs: int) -> None:
    """Measure whether the AI can use the libraries. Nothing is fetched, and every answer is saved right away."""
    connect([model])
    prove_libraries()
    suite = libraries.requests_id()
    RESULTS.mkdir(exist_ok=True)

    def saved() -> list[dict]:
        return [row for row in read_results(suite, "libraries.jsonl") if row["model"] == model and libraries.still_counts(row)]

    done, todo, crashed = {(row["request"], row["way"], row["run"]) for row in saved()}, libraries.order(runs), 0
    left = [(number, one, way) for number, one, way in todo if (one.id, way, number) not in done]
    print(f"\n{len(todo) - len(left)} of {len(todo)} are done already." if done else f"\n{len(todo)} to do.", flush=True)
    skipped = set()
    for place, (number, one, way) in enumerate(left, start=len(todo) - len(left) + 1):
        if runs == libraries.RUNS and (certain := libraries.settled([row for row in saved() if row["library"] == one.library])):
            if one.library not in skipped:
                print(f"  Skipping the rest of {LIBRARIES[one.library].title}. {LIBRARIES[one.library].version} {certain}", flush=True)
            skipped.add(one.library)
            continue
        try:
            with Peak() as peak:
                row = libraries.try_request(one, way, model, ollama.chat, number)
        except ollama.ModelError:
            raise
        except Exception:  # A mistake in this program must not end a run of many hours. The same command tries these again.
            crashed += 1
            with open(RESULTS / "libraries-crashes.txt", "a", encoding="utf-8") as file:
                file.write(f"{one.id}, {way}, try {number}\n{traceback.format_exc()}\n")
            print(f"  {place} of {len(todo)}: CRASHED, and not counted: {one.id}, {way}", flush=True)
            continue
        save_row("libraries.jsonl", {"suite": suite, "memory_gb": peak.gb, **row})
        word = "right" if row["passed"] else "WRONG, but it passed the app's check" if row["accepted"] else "stuck"
        print(f"  {place} of {len(todo)}: {word}: {one.id}, {way}, try {number}, {row['fixes']} fixes ({row['seconds']:.0f}s)", flush=True)
    report = libraries.library_report(saved(), runs)
    (RESULTS / "LIBRARIES.md").write_text(report.lstrip(), encoding="utf-8", newline="\n")
    print(f"{report}\nReport saved to {RESULTS / 'LIBRARIES.md'}")
    if crashed:
        print(f"{crashed} crashed. Why is in {RESULTS / 'libraries-crashes.txt'}. Run the same command again to try only those.")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m benchmark", description="Test local AI models on beginner Python tasks.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="test the grader itself, no AI needed")
    commands.add_parser("report", help="rebuild the report from saved results")
    runner = commands.add_parser("run", help="run the benchmark, or continue one that was stopped")
    runner.add_argument("--models", nargs="+", default=MODELS)
    runner.add_argument("--runs", type=int, default=5, help="passes over all 20 tasks (default 5)")
    runner.add_argument("--timeout", type=float, default=600, help="seconds allowed per answer (default 600)")
    retrier = commands.add_parser("retry", help="let models fix failed answers from a finished run, using practice tests")
    retrier.add_argument("--models", nargs="+", help="default: every model with saved answers")
    retrier.add_argument("--timeout", type=float, default=600, help="seconds allowed per answer (default 600)")
    pages = commands.add_parser("pages", help="let the app make ten changes to two small web pages, or continue a test that was stopped")
    pages.add_argument("--set", default=NEWEST, choices=SETS, help="which ten changes (default: the newest ones, because the engine was improved with the others)")
    pages.add_argument("--models", nargs="+", default=[DEFAULT])
    pages.add_argument("--runs", type=int, default=3, help="passes over all 10 changes (default 3)")
    pages.add_argument("--drafts", type=int, nargs="+", default=[3], choices=(1, 3), help="how many answers the agent may give before the first fix (default 3, as in the app). Use 1 3 to compare both")
    pages.add_argument("--second", help="a second model that starts over when the first one is stuck")
    coder = commands.add_parser("coding", help="let the app's own engine do the 16 coding tasks, or continue a test that was stopped")
    coder.add_argument("--model", default=DEFAULT)
    coder.add_argument("--runs", type=int, default=5, help="passes over all 16 coding tasks (default 5)")
    big = commands.add_parser("project", help="let the team build one big project in parts, working alone, or continue one that was stopped")
    big.add_argument("--model", default=DEFAULT)
    big.add_argument("--number", type=int, default=1, help="a new number starts a new project (default 1)")
    shelf = commands.add_parser("libraries", help="measure whether the AI can use the four libraries, or continue a test that was stopped")
    shelf.add_argument("--model", default=DEFAULT)
    shelf.add_argument("--runs", type=int, default=libraries.RUNS, help=f"tries for each request and way (default {libraries.RUNS})")
    shelf.add_argument("--check", action="store_true", help="only load each library and judge the scripted answers, no AI needed")
    laptop = commands.add_parser("laptop", help="test the built-in graphics chip, then newer models, or continue a test that was stopped")
    laptop.add_argument("--models", nargs="+", default=NEWER)
    laptop.add_argument("--runs", type=int, default=5, help="passes over all 20 tasks for each newer model (default 5)")
    laptop.add_argument("--timeout", type=float, default=600, help="seconds allowed per answer (default 600)")
    args = parser.parse_args()
    if args.command == "check":
        check()
    elif args.command == "libraries" and args.check:
        prove_libraries()
    elif args.command == "report":
        write_report(suite_id(load_tasks()))
    else:
        try:
            if args.command == "retry":
                run_retries(args.models, args.timeout)
            elif args.command == "pages":
                for drafts in args.drafts:
                    run_pages(args.set, args.models, args.runs, drafts, args.second)
            elif args.command == "coding":
                run_coding(args.model, args.runs)
            elif args.command == "libraries":
                with awake():
                    run_libraries(args.model, args.runs)
            elif args.command == "project":
                run_project(args.model, args.number)
            elif args.command == "laptop":
                test_laptop(args.models, args.runs, args.timeout)
            else:
                run(args.models, args.runs, args.timeout)
        except KeyboardInterrupt:
            print("\nStopped. Run the same command again to continue.")
        except ollama.ModelError as error:
            sys.exit(f"\n{error}\nRun the same command again to continue.")


if __name__ == "__main__":
    main()
