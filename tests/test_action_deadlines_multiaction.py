import pytest

from evalforge.action_deadlines import verify_action_deadlines


@pytest.mark.parametrize(
    "answer",
    [
        (
            "Report the accident within 1 hour "
            "and submit the incident form within 24 hours."
        ),
        (
            "Submit the incident form within 24 hours "
            "and report the accident within 1 hour."
        ),
    ],
)
def test_correct_multiple_actions(answer):
    ok, note = verify_action_deadlines(answer)
    assert ok is True, note


@pytest.mark.parametrize(
    "answer",
    [
        (
            "Report the accident within 24 hours "
            "and submit the incident form within 1 hour."
        ),
        (
            "Submit the incident form within 1 hour "
            "and report the accident within 24 hours."
        ),
    ],
)
def test_swapped_deadlines_fail(answer):
    ok, note = verify_action_deadlines(answer)
    assert ok is False, (
        "Incorrect deadlines were accepted"
    )


def test_extra_wrong_reporting_deadline_fails():
    ok, note = verify_action_deadlines(
        "Report the accident within 1 hour, "
        "but reporting within 48 hours is also allowed."
    )

    assert ok is False


def test_separate_correct_sentences_pass():
    ok, note = verify_action_deadlines(
        "Report the accident within 1 hour. "
        "Submit the incident form within 24 hours."
    )

    assert ok is True, note