import argparse
import sys

from rich.console import Console
from rich.table import Table

from evalforge.store import connect


console = Console()


def get_run_checks(run_id):
    """Load individual scorer results for a saved run."""

    conn = connect()

    try:
        run = conn.execute(
            "SELECT * FROM runs WHERE id = ?",
            (run_id,),
        ).fetchone()

        if run is None:
            raise ValueError(
                f"Run #{run_id} was not found"
            )

        rows = conn.execute(
            """
            SELECT
                r.case_id,
                r.ok AS overall_passed,
                c.check_type,
                c.passed,
                c.note
            FROM results r
            LEFT JOIN check_results c
                ON c.result_id = r.id
            WHERE r.run_id = ?
            ORDER BY r.id, c.id
            """,
            (run_id,),
        ).fetchall()

        return dict(run), tuple(
            dict(row) for row in rows
        )

    finally:
        conn.close()


def show_report(run_id):
    """Display individual evaluation decisions."""

    run, rows = get_run_checks(run_id)

    console.print()
    console.print(
        f"[bold]EvalForge Check Report[/]"
    )
    console.print(
        f"Run #{run_id}: {run['suite']}"
    )

    table = Table(
        title="Individual Scorer Results",
        show_lines=True,
    )

    for column in (
        "Test",
        "Check",
        "Result",
        "Notes",
    ):
        table.add_column(column)

    passed = 0
    failed = 0
    unavailable = 0

    for row in rows:

        if row["check_type"] is None:
            unavailable += 1

            table.add_row(
                str(row["case_id"]),
                "Not recorded",
                "[yellow]N/A[/]",
                "No individual scorer records",
            )
            continue

        ok = bool(row["passed"])

        if ok:
            passed += 1
        else:
            failed += 1

        table.add_row(
            str(row["case_id"]),
            str(row["check_type"]),
            (
                "[green]PASS[/]"
                if ok
                else "[red]FAIL[/]"
            ),
            str(row["note"] or ""),
        )

    console.print(table)

    console.print()
    console.print(
        f"Individual checks: "
        f"[green]{passed} passed[/], "
        f"[red]{failed} failed[/]"
    )

    if unavailable:
        console.print(
            f"[yellow]{unavailable} test results "
            f"have no individual scorer records.[/]"
        )

    console.print(
        "[dim]These are individual check outcomes, "
        "not independent measurements of factual "
        "accuracy.[/]"
    )


def main():

    parser = argparse.ArgumentParser(
        description=(
            "Display individual scorer results "
            "from an EvalForge run"
        )
    )

    parser.add_argument(
        "run_id",
        type=int,
        help="Saved evaluation run number",
    )

    args = parser.parse_args()

    try:
        show_report(args.run_id)
        return 0

    except ValueError as error:
        console.print(
            f"[red]{error}[/]"
        )
        return 2


if __name__ == "__main__":
    sys.exit(main())