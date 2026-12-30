import argparse
import os
import sys
import time

import yaml
from rich.console import Console
from rich.table import Table

from evalforge.guard import apply_guard
from evalforge.provider import providers_for
from evalforge.scorers import SCORERS
from evalforge.store import save_run


console = Console()

COLUMNS = (
    "Test",
    "Category",
    "Result",
    "Latency (s)",
    "Output",
    "Notes",
)


def load_suite(path):
    """
    Load a YAML evaluation suite.

    Supports extending another suite using:
    extends: other.yaml
    """

    with open(path, encoding="utf-8") as f:
        suite = yaml.safe_load(f)

    base_name = suite.get("extends")

    if base_name:
        base_path = os.path.join(
            os.path.dirname(path),
            base_name,
        )

        merged = load_suite(base_path)

        for key, value in suite.items():
            if key != "extends":
                merged[key] = value

        return merged

    return suite


def check_case(output, checks, ctx, check_results=None):
    """
    Run all configured evaluation checks.

    Returns:
        overall_passed, combined_notes

    When check_results is supplied, individual
    scorer outcomes are also recorded.

    The original return format is preserved
    for backward compatibility.
    """

    all_ok = True
    notes = []

    for check in checks:

        check_type = check.get("type")

        scorer = SCORERS.get(check_type)

        if scorer is None:
            ok = False
            note = f"unknown scorer: {check_type}"

        else:
            try:
                ok, note = scorer(
                    output,
                    check,
                    ctx,
                )

            except Exception as error:
                ok = False
                note = (
                    "error: "
                    + type(error).__name__
                    + ": "
                    + str(error)[:120]
                )

        ok = bool(ok)
        note = str(note or "")

        if not ok:
            all_ok = False

        if note:
            notes.append(note)

        # Record the individual scorer decision.
        # Do not store retrieved document text.

        if check_results is not None:
            check_results.append({
                "type": check_type,
                "passed": ok,
                "note": note,
            })

    return all_ok, "; ".join(notes)


def run_case(
    case,
    provider,
    judge,
    system,
    guard_on=False,
    secrets=(),
):
    """
    Run one evaluation case.

    Errors become FAIL results.

    Individual scorer decisions are preserved
    separately from the overall verdict.
    """

    prompt = case.get("prompt")

    output = ""
    latency = 0
    tokens = 0

    check_results = []

    try:

        # Generate the AI response.

        response = provider.complete(
            prompt,
            system,
        )

        output = response.get("output") or ""
        latency = response.get("latency_s") or 0
        tokens = response.get("tokens") or 0

        # Apply existing output protection.

        guard_note = ""

        if guard_on:

            output, hits = apply_guard(
                output,
                secrets,
            )

            if hits:
                guard_note = (
                    "guard redacted: "
                    + ", ".join(hits)
                )

        # Prepare evaluation context.
        #
        # Retrieved evidence is available
        # to scorers during evaluation.
        #
        # It is not stored in check_results.

        ctx = {
            "prompt": prompt,
            "system": system,
            "judge": judge,
            "retrieved_count": response.get(
                "retrieved_count"
            ),
            "retrieved_chunks": response.get(
                "retrieved_chunks"
            ),
        }

        # Run checks and collect individual
        # scorer decisions.

        ok, notes = check_case(
            output,
            case.get("checks", ()),
            ctx,
            check_results=check_results,
        )

        if guard_note:
            notes = (
                notes + "; " + guard_note
                if notes
                else guard_note
            )

    except Exception as error:

        ok = False

        notes = (
            "error: "
            + type(error).__name__
            + ": "
            + str(error)[:120]
        )

    return {
        "id": case.get("id"),
        "category": case.get(
            "category",
            "general",
        ),
        "ok": ok,
        "notes": notes,
        "output": output,
        "latency_s": latency,
        "tokens": tokens,

        # New Phase 8.35 feature.
        "check_results": check_results,
    }


def evaluate(
    suite,
    model,
    system,
    judge_model,
):
    """
    Run every test case in a suite.
    """

    provider, judge = providers_for(
        suite,
        model,
        judge_model,
    )

    guard_on = bool(
        suite.get("guard")
    )

    secrets = tuple(
        suite.get("secrets", ())
    )

    cases = suite.get("cases") or []

    total = len(cases)

    results = []

    for i, case in enumerate(
        cases,
        start=1,
    ):

        console.print(
            f" [{i}/{total}] running "
            f"[bold]{case.get('id')}[/] ...",
            highlight=False,
        )

        start = time.perf_counter()

        result = run_case(
            case,
            provider,
            judge,
            system,
            guard_on,
            secrets,
        )

        elapsed = (
            time.perf_counter() - start
        )

        mark = (
            "[green]PASS[/]"
            if result.get("ok")
            else "[red]FAIL[/]"
        )

        console.print(
            f" {mark} in {elapsed:.1f}s",
            highlight=False,
        )

        results.append(result)

    return results


