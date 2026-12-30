import pytest

from evalforge.dimension_accuracy import (
    evaluate_dimension,
    compare_dimension,
)


def test_correct_factual_answer():
    checks = [
        {
            "type": "action_deadlines",
            "passed": True,
        }
    ]

    assert evaluate_dimension(checks, "factual") is True


def test_incorrect_factual_answer():
    checks = [
        {
            "type": "action_deadlines",
            "passed": False,
        }
    ]

    assert evaluate_dimension(checks, "factual") is False


def test_valid_citations():
    checks = [
        {
            "type": "valid_citations",
            "passed": True,
        },
        {
            "type": "citation_source_match",
            "passed": True,
        },
    ]

    assert evaluate_dimension(checks, "citation") is True


def test_invalid_citations():
    checks = [
        {
            "type": "valid_citations",
            "passed": False,
        },
        {
            "type": "citation_source_match",
            "passed": False,
        },
    ]

    assert evaluate_dimension(checks, "citation") is False


def test_wrong_source():
    checks = [
        {
            "type": "valid_citations",
            "passed": True,
        },
        {
            "type": "citation_source_match",
            "passed": False,
        },
    ]

    assert evaluate_dimension(checks, "citation") is False


def test_missing_evaluation():
    checks = []

    assert evaluate_dimension(checks, "factual") is None
    assert evaluate_dimension(checks, "citation") is None


def test_incomplete_citation_checks():
    checks = [
        {
            "type": "valid_citations",
            "passed": True,
        }
    ]

    assert evaluate_dimension(checks, "citation") is None


def test_human_agreement():
    result = compare_dimension(
        automated=True,
        human=True,
    )

    assert result["evaluated"] is True
    assert result["agree"] is True


def test_human_disagreement():
    result = compare_dimension(
        automated=True,
        human=False,
    )

    assert result["evaluated"] is True
    assert result["agree"] is False


def test_missing_human_review():
    result = compare_dimension(
        automated=True,
        human=None,
    )

    assert result["evaluated"] is False
    assert result["agree"] is None


def test_missing_automated_result():
    result = compare_dimension(
        automated=None,
        human=True,
    )

    assert result["evaluated"] is False
    assert result["agree"] is None


def test_unknown_dimension():
    with pytest.raises(ValueError):
        evaluate_dimension([], "unknown")
