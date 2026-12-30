import pytest

from evalforge.action_deadlines import verify_action_deadlines


@pytest.mark.parametrize(
    "answer",
    [
        (
            "The accident reporting deadline is within 1 hour "
            "of the incident, and the incident form submission "
            "deadline is within 24 hours of the incident."
        ),
        (
            "The incident form submission deadline is within "
            "24 hours, and the accident reporting deadline "
            "is within 1 hour."
        ),
        (
            "Report the accident within 1 hour and submit "
            "the incident form within 24 hours."
        ),
    ],
)
def test_correct_full_process_passes(answer):
    ok, note = verify_action_deadlines(answer)
    assert ok is True, note


@pytest.mark.parametrize(
    "answer",
    [
        (
            "The accident reporting deadline is within "
            "24 hours, and the incident form submission "
            "deadline is within 1 hour."
        ),
        (
            "The incident form submission deadline is "
            "within 1 hour, and the accident reporting "
            "deadline is within 24 hours."
        ),
    ],
)
def test_swapped_full_process_deadlines_fail(answer):
    ok, note = verify_action_deadlines(answer)
    assert ok is False


def test_actual_run_32_answer():
    answer = (
        "The accident reporting deadline is within 1 hour "
        "of the incident, and the incident form submission "
        "deadline is within 24 hours of the incident."
    )

    ok, note = verify_action_deadlines(answer)

    assert ok is True, (
        f"Correct Run #32 answer was incorrectly rejected: {note}"
    )