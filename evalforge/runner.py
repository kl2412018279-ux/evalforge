import sys
import yaml
from rich.console import Console
from rich.table import Table
from evalforge.provider import Provider
from evalforge.scorers import SCORERS

console = Console()


def check_case(output, checks):
    for check in checks:
        scorer = SCORERS[check["type"]]
        if not scorer(output, check.get("value")):
            return False
    return True


def run_suite(path, threshold=0.8):
    with open(path, encoding="utf-8") as f:
        suite = yaml.safe_load(f)

    provider = Provider(model=suite["model"])
    system = suite.get("system")

    table = Table(title=f"EvalForge: {suite['name']} ({suite['model']})")
    for col in ["Test", "Result", "Latency (s)", "Tokens", "Output"]:
        table.add_column(col)

    passed = 0
    for case in suite["cases"]:
        result = provider.complete(case["prompt"], system)
        ok = check_case(result["output"], case.get("checks", []))
        if ok:
            passed += 1
        status = "[green]PASS[/]" if ok else "[red]FAIL[/]"
        preview = result["output"][:60].replace("\n", " ")
        table.add_row(case["id"], status, str(result["latency_s"]), str(result["tokens"]), preview)

    score = passed / len(suite["cases"])
    console.print(table)
    console.print(f"\nScore: [bold]{score:.0%}[/] (threshold {threshold:.0%})")
    return 0 if score >= threshold else 1


if __name__ == "__main__":
    sys.exit(run_suite(sys.argv[1]))