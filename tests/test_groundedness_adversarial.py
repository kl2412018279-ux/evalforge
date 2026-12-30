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
    }
]


def check(answer, forbidden_facts=()):
    return verify_groundedness(
        answer=answer,
        retrieved_chunks=CHUNKS,
        expected_source="incident_reporting.md",
        expected_fact="within 1 hour",
        forbidden_facts=forbidden_facts,
    )


def test_correct_answer():
    ok, note = check(
        "Report accidents within 1 hour [1]."
    )
    assert ok is True


def test_wrong_deadline():
    ok, note = check(
        "Report accidents within 48 hours [1]."
    )
    assert ok is False


def test_contradictory_answer():
    ok, note = check(
        "Report accidents within 1 hour, "
        "but reporting after 48 hours is allowed [1].",
        forbidden_facts=(
            "reporting after 48 hours is allowed",
        ),
    )

    assert ok is False
    assert "forbidden fact" in note


def test_correct_two_deadlines():
    ok, note = check(
        "Report the accident by phone within 1 hour "
        "and submit the incident form within 24 hours [1]."
    )

    assert ok is True


def test_unsupported_extra_claim():
    ok, note = check(
        "Report accidents within 1 hour. "
        "No photographs are required [1].",
        forbidden_facts=(
            "no photographs are required",
        ),
    )

    assert ok is False


def test_missing_citation():
    ok, note = check(
        "Report accidents within 1 hour."
    )

    assert ok is False


def test_invented_citation():
    ok, note = check(
        "Report accidents within 1 hour [9]."
    )

    assert ok is False


def test_wrong_source():
    ok, note = verify_groundedness(
        answer="Report accidents within 1 hour [1].",
        retrieved_chunks=CHUNKS,
        expected_source="fuel_and_maintenance.md",
        expected_fact="within 1 hour",
    )

    assert ok is False