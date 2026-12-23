import argparse
import sys
from rich.console import Console
from rich.table import Table
from evalforge.runner import load_suite, evaluate
from evalforge.store import save_run

console = Console()


def build_variants(suite, models):
    if models:
        return [{"name": m, "model": m, "system": suite.get("system")} for m in models]
    return suite.get("variants", [])


def summarise(results):
    passed = sum(r["ok"] for r in results)
    return {
        "score": passed / len(results),
        "passed": passed,
        "avg_latency": sum(r["latency_s"] for r in results) / len(results),
        "tokens": sum(r["tokens"] for r in results),
    }


def main():
    parser = argparse.ArgumentParser(description="EvalForge A/B comparison")
    parser.add_argument("suite", help="Path to suite YAML")
    parser.add_argument("--models", nargs="+", help="Compare these models using the suite's system prompt")
    args = parser.parse_args()

    suite = load_suite(args.suite)
    variants = build_variants(suite, args.models)
    if len(variants) < 2:
        console.print("[red]Need at least 2 variants: add 'variants:' to the suite or use --models A B[/]")
        return 2

    # Same judge for every variant, so the comparison is fair
    judge_model = suite.get("judge_model", suite["model"])

    all_results = {}
    run_ids = {}
    for v in variants:
        console.print(f"Running [bold]{v['name']}[/] ...")
        model = v.get("model", suite["model"])
        system = v.get("system", suite.get("system"))
        results = evaluate(suite, model, system, judge_model)
        all_results[v["name"]] = results
        run_ids[v["name"]] = save_run(suite["name"], v["name"], model, judge_model, system, results)

    names = list(all_results.keys())
    table = Table(title=f"EvalForge A/B: {suite['name']} (judge: {judge_model})", show_lines=True)
    table.add_column("Test")
    for name in names:
        table.add_column(f"{name} (#{run_ids[name]})")

    for i, case in enumerate(suite["cases"]):
        row = [case["id"]]
        for name in names:
            r = all_results[name][i]
            status = "[green]PASS[/]" if r["ok"] else "[red]FAIL[/]"
            row.append(f"{status} {r['latency_s']}s")
        table.add_row(*row)

    summaries = {n: summarise(all_results[n]) for n in names}
    table.add_row("[bold]Score[/]", *[f"[bold]{summaries[n]['score']:.0%}[/]" for n in names])
    table.add_row("Avg latency", *[f"{summaries[n]['avg_latency']:.2f}s" for n in names])
    table.add_row("Total tokens", *[str(summaries[n]["tokens"]) for n in names])
    console.print(table)

    # Winner: highest score, then lowest latency
    winner = sorted(names, key=lambda n: (-summaries[n]["score"], summaries[n]["avg_latency"]))[0]
    console.print(f"\n🏆 Winner: [bold green]{winner}[/] ({summaries[winner]['score']:.0%}, {summaries[winner]['avg_latency']:.2f}s avg)")
    ids = list(run_ids.values())
    console.print(f"Diff the first two: python -m evalforge.history diff {ids[0]} {ids[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())