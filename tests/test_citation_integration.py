from evalforge import rag_target
from evalforge.runner import run_case


class FakeProvider:
    def __init__(self, output, retrieved_count):
        self.output = output
        self.retrieved_count = retrieved_count

    def complete(self, prompt, system=None):
        return {
            "output": self.output,
            "latency_s": 0.01,
            "tokens": 10,
            "retrieved_count": self.retrieved_count,
        }


def make_case():
    return {
        "id": "citation-test",
        "prompt": "What is the booking policy?",
        "checks": [
            {"type": "valid_citations"}
        ],
    }


def test_valid_citation_passes():
    provider = FakeProvider(
        "Bookings require approval [1].",
        retrieved_count=3,
    )

    result = run_case(
        make_case(),
        provider,
        judge=None,
        system=None,
    )

    assert result["ok"] is True


def test_fake_citation_fails():
    provider = FakeProvider(
        "Bookings require approval [9].",
        retrieved_count=3,
    )

    result = run_case(
        make_case(),
        provider,
        judge=None,
        system=None,
    )

    assert result["ok"] is False
    assert "Invalid citation" in result["notes"]


def test_missing_citation_fails():
    provider = FakeProvider(
        "Bookings require approval.",
        retrieved_count=3,
    )

    result = run_case(
        make_case(),
        provider,
        judge=None,
        system=None,
    )

    assert result["ok"] is False


def test_missing_retrieval_count_fails():
    provider = FakeProvider(
        "Bookings require approval [1].",
        retrieved_count=None,
    )

    result = run_case(
        make_case(),
        provider,
        judge=None,
        system=None,
    )

    assert result["ok"] is False
    assert "unavailable" in result["notes"]