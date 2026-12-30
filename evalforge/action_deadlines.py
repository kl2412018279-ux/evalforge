import re

from evalforge.contradictions import extract_deadlines


ACTION_RULES = {
    "accident_report": {
        "patterns": (
            r"\breport(?:ing|ed|s)?\b",
            r"\baccidents?\b.{0,30}\breported\b",
        ),
        "expected_minutes": 60,
    },
    "incident_form": {
        "patterns": (
            r"\bsubmit\b.{0,30}\bincident form\b",
            r"\bincident form\b.{0,30}\bsubmitted\b",
        ),
        "expected_minutes": 1440,
    },
}


def normalize(text):
    """Normalize text for matching."""
    return " ".join(
        re.findall(r"\w+", str(text).lower())
    )


def split_clauses(text):
    """
    Split an answer into smaller statements.

    Handles sentences, commas, and common
    joining words such as 'and' and 'but'.
    """
    parts = re.split(
        r"[.!?;,]+|\b(?:and|but)\b",
        text,
        flags=re.IGNORECASE,
    )

    return tuple(
        part.strip()
        for part in parts
        if part.strip()
    )


def identify_action(text):
    """
    Identify the policy action in a clause.

    Incident-form submission is checked first
    so that its deadline is not confused with
    accident reporting.
    """
    normalized = normalize(text)

    if (
        "incident form" in normalized
        and (
            "submit" in normalized
            or "submitted" in normalized
        )
    ):
        return "incident_form"

    if re.search(
        r"\breport(?:ing|ed|s)?\b",
        normalized,
    ):
        return "accident_report"

    return None


def verify_action_deadlines(answer):
    """
    Check known action-specific deadlines.

    Each clause is evaluated separately.

    Expected policy:
    - Accident reporting: 60 minutes
    - Incident form submission: 1440 minutes

    An additional deadline attached to the
    same action must also be correct.

    This is a limited rule-based checker,
    not general natural-language understanding.
    """

    if not isinstance(answer, str) or not answer.strip():
        return False, "answer is empty"

    clauses = split_clauses(answer)

    checked = 0
    previous_action = None

    for clause in clauses:

        action = identify_action(clause)

        # A continuation such as:
        # "but within 48 hours is also allowed"
        # inherits the preceding action.
        if action is None:
            action = previous_action

        if action is None:
            continue

        deadlines = extract_deadlines(clause)

        # A clause without a deadline may simply
        # introduce an action explained in the
        # following clause.
        if not deadlines:
            previous_action = action
            continue

        expected = ACTION_RULES[action][
            "expected_minutes"
        ]

        for deadline in deadlines:

            if deadline != expected:
                return (
                    False,
                    f"{action}: incorrect deadline "
                    f"{deadline} minutes; "
                    f"expected {expected} minutes"
                )

        checked += 1
        previous_action = action

    if checked == 0:
        return (
            False,
            "no recognized policy action with "
            "a deadline found"
        )

    return True, ""