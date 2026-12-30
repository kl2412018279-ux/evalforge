import argparse
import sys

from rich.console import Console
from rich.table import Table

from evalforge.accuracy_metrics import summarize_accuracy

from evalforge.check_report import get_run_checks
from evalforge.dimension_accuracy import (
    evaluate_dimension,
    compare_dimension,
)
from evalforge.dimension_report import load_dimension_labels


console = Console()


def calculate_accuracy(labels, check_rows):
    """Compare human labels with stored scorer decisions."""

    grouped = {}

    for row in check_rows:
        case_id = row["case_id"]

        if row["check_type"] is None:
            continue

        grouped.setdefault(case_id, []).append({
            "type": row["check_type"],
            "passed": bool(row["passed"]),
        })

    results = []

    for case_id, human in labels.items():

        checks = grouped.get(case_id, [])

        for dimension in ("factual", "citation"):

            automated = evaluate_dimension(
                checks,
                dimension,
            )

            human_result = human.get(dimension)

            comparison = compare_dimension(
                automated,
                human_result,
            )

            results.append({
                "case_id": case_id,
                "dimension": dimension,
                "automated": automated,
                "human": human_result,
                "evaluated": comparison["evaluated"],
                "agree": comparison["agree"],
            })

    return results


def display(value):
    if value is None:
        return "[yellow]N/A[/]"

    return (
        "[green]PASS[/]"
        if value
        else "[red]FAIL[/]"
    )


def show_accuracy_report(path):

    run_id, labels = load_dimension_labels(path)

    run, check_rows = get_run_checks(run_id)

    known_cases = {
        row["case_id"]
        for row in check_rows
    }

    unknown = set(labels) - known_cases

    if unknown:
        raise ValueError(
            "Unknown test IDs: "
            + ", ".join(sorted(unknown))
        )

    results = calculate_accuracy(
        labels,
        check_rows,
    )

    console.print()
    console.print("[bold]EvalForge Accuracy Report[/]")
    console.print(f"Run #{run_id}: {run['suite']}")

    table = Table(
        title="Automated vs Human Decisions",
        show_lines=True,
    )

    for column in (
        "Test",
        "Dimension",
        "Automated",
        "Human",
        "Agreement",
    ):
        table.add_column(column)

    for result in results:

        agreement = (
            "N/A"
            if not result["evaluated"]
            else (
                "YES"
                if result["agree"]
                else "NO"
            )
        )

        table.add_row(
            result["case_id"],
            result["dimension"],
            display(result["automated"]),
            display(result["human"]),
            agreement,
        )

    console.print(table)

    summary = Table(title="Agreement Summary")

    for column in (
        "Dimension",
        "Compared",
        "Agreed",
        "Agreement",
    ):
        summary.add_column(column)

    for dimension in ("factual", "citation"):

        reviewed = [
            row for row in results
            if row["dimension"] == dimension
            and row["evaluated"]
        ]

        total = len(reviewed)

        agreed = sum(
            1 for row in reviewed
            if row["agree"]
        )

        rate = (
            f"{agreed / total:.0%}"
            if total
            else "N/A"
        )

        summary.add_row(
            dimension.capitalize(),
            str(total),
            str(agreed),
            rate,
        )

    console.print(summary)

    console.print(
        "[yellow]Missing automated checks are excluded "
        "from agreement calculations.[/]"
    )

    console.print(
        "[dim]Factual coverage currently reflects "
        "configured action-deadline checks, "
        "not general factual accuracy.[/]"
    )


def main():

    parser = argparse.ArgumentParser(
        description=(
            "Compare automated evaluation dimensions "
            "against human-reviewed labels"
        )
    )

    parser.add_argument(
        "labels",
        help="Path to reviewed YAML labels",
    )

    args = parser.parse_args()

    try:
        show_accuracy_report(args.labels)
        return 0

    except (ValueError, OSError) as error:
        console.print(f"[red]Error: {error}[/]")
        return 2


if __name__ == "__main__":
    sys.exit(main())