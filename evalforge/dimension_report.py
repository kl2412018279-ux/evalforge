import argparse
import sys

from rich.console import Console
from rich.table import Table

from evalforge.calibrate import (
    get_results,
    load_labels,
)


console = Console()

DIMENSIONS = (
    "factual",
    "citation",
    "verdict",
)


def load_dimension_labels(path):
    """Load optional factual and citation review labels."""

    run_id, original = load_labels(path)

    import yaml

    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f)

    labels = {}

    for case_id, item in data["labels"].items():

        dimensions = {}

        for dimension in DIMENSIONS:

            value = item.get(dimension)

            if value is None:
                dimensions[dimension] = None
                continue

            value = str(value).strip().lower()

            if value not in ("pass", "fail"):
                raise ValueError(
                    f"{case_id}: invalid {dimension} "
                    f"label '{value}'"
                )

            dimensions[dimension] = value == "pass"

        labels[case_id] = dimensions

    return run_id, labels


def display_label(value):
    """Display a reviewed result."""

    if value is None:
        return "[yellow]NOT REVIEWED[/]"

    if value:
        return "[green]PASS[/]"

    return "[red]FAIL[/]"


def summarize_dimension(labels, dimension):
    """Count reviewed PASS and FAIL labels."""

    values = [
        item[dimension]
        for item in labels.values()
        if item[dimension] is not None
    ]

    passed = sum(values)
    total = len(values)

    return {
        "passed": passed,
        "failed": total - passed,
        "total": total,
        "rate": passed / total if total else None,
    }


def show_report(path):

    run_id, labels = load_dimension_labels(path)

    run, results = get_results(run_id)

    if run is None:
        raise ValueError(
            f"Run #{run_id} was not found"
        )

    known_ids = {
        result["case_id"]
        for result in results
    }

    unknown = set(labels) - known_ids

    if unknown:
        raise ValueError(
            f"Labels contain unknown cases: "
            f"{', '.join(sorted(unknown))}"
        )

    console.print()
    console.print(
        f"[bold]EvalForge Dimension Report[/]"
    )

    console.print(
        f"Run #{run_id}: {run['suite']}"
    )

    table = Table(
        title="Human-Reviewed Answer Quality",
        show_lines=True,
    )

    for column in (
        "Test",
        "Factual",
        "Citation",
        "Overall",
    ):
        table.add_column(column)

    for case_id, item in labels.items():

        table.add_row(
            case_id,
            display_label(item["factual"]),
            display_label(item["citation"]),
            display_label(item["verdict"]),
        )

    console.print(table)

    summary = Table(
        title="Quality by Dimension"
    )

    for column in (
        "Dimension",
        "Passed",
        "Failed",
        "Pass Rate",
    ):
        summary.add_column(column)

    for dimension in DIMENSIONS:

        stats = summarize_dimension(
            labels,
            dimension,
        )

        rate = (
            f"{stats['rate']:.0%}"
            if stats["rate"] is not None
            else "N/A"
        )

        summary.add_row(
            dimension.capitalize(),
            str(stats["passed"]),
            str(stats["failed"]),
            rate,
        )

    console.print(summary)

    console.print()
    console.print(
        "[yellow]These are human-reviewed quality "
        "measurements, not automated accuracy scores.[/]"
    )


def main():

    parser = argparse.ArgumentParser(
        description=(
            "Display separate factual, citation, "
            "and overall review results"
        )
    )

    parser.add_argument(
        "labels",
        help="Path to reviewed YAML labels",
    )

    args = parser.parse_args()

    try:
        show_report(args.labels)
        return 0

    except (ValueError, OSError) as error:
        console.print(
            f"[red]Error: {error}[/]"
        )
        return 2


if __name__ == "__main__":
    sys.exit(main())