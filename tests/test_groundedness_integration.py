from evalforge import rag_target
from evalforge.runner import run_case
from evalforge.scorers import SCORERS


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
        "text": "Drivers must keep the fuel receipt.",
        "score": 0.7,
    },
]


class FakeProvider:
    def __init__(self, output):
        self.output = output

    def complete(self, prompt, system=None):
        return {
            "output": self.output,
            "latency_s": 0.01,
            "tokens": 10,
            "retrieved_count": len(CHUNKS),
            "retrieved_chunks": CHUNKS,
        }


def make_case():
    return {
        "id": "groundedness-test",
        "prompt": "When must accidents be reported?",
        "checks": [
            {
                "type": "citation_groundedness",
                "expected_source": "incident_reporting.md",
                "expected_fact": "within 1 hour",
            }
        ],
    }


def evaluate_answer(answer):
    return run_case(
        make_case(),
        FakeProvider(answer),
        judge=None,
        system=None,
    )


def test_groundedness_registered():
    assert "citation_groundedness" in SCORERS


def test_correct_answer_passes():
    result = evaluate_answer(
        "Report accidents within 1 hour [1]."
    )
    assert result["ok"] is True


def test_wrong_deadline_fails():
    result = evaluate_answer(
        "Report accidents within 24 hours [1]."
    )
    assert result["ok"] is False
    assert "expected fact" in result["notes"]


def test_wrong_source_fails():
    result = evaluate_answer(
        "Report accidents within 1 hour [2]."
    )
    assert result["ok"] is False


def test_missing_citation_fails():
    result = evaluate_answer(
        "Report accidents within 1 hour."
    )
    assert result["ok"] is False


def test_invented_citation_fails():
    result = evaluate_answer(
        "Report accidents within 1 hour [9]."
    )
    assert result["ok"] is False


def test_correct_answer_with_form_deadline_passes():
    result = evaluate_answer(
        "Report the accident by phone within 1 hour "
        "and submit the incident form within 24 hours [1]."
    )
    assert result["ok"] is True