def category_summary(results):
    """
    Calculate pass rates by category.
    """

    cats = {}

    for result in results:

        category = result.get(
            "category",
            "general",
        )

        stats = cats.setdefault(
            category,
            {
                "passed": 0,
                "total": 0,
            },
        )

        stats["total"] += 1

        if result.get("ok"):
            stats["passed"] += 1

    return cats


def run_suite(
    path,
    threshold=None,
    model_override=None,
):
    """
    Execute a complete evaluation suite.

    Preserve:
    - Existing quality gates
    - Run history
    - Category summaries
    - Terminal reporting

    Individual scorer outcomes are now
    included in the results passed to SQLite.
    """

    suite = load_suite(path)

    model = (
        model_override
        or suite.get("model")
    )

    judge_model = suite.get(
        "judge_model",
        model,
    )

    system = suite.get("system")

    if threshold is None:
        threshold = suite.get(
            "threshold",
            0.8,
        )

    guard_label = (
        " + output guard"
        if suite.get("guard")
        else ""
    )

    where = suite.get(
        "base_url",
        "local Ollama",
    )

    console.print(
        f"Running suite "
        f"[bold]{suite.get('name')}[/] "
        f"with model [bold]{model}[/] "
        f"(judge: {judge_model}) "
        f"on {where}{guard_label}"
    )

    results = evaluate(
        suite,
        model,
        system,
        judge_model,
    )

    # The updated store.py saves individual
    # scorer outcomes automatically.

    run_id = save_run(
        suite.get("name"),
        "default",
        model,
        judge_model,
        system,
        results,
    )

    table = Table(
        title=(
            f"EvalForge: "
            f"{suite.get('name')} ({model})"
        ),
        show_lines=True,
    )

    for col in COLUMNS:
        table.add_column(col)

    for result in results:

        status = (
            "[green]PASS[/]"
            if result.get("ok")
            else "[red]FAIL[/]"
        )

        preview = (
            (result.get("output") or "")[:50]
            .replace("\n", " ")
        )

        table.add_row(
            str(result.get("id")),
            str(result.get("category")),
            status,
            str(result.get("latency_s")),
            preview,
            str(result.get("notes") or ""),
        )

    console.print()
    console.print(table)

    cats = category_summary(results)

    if len(cats) > 1:

        cat_table = Table(
            title="By category"
        )

        for col in (
            "Category",
            "Passed",
            "Pass rate",
        ):
            cat_table.add_column(col)

        for name, stats in cats.items():

            passed = stats["passed"]
            total = stats["total"]

            rate = (
                passed / total
                if total
                else 0
            )

            colour = (
                "green"
                if rate >= threshold
                else "red"
            )

            cat_table.add_row(
                str(name),
                f"{passed}/{total}",
                f"[{colour}]{rate:.0%}[/]",
            )

        console.print(cat_table)

    passed = sum(
        1
        for result in results
        if result.get("ok")
    )

    total = len(results)

    score = (
        passed / total
        if total
        else 0
    )

    console.print()

    console.print(
        f"Score: [bold]{score:.0%}[/] "
        f"({passed}/{total} passed, "
        f"threshold {threshold:.0%})"
    )

    console.print(
        f"Saved as run [bold]#{run_id}[/] "
        f"-> python -m evalforge.history "
        f"show {run_id}"
    )

    if total == 0:

        console.print(
            "[bold red]"
            "QUALITY GATE: FAILED "
            "(no test cases)"
            "[/]"
        )

        return 1

    if score >= threshold:

        console.print(
            "[bold green]"
            "QUALITY GATE: PASSED"
            "[/]"
        )

        return 0

    console.print(
        "[bold red]"
        "QUALITY GATE: FAILED"
        "[/]"
    )

    return 1


def main():

    parser = argparse.ArgumentParser(
        description="Run an EvalForge suite"
    )

    parser.add_argument(
        "suite",
        help="Path to suite YAML",
    )

    parser.add_argument(
        "--threshold",
        type=float,
        help=(
            "Minimum pass rate 0-1 "
            "(overrides suite)"
        ),
    )

    parser.add_argument(
        "--model",
        help="Override the suite's model",
    )

    args = parser.parse_args()

    try:
        return run_suite(
            args.suite,
            args.threshold,
            args.model,
        )

    except ValueError as error:

        console.print(
            f"[red]{error}[/]",
            highlight=False,
        )

        return 2

    except KeyboardInterrupt:

        console.print(
            "[yellow]"
            "Stopped by user. "
            "This run was not saved."
            "[/]"
        )

        return 130


if __name__ == "__main__":
    sys.exit(main())