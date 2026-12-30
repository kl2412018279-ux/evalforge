import pytest

from evalforge import rag_target
from evalforge.runner import run_case
from evalforge.scorers import SCORERS


class FakeProvider:
    """Return a predefined AI answer without calling Ollama."""

    def __init__(self, output):
        self.output = output

    def complete(self, prompt, system=None):
        return {
            "output": self.output,
            "latency_s": 0.01,
            "tokens": 10,
        }


def make_case():
    return {
        "id": "action-deadline-test",
        "prompt": "Explain the accident reporting requirements.",
        "checks": [
            {"type": "action_deadlines"}
        ],
    }


def evaluate_answer(answer):
    return run_case(
        make_case(),
        FakeProvider(answer),
        judge=None,
        system=None,
    )


def test_scorer_registered():
    assert "action_deadlines" in SCORERS


@pytest.mark.parametrize(
    "answer",
    [
        "Report the accident within 1 hour.",
        "Report the accident within 60 minutes.",
        "Submit the incident form within 24 hours.",
        (
            "Report the accident within 1 hour "
            "and submit the incident form within 24 hours."
        ),
    ],
)
def test_correct_answers_pass(answer):
    result = evaluate_answer(answer)
    assert result["ok"] is True, result["notes"]


@pytest.mark.parametrize(
    "answer",
    [
        "Report the accident within 24 hours.",
        (
            "Report the accident within 24 hours "
            "and submit the incident form within 1 hour."
        ),
        "You do not need to report the accident within 1 hour.",
        "Reporting the accident within 1 hour is optional.",
    ],
)
def test_incorrect_answers_fail(answer):
    result = evaluate_answer(answer)
    assert result["ok"] is False


def test_unrelated_negative_statement_passes():
    result = evaluate_answer(
        "Report the accident within 1 hour. "
        "Do not admit fault to third parties."
    )

    assert result["ok"] is True


def test_retrieval_summary_does_not_affect_check():
    result = evaluate_answer(
        "Report the accident within 1 hour."
        "\n\nRetrieved from: incident_reporting.md"
    )

    assert result["ok"] is True


def test_missing_deadline_fails():
    result = evaluate_answer(
        "Report the accident."
    )

    assert result["ok"] is False