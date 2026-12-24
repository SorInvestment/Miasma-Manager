import argparse
import json
import os
import platform
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from .grade import grade, grade_code
from .report import build_report, build_retry_report
from .retry import practice, retry, retry_id
from .tasks import load_tasks, suite_id

OLLAMA = "http://127.0.0.1:11434"
RESULTS = Path(__file__).parent / "results"
MODELS = ["qwen2.5-coder:7b", "qwen3.5:4b", "granite4:tiny-h"]
OPTIONS = {"temperature": 0.2, "num_ctx": 4096, "num_predict": 2048}


def call(path: str, body: dict | None = None, timeout: float = 30) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(OLLAMA + path, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def ask(model: str, messages: list[dict], seed: int, timeout: float, temperature: float = OPTIONS["temperature"]) -> dict | None:
    """Return Ollama's response, or None if the model ran out of time."""
    body = {"model": model, "messages": messages, "stream": False, "think": False, "options": {**OPTIONS, "seed": seed, "temperature": temperature}}
    try:
        return call("/api/chat", body, timeout)
    except TimeoutError:
        return None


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
    path.write_text(build_report(results) + build_retry_report(results, read_retries(suite)), encoding="utf-8")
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


def run(models: list[str], runs: int, timeout: float) -> None:
    tasks = load_tasks()
    suite = suite_id(tasks)
    version, installed = connect(models)
    RESULTS.mkdir(exist_ok=True)
    done = {(row["model"], row["task"], row["run"]) for row in read_results(suite)}
    # Finish a full pass of every model before starting the next one, so stopping early still gives a fair comparison.
    for number in range(1, runs + 1):
        for model in models:
            todo = [task for task in tasks if (model, task.id, number) not in done]
            if not todo:
                continue
            print(f"\nPass {number} of {runs}: {model} (loading)", flush=True)
            call("/api/chat", {"model": model, "messages": [], "options": OPTIONS}, 600)
            loaded = next((item for item in call("/api/ps")["models"] if item["name"] == model), {})
            for task in todo:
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
                row = {
                    "suite": suite, "model": model, "task": task.id, "run": number, "passed": passed, "detail": detail,
                    "seconds": round(seconds, 1),
                    "tokens": response.get("eval_count", 0),
                    "tokens_per_second": round(response["eval_count"] / duration * 1e9, 1) if duration else None,
                    "memory_gb": round(loaded.get("size", 0) / 1e9, 1),
                    "quantization": installed[model]["details"]["quantization_level"],
                    "digest": installed[model]["digest"][:12],
                    "ollama": version,
                    "system": f"{platform.system()} {platform.machine()}, {os.cpu_count()} threads",
                    "reply": reply,
                }
                save_row("results.jsonl", row)
                print(f"  {'pass' if passed else 'FAIL'} {task.id} ({seconds:.0f}s)" + ("" if passed else f": {detail}"), flush=True)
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
    args = parser.parse_args()
    if args.command == "check":
        check()
    elif args.command == "report":
        write_report(suite_id(load_tasks()))
    else:
        try:
            if args.command == "retry":
                run_retries(args.models, args.timeout)
            else:
                run(args.models, args.runs, args.timeout)
        except KeyboardInterrupt:
            print("\nStopped. Run the same command again to continue.")


if __name__ == "__main__":
    main()
