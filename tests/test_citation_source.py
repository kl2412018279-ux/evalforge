from evalforge.citation_source import verify_citation_sources


CHUNKS = [
    {
        "source": "incident_reporting.md",
        "text": "Report accidents within 1 hour.",
        "score": 0.9,
    },
    {
        "source": "fuel_and_maintenance.md",
        "text": "Keep fuel receipts.",
        "score": 0.7,
    },
]


def test_correct_source():
    ok, note = verify_citation_sources(
        "Report accidents within 1 hour [1].",
        CHUNKS,
        "incident_reporting.md",
    )
    assert ok is True


def test_wrong_source():
    ok, note = verify_citation_sources(
        "Report accidents within 1 hour [2].",
        CHUNKS,
        "incident_reporting.md",
    )
    assert ok is False


def test_invalid_citation():
    ok, note = verify_citation_sources(
        "Report accidents within 1 hour [9].",
        CHUNKS,
        "incident_reporting.md",
    )
    assert ok is False


def test_missing_citation():
    ok, note = verify_citation_sources(
        "Report accidents within 1 hour.",
        CHUNKS,
        "incident_reporting.md",
    )
    assert ok is False


def test_missing_evidence():
    ok, note = verify_citation_sources(
        "Report accidents within 1 hour [1].",
        None,
        "incident_reporting.md",
    )
    assert ok is False


def test_missing_expected_source():
    ok, note = verify_citation_sources(
        "Report accidents within 1 hour [1].",
        CHUNKS,
        None,
    )
    assert ok is False