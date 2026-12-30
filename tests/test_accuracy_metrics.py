import pytest

from evalforge.accuracy_metrics import summarize_accuracy


def make_result(
    dimension,
    automated,
    human,
):
    return {
        "dimension": dimension,
        "automated": automated,
        "human": human,
        "evaluated": (
            automated is not None
            and human is not None
        ),
        "agree": (
            automated == human
            if automated is not None
            and human is not None
            else None
        ),
    }


def test_perfect_agreement():
    rows = [
        make_result("factual", True, True),
        make_result("factual", False, False),
    ]

    result = summarize_accuracy(rows, "factual")

    assert result["reviewed"] == 2
    assert result["evaluated"] == 2
    assert result["agreed"] == 2
    assert result["agreement"] == 1.0
    assert result["coverage"] == 1.0


def test_false_alarm():
    rows = [
        make_result("factual", False, True),
    ]

    result = summarize_accuracy(rows, "factual")

    assert result["false_alarms"] == 1
    assert result["misses"] == 0
    assert result["agreement"] == 0.0


def test_missed_failure():
    rows = [
        make_result("citation", True, False),
    ]

    result = summarize_accuracy(rows, "citation")

    assert result["misses"] == 1
    assert result["false_alarms"] == 0


def test_partial_coverage():
    rows = [
        make_result("factual", True, True),
        make_result("factual", False, False),
        make_result("factual", None, True),
        make_result("factual", None, False),
    ]

    result = summarize_accuracy(rows, "factual")

    assert result["reviewed"] == 4
    assert result["evaluated"] == 2
    assert result["not_evaluated"] == 2
    assert result["coverage"] == 0.5
    assert result["agreement"] == 1.0


def test_no_automated_results():
    rows = [
        make_result("citation", None, True),
        make_result("citation", None, False),
    ]

    result = summarize_accuracy(rows, "citation")

    assert result["reviewed"] == 2
    assert result["evaluated"] == 0
    assert result["not_evaluated"] == 2
    assert result["agreement"] is None
    assert result["coverage"] == 0.0


def test_no_human_reviews():
    result = summarize_accuracy([], "factual")

    assert result["reviewed"] == 0
    assert result["agreement"] is None
    assert result["coverage"] is None


def test_correct_rejections():
    rows = [
        make_result("citation", False, False),
        make_result("citation", False, False),
        make_result("citation", True, True),
    ]

    result = summarize_accuracy(rows, "citation")

    assert result["correct_rejections"] == 2
    assert result["agreed"] == 3


def test_mixed_results():
    rows = [
        make_result("factual", True, True),
        make_result("factual", True, True),
        make_result("factual", False, False),
        make_result("factual", False, True),
        make_result("factual", True, False),
        make_result("factual", None, True),
    ]

    result = summarize_accuracy(rows, "factual")

    assert result["reviewed"] == 6
    assert result["evaluated"] == 5
    assert result["agreed"] == 3
    assert result["false_alarms"] == 1
    assert result["misses"] == 1
    assert result["agreement"] == pytest.approx(0.6)
    assert result["coverage"] == pytest.approx(5 / 6)