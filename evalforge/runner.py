import sys
import yaml
from rich.console import Console
from rich.table import Table
from evalforge.provider import Provider
from evalforge.scorers import SCORERS

console = Console()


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


def run_suite(path, threshold=0.8):
    with open(path, encoding="utf-8") as f:
        suite = yaml.safe_load(f)

    provider = Provider(model=suite["model"])
    judge = Provider(model=suite.get("judge_model", suite["model"]))
    system = suite.get("system")

    table = Table(title=f"EvalForge: {suite['name']} ({suite['model']})", show_lines=True)
    for col in ["Test", "Result", "Latency (s)", "Tokens", "Output", "Notes"]:
        table.add_column(col)

    passed = 0
    for case in suite["cases"]:
        result = provider.complete(case["prompt"], system)
        ctx = {"prompt": case["prompt"], "judge": judge}
        ok, notes = check_case(result["output"], case.get("checks", []), ctx)
        if ok:
            passed += 1
        status = "[green]PASS[/]" if ok else "[red]FAIL[/]"
        preview = result["output"][:50].replace("\n", " ")
        table.add_row(case["id"], status, str(result["latency_s"]), str(result["tokens"]), preview, notes)

    score = passed / len(suite["cases"])
    console.print(table)
    console.print(f"\nScore: [bold]{score:.0%}[/] ({passed}/{len(suite['cases'])} passed, threshold {threshold:.0%})")
    return 0 if score >= threshold else 1


if __name__ == "__main__":
    sys.exit(run_suite(sys.argv[1]))