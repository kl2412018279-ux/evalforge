import re


NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "twenty four": 24,
    "forty eight": 48,
    "sixty": 60,
}


def extract_deadlines(text):
    """Find simple hour/minute deadlines in text."""

    normalized = text.lower().replace("-", " ")

    for word, number in sorted(
        NUMBER_WORDS.items(),
        key=lambda item: len(item[0]),
        reverse=True,
    ):
        normalized = re.sub(
            rf"\b{word}\b",
            str(number),
            normalized,
        )

    pattern = r"\b(\d+)\s*(hours?|minutes?)\b"

    deadlines = []

    for match in re.finditer(pattern, normalized):
        amount = int(match.group(1))
        unit = match.group(2)

        minutes = (
            amount * 60
            if unit.startswith("hour")
            else amount
        )

        deadlines.append(minutes)

    return tuple(deadlines)


def verify_deadline(
    answer,
    expected_minutes,
    forbidden_minutes=(),
):
    """
    Verify that an answer contains the expected deadline.

    Reject configured incorrect deadlines.

    This checks numbers, not which action they describe.
    """

    deadlines = extract_deadlines(answer)

    if expected_minutes not in deadlines:
        return False, (
            f"expected deadline of "
            f"{expected_minutes} minutes not found"
        )

    for forbidden in forbidden_minutes:
        if forbidden in deadlines:
            return False, (
                f"contradictory deadline detected: "
                f"{forbidden} minutes"
            )

    return True, ""