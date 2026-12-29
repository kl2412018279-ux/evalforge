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

    If the suite extends another YAML file,
    load the base suite and apply overrides.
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


def check_case(output, checks, ctx):
    """
    Run all configured scorers against one AI response.
    """
    all_ok = True
    notes = []

    for check in checks:
        check_type = check.get("type")
        scorer = SCORERS.get(check_type)

        if scorer is None:
            all_ok = False
            notes.append(
                f"unknown scorer: {check_type}"
            )
            continue

        ok, note = scorer(
            output,
            check,
            ctx,
        )

        if not ok:
            all_ok = False

        if note:
            notes.append(note)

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

    Errors become FAIL results instead of
    stopping the entire evaluation suite.
    """
    prompt = case.get("prompt")

    output = ""
    latency = 0
    tokens = 0

    try:
        # Step 1: Generate the AI response.
        r = provider.complete(
            prompt,
            system,
        )

        output = r.get("output") or ""
        latency = r.get("latency_s") or 0
        tokens = r.get("tokens") or 0

        # Step 2: Apply output protection if enabled.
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

        # Step 3: Prepare evaluation information.
        #
        # RAG applications can return:
        #
        # retrieved_count:
        #     Number of retrieved document chunks.
        #
        # retrieved_chunks:
        #     Ordered document passages used to
        #     construct the AI's context.
        #
        # Citation [1] corresponds to the first
        # retrieved chunk, citation [2] to the
        # second, and so on.
        #
        # Ordinary LLM providers may return None.
        #
        # Evidence is passed to scorers only.
        # It is not included in the saved result.

        ctx = {
            "prompt": prompt,
            "system": system,
            "judge": judge,
            "retrieved_count": r.get(
                "retrieved_count"
            ),
            "retrieved_chunks": r.get(
                "retrieved_chunks"
            ),
        }

        # Step 4: Run all evaluation checks.
        ok, notes = check_case(
            output,
            case.get("checks", ()),
            ctx,
        )

        # Step 5: Record guardrail activity.
        if guard_note:
            notes = (
                notes + "; " + guard_note
                if notes
                else guard_note
            )

    except Exception as e:
        ok = False
        notes = (
            "error: "
            + type(e).__name__
            + ": "
            + str(e)[:120]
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
    }


def evaluate(
    suite,
    model,
    system,
    judge_model,
):
    """
    Run every test case in an evaluation suite.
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
    Calculate pass rates for each test category.
    """
    cats = {}

    for r in results:
        category = r.get(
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

        if r.get("ok"):
            stats["passed"] += 1

    return cats


def run_suite(
    path,
    threshold=None,
    model_override=None,
):
    """
    Execute a complete evaluation suite,
    display results, and save run history.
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

    run_id = save_run(
        suite.get("name"),
        "default",
        model,
        judge_model,
        system,
        results,
    )

    # Display individual test results.
    table = Table(
        title=(
            f"EvalForge: "
            f"{suite.get('name')} ({model})"
        ),
        show_lines=True,
    )

    for col in COLUMNS:
        table.add_column(col)

    for r in results:
        status = (
            "[green]PASS[/]"
            if r.get("ok")
            else "[red]FAIL[/]"
        )

        preview = (
            (r.get("output") or "")[:50]
            .replace("\n", " ")
        )

        table.add_row(
            str(r.get("id")),
            str(r.get("category")),
            status,
            str(r.get("latency_s")),
            preview,
            str(r.get("notes") or ""),
        )

    console.print()
    console.print(table)

    # Display category statistics.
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

    # Calculate overall quality score.
    passed = sum(
        1
        for r in results
        if r.get("ok")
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

    except ValueError as e:
        console.print(
            f"[red]{e}[/]",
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