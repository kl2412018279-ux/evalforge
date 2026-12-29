from evalforge import rag_target
from evalforge.runner import run_case
from evalforge.scorers import SCORERS


class FakeProvider:
    def __init__(self, output, chunks):
        self.output = output
        self.chunks = chunks

    def complete(self, prompt, system=None):
        return {
            "output": self.output,
            "latency_s": 0.01,
            "tokens": 10,
            "retrieved_count": (
                len(self.chunks)
                if self.chunks is not None
                else None
            ),
            "retrieved_chunks": self.chunks,
        }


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


def make_case():
    return {
        "id": "source-matching-test",
        "prompt": "When must accidents be reported?",
        "checks": [
            {
                "type": "citation_source_match",
                "expected_source": "incident_reporting.md",
            }
        ],
    }


def test_scorer_registered():
    assert "citation_source_match" in SCORERS


def test_correct_source_passes():
    provider = FakeProvider(
        "Report accidents within 1 hour [1].",
        CHUNKS,
    )

    result = run_case(
        make_case(),
        provider,
        judge=None,
        system=None,
    )

    assert result["ok"] is True


def test_wrong_source_fails():
    provider = FakeProvider(
        "Report accidents within 1 hour [2].",
        CHUNKS,
    )

    result = run_case(
        make_case(),
        provider,
        judge=None,
        system=None,
    )

    assert result["ok"] is False
    assert "not cited" in result["notes"]


def test_missing_citation_fails():
    provider = FakeProvider(
        "Report accidents within 1 hour.",
        CHUNKS,
    )

    result = run_case(
        make_case(),
        provider,
        judge=None,
        system=None,
    )

    assert result["ok"] is False


def test_missing_evidence_fails():
    provider = FakeProvider(
        "Report accidents within 1 hour [1].",
        None,
    )

    result = run_case(
        make_case(),
        provider,
        judge=None,
        system=None,
    )

    assert result["ok"] is False
    assert "unavailable" in result["notes"]


def test_invalid_citation_fails():
    provider = FakeProvider(
        "Report accidents within 1 hour [9].",
        CHUNKS,
    )

    result = run_case(
        make_case(),
        provider,
        judge=None,
        system=None,
    )

    assert result["ok"] is False
    assert "invalid citation" in result["notes"]