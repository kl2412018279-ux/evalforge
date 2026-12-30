from rich.console import Console

from evalforge.accuracy_report import (
    calculate_accuracy,
    build_metrics_table,
    build_error_table,
    format_percentage,
)


def make_row(case_id, check_type, passed):
    return {
        "case_id": case_id,
        "check_type": check_type,
        "passed": int(passed),
    }


def make_result(
    dimension,
    automated,
    human,
):
    evaluated = (
        automated is not None
        and human is not None
    )

    return {
        "case_id": "test-case",
        "dimension": dimension,
        "automated": automated,
        "human": human,
        "evaluated": evaluated,
        "agree": (
            automated == human
            if evaluated
            else None
        ),
    }


def render_table(table):
    console = Console(
        force_terminal=False,
        color_system=None,
        width=160,
    )

    with console.capture() as capture:
        console.print(table)

    return capture.get()


# ============================================================
# Existing tests
# ============================================================


def test_correct_automated_decisions():
    labels = {
        "case-1": {
            "factual": True,
            "citation": True,
        }
    }

    rows = [
        make_row("case-1", "action_deadlines", True),
        make_row("case-1", "valid_citations", True),
        make_row("case-1", "citation_source_match", True),
    ]

    results = calculate_accuracy(labels, rows)

    assert len(results) == 2
    assert all(r["agree"] is True for r in results)


def test_factual_false_alarm():
    labels = {
        "case-1": {
            "factual": True,
            "citation": True,
        }
    }

    rows = [
        make_row("case-1", "action_deadlines", False),
        make_row("case-1", "valid_citations", True),
        make_row("case-1", "citation_source_match", True),
    ]

    results = calculate_accuracy(labels, rows)

    factual = next(
        r for r in results
        if r["dimension"] == "factual"
    )

    assert factual["automated"] is False
    assert factual["human"] is True
    assert factual["agree"] is False


def test_citation_missed_failure():
    labels = {
        "case-1": {
            "factual": True,
            "citation": False,
        }
    }

    rows = [
        make_row("case-1", "action_deadlines", True),
        make_row("case-1", "valid_citations", True),
        make_row("case-1", "citation_source_match", True),
    ]

    results = calculate_accuracy(labels, rows)

    citation = next(
        r for r in results
        if r["dimension"] == "citation"
    )

    assert citation["automated"] is True
    assert citation["human"] is False
    assert citation["agree"] is False


def test_missing_automated_checks():
    labels = {
        "case-1": {
            "factual": True,
            "citation": False,
        }
    }

    rows = [
        {
            "case_id": "case-1",
            "check_type": None,
            "passed": None,
        }
    ]

    results = calculate_accuracy(labels, rows)

    assert len(results) == 2

    for result in results:
        assert result["automated"] is None
        assert result["evaluated"] is False
        assert result["agree"] is None


def test_partial_citation_evaluation():
    labels = {
        "case-1": {
            "factual": True,
            "citation": True,
        }
    }

    rows = [
        make_row("case-1", "action_deadlines", True),
        make_row("case-1", "valid_citations", True),
    ]

    results = calculate_accuracy(labels, rows)

    citation = next(
        r for r in results
        if r["dimension"] == "citation"
    )

    assert citation["automated"] is None
    assert citation["evaluated"] is False


# ============================================================
# New reporting regression tests
# ============================================================


def test_percentage_formatting():
    assert format_percentage(1.0) == "100%"
    assert format_percentage(0.5) == "50%"
    assert format_percentage(0.0) == "0%"
    assert format_percentage(None) == "N/A"


def test_metrics_table_displays_full_coverage():
    results = [
        make_result("factual", True, True),
        make_result("factual", False, False),
    ]

    output = render_table(
        build_metrics_table(results)
    )

    assert "Evaluation Accuracy Metrics" in output
    assert "Factual" in output
    assert "100%" in output


def test_metrics_table_displays_partial_coverage():
    results = [
        make_result("factual", True, True),
        make_result("factual", None, True),
    ]

    output = render_table(
        build_metrics_table(results)
    )

    assert "50%" in output
    assert "Factual" in output


def test_missing_evaluations_show_na():
    results = [
        make_result("factual", None, True),
        make_result("citation", None, False),
    ]

    output = render_table(
        build_metrics_table(results)
    )

    assert "0%" in output
    assert output.count("N/A") >= 2


def test_error_table_displays_false_alarm_and_miss():
    results = [
        make_result("factual", False, True),
        make_result("factual", True, False),
    ]

    output = render_table(
        build_error_table(results)
    )

    assert "Evaluation Error Analysis" in output
    assert "False Alarms" in output
    assert "Missed Failures" in output

    # One false alarm and one missed failure.
    assert "1" in output


def test_error_table_displays_correct_rejections():
    results = [
        make_result("citation", False, False),
        make_result("citation", False, False),
    ]

    output = render_table(
        build_error_table(results)
    )

    assert "Correct Rejections" in output
    assert "Citation" in output
    assert "2" in output