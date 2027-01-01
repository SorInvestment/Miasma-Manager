from collections import defaultdict
from statistics import median

from .changes import NEWEST, PLACES, SETS
from .tasks import GROUPS


def rating(rate: float) -> str:
    return "Reliable" if rate >= 0.8 else "Shaky" if rate >= 0.5 else "Not recommended"


def decision(rate: float) -> str:
    if rate >= 0.6:
        return "Continue to phase 2"
    if rate >= 0.4:
        return "Narrow to the task types that pass, then continue"
    return "Stop and revisit cloud models or minimum hardware"


def build_report(results: list[dict], runs_needed: int = 100, pages: list[dict] | tuple = (), retries: list[dict] | tuple = ()) -> str:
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

    cells = []
    for model in ranked:
        rows = [row for row in pages if row["model"] == model]
        cells.append(f"{rating(rate(rows))} ({rate(rows):.0%})" if rows else "Not measured yet")
    lines.append("| Change a web page | " + " | ".join(cells) + " |")

    lines += ["", "## Decision", ""]
    unfinished = [model for model in ranked if len(by_model[model]) < runs_needed]
    if unfinished:
        lines.append(f"No decision yet: {', '.join(unfinished)} has fewer than {runs_needed} runs.")
    else:
        # The app always lets a model fix its mistakes, so that score decides as soon as every model in question has one.
        fixed = {model: [row for row in retries if row["model"] == model] for model in ranked}
        complete = [model for model in ranked if len(fixed[model]) == sum(not row["task"].startswith("plan/") for row in by_model[model]) > 0]
        if complete:
            best = max(complete, key=lambda model: rate(fixed[model]))
            first = sum(row["first_passed"] for row in fixed[best]) / len(fixed[best])
            lines.append(f"**{decision(rate(fixed[best]))}.** Best model: {best}. Of its coding answers, {first:.0%} pass at the first try and {rate(fixed[best]):.0%} with up to 3 fixes, which is how the app works.")
            if others := [model for model in ranked if model not in complete]:
                lines += ["", f"Left out, because their fixes were not measured with the current practice tests: {', '.join(others)}."]
        else:
            lines.append(f"**{decision(rate(by_model[ranked[0]]))}.** Best model: {ranked[0]} at {rate(by_model[ranked[0]]):.0%}, without any fixes.")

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
        "The score still comes from the hidden tests, which it never sees.", "",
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


def build_page_report(rows: list[dict], name: str) -> str:
    """What the app's engine gets right on web pages, and how often it is wrong without noticing."""
    if not rows:
        return ""
    ways = defaultdict(list)
    for row in rows:
        ways[row["model"], row["way"]].append(row)
    about = "Ten changes to two small pages, made by the app's own engine."
    if name == "starts":
        about = "Five typical requests for each of three pages. The Manager makes the steps and picks the checks, as in the app."
    lines = [
        "", f"## Web pages, the {name} set", "",
        f"{about} A change only counts as right if it also passes checks that the agent never sees.", "",
        "| Model | Way | Right | Right at once | Wrongly marked done | Got stuck | Median time | Most memory |", "|---|---|---|---|---|---|---|---|",
    ]
    for (model, way), found in ways.items():
        right = [row for row in found if row["passed"]]
        memory = f"{most:.1f} GB" if (most := max(row.get("memory_gb", 0) for row in found)) else "not measured"
        wrong, stuck = sum(row["accepted"] and not row["passed"] for row in found), sum(not row["accepted"] for row in found)
        lines.append(f"| {model} | {way} | {len(right)} of {len(found)} | {sum(not row['fixes'] for row in right)} | {wrong} | {stuck} | {median(row['seconds'] for row in found):.0f}s | {memory} |")
    if name not in (NEWEST, "starts"):
        lines += ["", f"The engine was improved by looking at these answers, so its later scores here are too good. The {NEWEST} set is the fair one."]
    lines += ["", "| Change | " + " | ".join(f"{model}, {way}" for model, way in ways) + " |", "|---" * (len(ways) + 1) + "|"]
    for change in sorted(SETS[name], key=lambda change: list(PLACES).index(change.places)):
        cells = [f"{sum(row['passed'] for row in same)} of {len(same)}" if (same := [row for row in found if row["change"] == change.id]) else "not run" for found in ways.values()]
        lines.append(f"| {change.title} ({PLACES[change.places].lower()}) | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def is_chip_better(rows: list[dict]) -> bool:
    """Faster on the same tasks, and still right. Some graphics chips give wrong answers."""
    chip = {row["task"]: row for row in rows if row["place"] == "chip"}
    both = [(row["seconds"], chip[row["task"]]["seconds"]) for row in rows if row["place"] == "processor" and row["task"] in chip]
    right = sum(row["passed"] for row in chip.values())
    return bool(both) and right >= 0.7 * len(chip) and sum(fast for _, fast in both) < 0.9 * sum(slow for slow, _ in both)


def build_chip_report(rows: list[dict]) -> str:
    if not rows:
        return ""
    lines = ["", "## Graphics chip", "", "| Where | Passed | Time for the same tasks | Tokens/sec | Layers on the chip |", "|---|---|---|---|---|"]
    places = {place: [row for row in rows if row["place"] == place] for place in ("processor", "chip")}
    same = set.intersection(*({row["task"] for row in found} for found in places.values()))
    for place, found in places.items():
        if found:
            seconds = f"{sum(row['seconds'] for row in found if row['task'] in same):.0f}s for {len(same)}" if same else "n/a"
            speeds = [row["tokens_per_second"] for row in found if row["tokens_per_second"]]
            speed = f"{median(speeds):.1f}" if speeds else "n/a"
            where = found[0]["chip"] or "Processor"
            lines.append(f"| {where} | {sum(row['passed'] for row in found)} of {len(found)} | {seconds} | {speed} | {found[0]['layers'] or 'none'} |")
    lines += ["", f"Better choice on this computer: **{'the chip' if is_chip_better(rows) else 'the processor'}**."]
    return "\n".join(lines) + "\n"
