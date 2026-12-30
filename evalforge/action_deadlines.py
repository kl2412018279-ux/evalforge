import re

from evalforge.contradictions import extract_deadlines


ACTION_RULES = {
    "accident_report": {
        "expected_minutes": 60,
    },
    "incident_form": {
        "expected_minutes": 1440,
    },
}


NEGATION_PATTERNS = (
    r"\bdo(?:es)? not need to\b",
    r"\bdon't need to\b",
    r"\bdoesn't need to\b",
    r"\bnot required to\b",
    r"\bnot mandatory to\b",
    r"\bdo(?:es)? not have to\b",
    r"\bdon't have to\b",
    r"\bdoesn't have to\b",
    r"\bcan skip\b",
    r"\bmay skip\b",
    r"\bis optional\b",
    r"\bare optional\b",
    r"\bnot necessary to\b",
    r"\bno need to\b",
)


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
    to avoid confusing it with accident reporting.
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


def contains_negation(text):
    """
    Detect common expressions that make
    a mandatory policy action optional.

    This checks known wording patterns.
    It does not provide full language understanding.
    """
    normalized = str(text).lower()

    return any(
        re.search(pattern, normalized)
        for pattern in NEGATION_PATTERNS
    )


def verify_action_deadlines(answer):
    """
    Check known action-specific deadlines.

    Expected policy:
    - Accident reporting: 60 minutes
    - Incident form submission: 1440 minutes

    Rejects:
    - Incorrect deadlines
    - Additional contradictory deadlines
    - Recognized statements making required
      actions optional

    This is a limited rule-based checker.
    """

    if not isinstance(answer, str) or not answer.strip():
        return False, "answer is empty"

    clauses = split_clauses(answer)

    checked = 0
    previous_action = None

    for clause in clauses:

        action = identify_action(clause)

        # A continuation may refer to the
        # previously identified policy action.
        if action is None:
            action = previous_action

        if action is None:
            continue

        deadlines = extract_deadlines(clause)

        # Check negation only when the clause
        # refers to a recognized policy action
        # and contains a deadline.
        #
        # This prevents unrelated statements,
        # such as "Do not admit fault",
        # from causing an automatic failure.
        if deadlines and contains_negation(clause):
            return (
                False,
                f"{action}: policy requirement "
                f"incorrectly described as optional"
            )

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