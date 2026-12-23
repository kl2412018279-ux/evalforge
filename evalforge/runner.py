import sys
import yaml
from rich.console import Console
from rich.table import Table
from evalforge.provider import Provider
from evalforge.scorers import SCORERS
from evalforge.store import save_run

console = Console()


def load_suite(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def check_case(output, checks, ctx):
    all_ok = True
    notes = []
    for check in checks:
        scorer = SCORERS[check["type"]]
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
    for case in suite["cases"]:
        r = provider.complete(case["prompt"], system)
        ctx = {"prompt": case["prompt"], "judge": judge}
        ok, notes = check_case(r["output"], case.get("checks", []), ctx)
        results.append({
            "id": case["id"],
            "ok": ok,
            "notes": notes,
            "output": r["output"],
            "latency_s": r["latency_s"],
            "tokens": r["tokens"],
        })
    return results


def run_suite(path, threshold=0.8):
    suite = load_suite(path)
    model = suite["model"]
    judge_model = suite.get("judge_model", model)
    system = suite.get("system")
    results = evaluate(suite, model, system, judge_model)
    run_id = save_run(suite["name"], "default", model, judge_model, system, results)

    table = Table(title=f"EvalForge: {suite['name']} ({model})", show_lines=True)
    for col in ["Test", "Result", "Latency (s)", "Tokens", "Output", "Notes"]:
        table.add_column(col)

    for r in results:
        status = "[green]PASS[/]" if r["ok"] else "[red]FAIL[/]"
        preview = r["output"][:50].replace("\n", " ")
        table.add_row(r["id"], status, str(r["latency_s"]), str(r["tokens"]), preview, r["notes"])

    passed = sum(r["ok"] for r in results)
    score = passed / len(results)
    console.print(table)
    console.print(f"\nScore: [bold]{score:.0%}[/] ({passed}/{len(results)} passed, threshold {threshold:.0%})")
    console.print(f"Saved as run [bold]#{run_id}[/]  →  python -m evalforge.history show {run_id}")
    return 0 if score >= threshold else 1


if __name__ == "__main__":
    sys.exit(run_suite(sys.argv[1]))