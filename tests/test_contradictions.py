from evalforge.contradictions import (
    extract_deadlines,
    verify_deadline,
)


def test_one_hour():
    assert extract_deadlines("within 1 hour") == (60,)


def test_one_hour_words():
    assert extract_deadlines("within one hour") == (60,)


def test_sixty_minutes():
    assert extract_deadlines("within sixty minutes") == (60,)


def test_twenty_four_hours():
    assert extract_deadlines("within twenty four hours") == (1440,)


def test_correct_deadline():
    ok, note = verify_deadline(
        "Report accidents within 1 hour.",
        expected_minutes=60,
    )
    assert ok is True


def test_wrong_deadline():
    ok, note = verify_deadline(
        "Report accidents within 48 hours.",
        expected_minutes=60,
    )
    assert ok is False


def test_contradictory_deadline():
    ok, note = verify_deadline(
        "Report within 1 hour, but 48 hours is allowed.",
        expected_minutes=60,
        forbidden_minutes=(2880,),
    )
    assert ok is False


def test_two_valid_deadlines():
    ok, note = verify_deadline(
        "Report by phone within 1 hour and "
        "submit the incident form within 24 hours.",
        expected_minutes=60,
    )
    assert ok is True