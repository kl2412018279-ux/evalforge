import argparse
import sys
import time
import yaml
from rich.console import Console
from rich.table import Table
from evalforge.provider import Provider
from evalforge.scorers import SCORERS
from evalforge.store import save_run

console = Console()

COLUMNS = ("Test", "Category", "Result", "Latency (s)", "Output", "Notes")


def load_suite(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def check_case(output, checks, ctx):
    all_ok = True
    notes = []
    for check in checks:
        scorer = SCORERS.get(check.get("type"))
        ok, note = scorer(output, check, ctx)
        if not ok:
            all_ok = False
        if note:
            notes.append(note)
    return all_ok, "; ".join(notes)


def run_case(case, provider, judge, system):
    """Run one test. Never raises: any error becomes a FAIL with a note."""
    prompt = case.get("prompt")
    output = ""
    latency = 0
    tokens = 0
    try:
        r = provider.complete(prompt, system)
        output = r.get("output")
        latency = r.get("latency_s")
        tokens = r.get("tokens")
        ctx = {"prompt": prompt, "system": system, "judge": judge}
        ok, notes = check_case(output, case.get("checks", ()), ctx)
    except Exception as e:
        ok = False
        notes = "error: " + type(e).__name__
    return {
        "id": case.get("id"),
        "category": case.get("category", "general"),
        "ok": ok,
        "notes": notes,
        "output": output,
        "latency_s": latency,
        "tokens": tokens,
    }


def evaluate(suite, model, system, judge_model):
    """Run every case in a suite against one model + system prompt."""
    provider = Provider(model=model)
    judge = Provider(model=judge_model)
    cases = suite.get("cases")
    total = len(cases)
    results = []

    for i, case in enumerate(cases, start=1):
        console.print(f"  [{i}/{total}] running [bold]{case.get('id')}[/] ...", highlight=False)
        start = time.perf_counter()
        result = run_case(case, provider, judge, system)
        elapsed = time.perf_counter() - start
        mark = "[green]PASS[/]" if result.get("ok") else "[red]FAIL[/]"
        console.print(f"        {mark} in {elapsed:.1f}s", highlight=False)
        results.append(result)
    return results


def category_summary(results):
    cats = {}
    for r in results:
        stats = cats.setdefault(r.get("category"), {"passed": 0, "total": 0})
        stats["total"] += 1
        if r.get("ok"):
            stats["passed"] += 1
    return cats


def run_suite(path, threshold=None, model_override=None):
    suite = load_suite(path)
    model = model_override or suite.get("model")
    judge_model = suite.get("judge_model", model)
    system = suite.get("system")
    if threshold is None:
        threshold = suite.get("threshold", 0.8)

    console.print(f"Running suite [bold]{suite.get('name')}[/] with model [bold]{model}[/] (judge: {judge_model})")
    results = evaluate(suite, model, system, judge_model)
    run_id = save_run(suite.get("name"), "default", model, judge_model, system, results)

    table = Table(title=f"EvalForge: {suite.get('name')} ({model})", show_lines=True)
    for col in COLUMNS:
        table.add_column(col)

    for r in results:
        status = "[green]PASS[/]" if r.get("ok") else "[red]FAIL[/]"
        preview = r.get("output")[:50].replace("\n", " ")
        table.add_row(r.get("id"), r.get("category"), status, str(r.get("latency_s")), preview, r.get("notes"))
    console.print()
    console.print(table)

    cats = category_summary(results)
    if len(cats) > 1:
        cat_table = Table(title="By category")
        for col in ("Category", "Passed", "Pass rate"):
            cat_table.add_column(col)
        for name, stats in cats.items():
            rate = stats.get("passed") / stats.get("total")
            colour = "green" if rate >= threshold else "red"
            cat_table.add_row(name, f"{stats.get('passed')}/{stats.get('total')}", f"[{colour}]{rate:.0%}[/]")
        console.print(cat_table)

    passed = sum(1 for r in results if r.get("ok"))
    total = len(results)
    score = passed / total
    console.print()
    console.print(f"Score: [bold]{score:.0%}[/] ({passed}/{total} passed, threshold {threshold:.0%})")
    console.print(f"Saved as run [bold]#{run_id}[/]  ->  python -m evalforge.history show {run_id}")

    if score >= threshold:
        console.print("[bold green]QUALITY GATE: PASSED[/]")
        return 0
    console.print("[bold red]QUALITY GATE: FAILED[/]")
    return 1


def main():
    parser = argparse.ArgumentParser(description="Run an EvalForge suite")
    parser.add_argument("suite", help="Path to suite YAML")
    parser.add_argument("--threshold", type=float, help="Minimum pass rate 0-1 (overrides suite)")
    parser.add_argument("--model", help="Override the suite's model")
    args = parser.parse_args()
    try:
        return run_suite(args.suite, args.threshold, args.model)
    except KeyboardInterrupt:
        console.print("[yellow]Stopped by user. This run was not saved.[/]")
        return 130


if __name__ == "__main__":
    sys.exit(main())