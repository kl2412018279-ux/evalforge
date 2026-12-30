import pytest

from evalforge.dimension_report import (
    summarize_dimension,
    display_label,
    load_dimension_labels,
)


SAMPLE_LABELS = {
    "test-1": {
        "factual": True,
        "citation": True,
        "verdict": True,
    },
    "test-2": {
        "factual": True,
        "citation": False,
        "verdict": False,
    },
    "test-3": {
        "factual": True,
        "citation": True,
        "verdict": True,
    },
}


def test_factual_summary():
    result = summarize_dimension(
        SAMPLE_LABELS,
        "factual",
    )

    assert result["passed"] == 3
    assert result["failed"] == 0
    assert result["rate"] == 1.0


def test_citation_summary():
    result = summarize_dimension(
        SAMPLE_LABELS,
        "citation",
    )

    assert result["passed"] == 2
    assert result["failed"] == 1
    assert result["rate"] == pytest.approx(2 / 3)


def test_overall_summary():
    result = summarize_dimension(
        SAMPLE_LABELS,
        "verdict",
    )

    assert result["passed"] == 2
    assert result["failed"] == 1


def test_missing_dimension():
    labels = {
        "test-1": {
            "factual": None,
            "citation": None,
            "verdict": True,
        }
    }

    result = summarize_dimension(
        labels,
        "factual",
    )

    assert result["total"] == 0
    assert result["rate"] is None


def test_display_pass():
    assert "PASS" in display_label(True)


def test_display_fail():
    assert "FAIL" in display_label(False)


def test_display_missing():
    assert "NOT REVIEWED" in display_label(None)


def test_load_dimension_labels(tmp_path):
    path = tmp_path / "labels.yaml"

    path.write_text(
        "run: 32\n"
        "labels:\n"
        "  example:\n"
        "    verdict: fail\n"
        "    factual: pass\n"
        "    citation: fail\n",
        encoding="utf-8",
    )

    run_id, labels = load_dimension_labels(path)

    assert run_id == 32
    assert labels["example"]["factual"] is True
    assert labels["example"]["citation"] is False
    assert labels["example"]["verdict"] is False


def test_old_labels_remain_compatible(tmp_path):
    path = tmp_path / "old_labels.yaml"

    path.write_text(
        "run: 25\n"
        "labels:\n"
        "  example:\n"
        "    verdict: pass\n",
        encoding="utf-8",
    )

    run_id, labels = load_dimension_labels(path)

    assert run_id == 25
    assert labels["example"]["factual"] is None
    assert labels["example"]["citation"] is None
    assert labels["example"]["verdict"] is True