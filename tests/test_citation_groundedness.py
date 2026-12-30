from evalforge.citation_groundedness import verify_groundedness


CHUNKS = [
    {
        "source": "incident_reporting.md",
        "text": (
            "Report any accident to the Fleet Manager "
            "by phone within 1 hour, then submit "
            "the incident form within 24 hours."
        ),
        "score": 0.9,
    },
    {
        "source": "fuel_and_maintenance.md",
        "text": (
            "Drivers must keep the fuel receipt "
            "and hand it in together with the trip log."
        ),
        "score": 0.7,
    },
]


def check(answer, **kwargs):
    return verify_groundedness(
        answer=answer,
        retrieved_chunks=CHUNKS,
        expected_source="incident_reporting.md",
        expected_fact="within 1 hour",
        **kwargs,
    )


def test_correct_answer():
    ok, note = check(
        "Report accidents within 1 hour [1]."
    )
    assert ok is True


def test_wrong_deadline():
    ok, note = check(
        "Report accidents within 24 hours [1]."
    )
    assert ok is False


def test_wrong_source():
    ok, note = check(
        "Report accidents within 1 hour [2]."
    )
    assert ok is False


def test_missing_citation():
    ok, note = check(
        "Report accidents within 1 hour."
    )
    assert ok is False


def test_invalid_citation():
    ok, note = check(
        "Report accidents within 1 hour [9]."
    )
    assert ok is False


def test_forbidden_fact():
    ok, note = check(
        "Report accidents within 1 hour, "
        "but the deadline is 24 hours [1].",
        forbidden_facts=("deadline is 24 hours",),
    )
    assert ok is False


def test_missing_evidence():
    ok, note = verify_groundedness(
        answer="Report accidents within 1 hour [1].",
        retrieved_chunks=None,
        expected_source="incident_reporting.md",
        expected_fact="within 1 hour",
    )
    assert ok is False


def test_missing_expected_fact():
    ok, note = verify_groundedness(
        answer="Report accidents within 1 hour [1].",
        retrieved_chunks=CHUNKS,
        expected_source="incident_reporting.md",
        expected_fact=None,
    )
    assert ok is False