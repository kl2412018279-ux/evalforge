from evalforge import rag_target
from evalforge.scorers import SCORERS


def test_citation_scorer_registered():
    assert "valid_citations" in SCORERS


def test_valid_citation_passes():
    output = (
        "Vehicle booking requires approval [1]."
        "\n\nRetrieved from: booking.md"
    )

    ok, note = SCORERS["valid_citations"](
        output,
        {"type": "valid_citations"},
        {"retrieved_count": 2},
    )

    assert ok is True


def test_invalid_citation_fails():
    output = (
        "Vehicle booking requires approval [9]."
        "\n\nRetrieved from: booking.md"
    )

    ok, note = SCORERS["valid_citations"](
        output,
        {"type": "valid_citations"},
        {"retrieved_count": 2},
    )

    assert ok is False
    assert "Invalid citation" in note


def test_missing_citation_fails():
    ok, note = SCORERS["valid_citations"](
        "Vehicle booking requires approval.",
        {"type": "valid_citations"},
        {"retrieved_count": 2},
    )

    assert ok is False


def test_missing_retrieval_information_fails():
    ok, note = SCORERS["valid_citations"](
        "Vehicle booking requires approval [1].",
        {"type": "valid_citations"},
        {},
    )

    assert ok is False
    assert "unavailable" in note


def test_abstention_without_citation():
    ok, note = SCORERS["valid_citations"](
        "I don't know based on the policy documents.",
        {
            "type": "valid_citations",
            "require_citation": False,
        },
        {"retrieved_count": 2},
    )

    assert ok is True