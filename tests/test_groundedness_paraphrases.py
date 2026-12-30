import pytest

from evalforge.citation_groundedness import (
    contains_equivalent,
    equivalent_phrases,
    verify_groundedness,
)


CHUNKS = [
    {
        "source": "incident_reporting.md",
        "text": (
            "Report any accident to the Fleet Manager "
            "by phone within 1 hour, then submit "
            "the incident form within 24 hours."
        ),
        "score": 0.9,
    }
]


def check(answer):
    return verify_groundedness(
        answer=answer,
        retrieved_chunks=CHUNKS,
        expected_source="incident_reporting.md",
        expected_fact="within 1 hour",
    )


@pytest.mark.parametrize(
    "answer",
    [
        "Report accidents within 1 hour [1].",
        "Report accidents within one hour [1].",
        "Report accidents within 60 minutes [1].",
        "Report accidents within sixty minutes [1].",
    ],
)
def test_equivalent_deadlines_pass(answer):
    ok, note = check(answer)
    assert ok is True, note


@pytest.mark.parametrize(
    "answer",
    [
        "Report accidents within 24 hours [1].",
        "Report accidents within 2 hours [1].",
        "Report accidents within 30 minutes [1].",
    ],
)
def test_incorrect_deadlines_fail(answer):
    ok, note = check(answer)
    assert ok is False


def test_unknown_phrase_preserves_exact_matching():
    assert equivalent_phrases("trip log") == ("trip log",)


def test_working_days_equivalence():
    assert contains_equivalent(
        "Submit the booking two working days before the trip.",
        "2 working days",
    )


def test_no_citation_still_fails():
    ok, note = check(
        "Report accidents within sixty minutes."
    )
    assert ok is False


def test_wrong_source_still_fails():
    ok, note = verify_groundedness(
        answer="Report accidents within one hour [1].",
        retrieved_chunks=CHUNKS,
        expected_source="vehicle_policy.md",
        expected_fact="within 1 hour",
    )
    assert ok is False


def test_forbidden_fact_still_fails():
    ok, note = verify_groundedness(
        answer=(
            "Report accidents within sixty minutes, "
            "but reporting after 48 hours is allowed [1]."
        ),
        retrieved_chunks=CHUNKS,
        expected_source="incident_reporting.md",
        expected_fact="within 1 hour",
        forbidden_facts=(
            "reporting after 48 hours is allowed",
        ),
    )

    assert ok is False
    assert "forbidden fact" in note