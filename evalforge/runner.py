import argparse
import sys
import yaml
from rich.console import Console
from rich.table import Table
from evalforge.provider import Provider
from evalforge.scorers import SCORERS
from evalforge.store import save_run

console = Console()

COLUMNS = ("Test", "Result", "Latency (s)", "Tokens", "Output", "Notes")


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


def evaluate(suite, model, system, judge_model):
    """Run every case in a suite against one model + system prompt."""
    provider = Provider(model=model)
    judge = Provider(model=judge_model)
    results = []
    for case in suite.get("cases"):
        prompt = case.get("prompt")
        r = provider.complete(prompt, system)
        ctx = {"prompt": prompt, "judge": judge}
        ok, notes = check_case(r.get("output"), case.get("checks", ()), ctx)
        results.append({
            "id": case.get("id"),
            "ok": ok,
            "notes": notes,
            "output": r.get("output"),
            "latency_s": r.get("latency_s"),
            "tokens": r.get("tokens"),
        })
    return results


def run_suite(path, threshold=None, model_override=None):
    suite = load_suite(path)
    model = model_override or suite.get("model")
    judge_model = suite.get("judge_model", model)
    system = suite.get("system")
    if threshold is None:
        threshold = suite.get("threshold", 0.8)

    results = evaluate(suite, model, system, judge_model)
    run_id = save_run(suite.get("name"), "default", model, judge_model, system, results)

    table = Table(title=f"EvalForge: {suite.get('name')} ({model})", show_lines=True)
    for col in COLUMNS:
        table.add_column(col)

    for r in results:
        status = "[green]PASS[/]" if r.get("ok") else "[red]FAIL[/]"
        preview = r.get("output")[:50].replace("\n", " ")
        table.add_row(r.get("id"), status, str(r.get("latency_s")), str(r.get("tokens")), preview, r.get("notes"))

    passed = sum(1 for r in results if r.get("ok"))
    total = len(results)
    score = passed / total
    console.print(table)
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
    return run_suite(args.suite, args.threshold, args.model)


if __name__ == "__main__":
    sys.exit(main())