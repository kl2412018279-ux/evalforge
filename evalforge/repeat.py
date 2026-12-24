import argparse
import statistics
import sys
from rich.console import Console
from rich.table import Table
from evalforge.runner import load_suite, evaluate
from evalforge.store import save_run

console = Console()


def scores_of(all_results):
    """Pass rate of each repeat, e.g. (0.4, 0.5, 0.4)."""
    return tuple(
        sum(1 for r in results if r.get("ok")) / len(results)
        for results in all_results
    )


def summarise(scores):
    """Mean, spread (standard deviation), lowest and highest score."""
    spread = statistics.stdev(scores) if len(scores) > 1 else 0.0
    return {
        "mean": statistics.mean(scores),
        "sd": spread,
        "low": min(scores),
        "high": max(scores),
    }


def pass_counts(all_results):
    """For every test: in how many repeats did it pass? Keeps test order."""
    counts = {}
    for results in all_results:
        for r in results:
            counts[r.get("id")] = counts.get(r.get("id"), 0) + (1 if r.get("ok") else 0)
    return counts


def run_many(path, runs, model_override=None):
    suite = load_suite(path)
    model = model_override or suite.get("model")
    judge_model = suite.get("judge_model", model)
    system = suite.get("system")
    name = suite.get("name")

    all_results = []
    for i in range(1, runs + 1):
        console.print(f"[bold]{name}[/]  repeat {i}/{runs}")
        results = evaluate(suite, model, system, judge_model)
        run_id = save_run(name, f"repeat-{i}", model, judge_model, system, results)
        console.print(f"  saved as run #{run_id}")
        all_results.append(results)
    return name, tuple(all_results)


def cell(passed, runs):
    text = f"{passed}/{runs}"
    if passed == runs:
        return f"[green]{text}[/]"
    if passed == 0:
        return f"[red]{text}[/]"
    return f"[yellow]{text} flaky[/]"


def show(outcomes, runs):
    names = tuple(outcomes.keys())

    summary = Table(title=f"Score over {runs} repeats", show_lines=True)
    for col in ("Suite", "Scores", "Mean", "Std dev", "Range"):
        summary.add_column(col)
    for name in names:
        scores = scores_of(outcomes.get(name))
        s = summarise(scores)
        summary.add_row(
            name,
            ", ".join(f"{x:.0%}" for x in scores),
            f"[bold]{s.get('mean'):.0%}[/]",
            f"{s.get('sd') * 100:.1f} pts",
            f"{s.get('low'):.0%} to {s.get('high'):.0%}",
        )
    console.print()
    console.print(summary)

    per_suite = {name: pass_counts(outcomes.get(name)) for name in names}
    first = per_suite.get(names[0])
    matrix = Table(title="Passes per test", show_lines=True)
    matrix.add_column("Test")
    for name in names:
        matrix.add_column(name)
    flaky = 0
    for case_id in first.keys():
        row = [case_id]
        for name in names:
            passed = per_suite.get(name).get(case_id, 0)
            if 0 < passed < runs:
                flaky += 1
            row.append(cell(passed, runs))
        matrix.add_row(*row)
    console.print(matrix)
    console.print()
    if flaky:
        console.print(f"[yellow]{flaky} test result(s) changed between repeats.[/] Treat single-run differences on those tests as noise.")
    else:
        console.print("Every test gave the same result in every repeat.")


def main():
    parser = argparse.ArgumentParser(description="Run suites several times and report average and spread")
    parser.add_argument("suites", nargs="+", help="One or more suite YAML paths")
    parser.add_argument("--runs", type=int, default=3, help="Repeats per suite (default 3)")
    parser.add_argument("--model", help="Override the model for every suite")
    args = parser.parse_args()
    if args.runs < 1:
        console.print("[red]--runs must be at least 1[/]")
        return 2

    outcomes = {}
    try:
        for path in args.suites:
            name, all_results = run_many(path, args.runs, args.model)
            outcomes[name] = all_results
    except KeyboardInterrupt:
        console.print("[yellow]Stopped by user. Runs already finished were saved.[/]")
        return 130
    show(outcomes, args.runs)
    return 0


if __name__ == "__main__":
    sys.exit(main())