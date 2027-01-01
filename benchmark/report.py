from collections import defaultdict
from statistics import median

from .tasks import GROUPS


def rating(rate: float) -> str:
    return "Reliable" if rate >= 0.8 else "Shaky" if rate >= 0.5 else "Not recommended"


def decision(rate: float) -> str:
    if rate >= 0.6:
        return "Continue to phase 2"
    if rate >= 0.4:
        return "Narrow to the task types that pass, then continue"
    return "Stop and revisit cloud models or minimum hardware"


def build_report(results: list[dict], runs_needed: int = 100) -> str:
    by_model = defaultdict(list)
    for row in results:
        by_model[row["model"]].append(row)

    def rate(rows: list[dict]) -> float:
        return sum(row["passed"] for row in rows) / len(rows)

    ranked = sorted(by_model, key=lambda model: -rate(by_model[model]))
    lines = ["# Benchmark results", "", f"Task suite: `{results[0]['suite']}`", ""]
    lines += ["| Model | Pass rate | Runs | Median time | Tokens/sec | Memory | Quantization |", "|---|---|---|---|---|---|---|"]
    for model in ranked:
        rows = by_model[model]
        speeds = [row["tokens_per_second"] for row in rows if row["tokens_per_second"]]
        speed = f"{median(speeds):.1f}" if speeds else "n/a"
        memory = max(row["memory_gb"] for row in rows)
        lines.append(
            f"| {model} | {rate(rows):.0%} | {len(rows)} | {median(row['seconds'] for row in rows):.0f}s "
            f"| {speed} | {memory:.1f} GB | {rows[0]['quantization']} |"
        )

    lines += ["", "## Report card", "", "| Task type | " + " | ".join(ranked) + " |", "|---" * (len(ranked) + 1) + "|"]
    for group, label in GROUPS.items():
        cells = []
        for model in ranked:
            rows = [row for row in by_model[model] if row["task"].startswith(f"{group}/")]
            cells.append(f"{rating(rate(rows))} ({rate(rows):.0%})" if rows else "not run")
        lines.append(f"| {label} | " + " | ".join(cells) + " |")

    lines.append("| Change a web page |" + " Not measured yet |" * len(ranked))

    lines += ["", "## Decision", ""]
    unfinished = [model for model in ranked if len(by_model[model]) < runs_needed]
    if unfinished:
        lines.append(f"No decision yet: {', '.join(unfinished)} has fewer than {runs_needed} runs.")
    else:
        lines.append(f"**{decision(rate(by_model[ranked[0]]))}.** Best model: {ranked[0]} at {rate(by_model[ranked[0]]):.0%}.")

    failures = defaultdict(int)
    for row in results:
        if not row["passed"]:
            failures[row["model"], row["task"], row["detail"]] += 1
    lines += ["", "## Failures", ""]
    if failures:
        lines += ["| Model | Task | Reason | Count |", "|---|---|---|---|"]
        for (model, task, detail), count in sorted(failures.items()):
            safe = detail.replace("|", "\\|")
            lines.append(f"| {model} | {task} | {safe} | {count} |")
    else:
        lines.append("None.")
    return "\n".join(lines) + "\n"


def build_retry_report(results: list[dict], retries: list[dict]) -> str:
    """Compare the same answers before and after retries. Coding tasks only."""
    if not retries:
        return ""
    by_model = defaultdict(list)
    for row in retries:
        by_model[row["model"]].append(row)

    def rate(rows: list[dict], key: str) -> float:
        return sum(row[key] for row in rows) / len(rows)

    ranked = sorted(by_model, key=lambda model: -rate(by_model[model], "passed"))
    lines = [
        "", "## With retries", "",
        "Coding tasks only. The model sees errors from practice tests and gets up to 3 fixes. "
        "The score still comes from the hidden tests, which it never sees. The decision above uses one attempt only.", "",
        "| Model | One attempt | With retries | Fixed | Broken | Wrongly marked done | Median extra time |",
        "|---|---|---|---|---|---|---|",
    ]
    for model in ranked:
        rows = by_model[model]
        fixed = sum(row["passed"] and not row["first_passed"] for row in rows)
        broken = sum(row["first_passed"] and not row["passed"] for row in rows)
        wrong = sum(row["practice_passed"] and not row["passed"] for row in rows)
        times = [row["seconds"] for row in rows if row["fixes"]]
        extra = f"{median(times):.0f}s" if times else "n/a"
        lines.append(
            f"| {model} | {rate(rows, 'first_passed'):.0%} | {rate(rows, 'passed'):.0%} "
            f"| {fixed} | {broken} | {wrong} | {extra} |"
        )
    lines += ["", "\"Wrongly marked done\" means the practice tests passed but the hidden tests failed.", ""]

    lines += ["| Task type | " + " | ".join(ranked) + " |", "|---" * (len(ranked) + 1) + "|"]
    for group, label in GROUPS.items():
        groups = [[row for row in by_model[model] if row["task"].startswith(f"{group}/")] for model in ranked]
        if any(groups):
            cells = [f"{rate(rows, 'first_passed'):.0%} to {rate(rows, 'passed'):.0%}" if rows else "not run" for rows in groups]
            lines.append(f"| {label} | " + " | ".join(cells) + " |")

    coding = sum(not row["task"].startswith("plan/") for row in results)
    if len(retries) < coding:
        lines += ["", f"Not finished: {len(retries)} of {coding} saved answers checked."]
    return "\n".join(lines) + "\n"
