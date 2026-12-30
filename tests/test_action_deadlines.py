import pytest

from evalforge.action_deadlines import verify_action_deadlines


@pytest.mark.parametrize(
    "answer",
    [
        "Report the accident within 1 hour.",
        "Report an accident within one hour.",
        "Accidents must be reported within 60 minutes.",
        "Submit the incident form within 24 hours.",
        "Report the accident within 1 hour. "
        "Submit the incident form within 24 hours.",
    ],
)
def test_correct_deadlines(answer):
    ok, note = verify_action_deadlines(answer)
    assert ok is True, note


@pytest.mark.parametrize(
    "answer",
    [
        "Report the accident within 24 hours.",
        "Report an accident within 48 hours.",
        "Submit the incident form within 1 hour.",
        "Accidents must be reported within 2 hours.",
    ],
)
def test_wrong_deadlines(answer):
    ok, note = verify_action_deadlines(answer)
    assert ok is False


def test_missing_deadline():
    ok, note = verify_action_deadlines(
        "Report the accident."
    )
    assert ok is False


def test_unknown_action():
    ok, note = verify_action_deadlines(
        "The vehicle must be cleaned."
    )
    assert ok is False