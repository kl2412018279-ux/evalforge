import pytest

from evalforge.action_deadlines import verify_action_deadlines


@pytest.mark.parametrize(
    "answer",
    [
        "You must report the accident within 1 hour.",
        "Report the accident within 60 minutes.",
        "The accident must be reported within one hour.",
        "Submit the incident form within 24 hours.",
    ],
)
def test_correct_requirements_pass(answer):
    ok, note = verify_action_deadlines(answer)
    assert ok is True, note


@pytest.mark.parametrize(
    "answer",
    [
        "You do not need to report the accident within 1 hour.",
        "You are not required to report the accident within 1 hour.",
        "Reporting the accident within 1 hour is optional.",
        "You can skip reporting the accident within 1 hour.",
        "You do not have to submit the incident form within 24 hours.",
    ],
)
def test_negated_requirements_fail(answer):
    ok, note = verify_action_deadlines(answer)
    assert ok is False, (
        f"Incorrect policy statement was accepted: {answer}"
    )


def test_correct_requirement_with_unrelated_negative_statement():
    answer = (
        "Report the accident within 1 hour. "
        "Do not admit fault to third parties."
    )

    ok, note = verify_action_deadlines(answer)
    assert ok is True, note


def test_correct_two_actions():
    answer = (
        "Report the accident within 1 hour "
        "and submit the incident form within 24 hours."
    )

    ok, note = verify_action_deadlines(answer)
    assert ok is True, note