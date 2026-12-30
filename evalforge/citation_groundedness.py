import re

from evalforge.citation import extract_citations


# Explicitly approved equivalent expressions.
# Add new groups only when their meanings are verified.
EQUIVALENT_PHRASE_GROUPS = (
    (
        "within 1 hour",
        "within one hour",
        "within 60 minutes",
        "within sixty minutes",
    ),
    (
        "2 working days",
        "two working days",
    ),
)


def normalize(text):
    """Normalize text for case-insensitive comparisons."""
    return " ".join(
        re.findall(r"\w+", str(text).lower())
    )


def contains_phrase(text, phrase):
    """Match complete normalized phrases."""
    normalized_text = normalize(text)
    normalized_phrase = normalize(phrase)

    if not normalized_phrase:
        return False

    return (
        f" {normalized_phrase} "
        in f" {normalized_text} "
    )


def equivalent_phrases(phrase):
    """
    Return approved expressions with the same meaning.

    Unknown phrases retain exact matching.
    """
    normalized = normalize(phrase)

    for group in EQUIVALENT_PHRASE_GROUPS:
        if normalized in {
            normalize(item)
            for item in group
        }:
            return group

    return (phrase,)


def contains_equivalent(text, expected_phrase):
    """Check whether text contains an approved equivalent."""
    return any(
        contains_phrase(text, alternative)
        for alternative in equivalent_phrases(expected_phrase)
    )


def verify_groundedness(
    answer,
    retrieved_chunks,
    expected_source,
    expected_fact,
    forbidden_facts=(),
):
    """
    Verify known facts against cited evidence.

    Supports approved paraphrases while preserving
    citation, source, and forbidden-fact checks.

    This is rule-based verification, not general
    natural-language understanding.
    """

    if not retrieved_chunks:
        return False, "retrieved evidence is unavailable"

    if not expected_source or not expected_fact:
        return False, "expected source or fact is missing"

    citations = extract_citations(answer)

    if not citations:
        return False, "answer contains no citations"

    for number in citations:
        if number < 1 or number > len(retrieved_chunks):
            return False, f"invalid citation [{number}]"

    cited_chunks = [
        retrieved_chunks[number - 1]
        for number in citations
    ]

    matching_chunks = [
        chunk
        for chunk in cited_chunks
        if chunk.get("source") == expected_source
    ]

    if not matching_chunks:
        return (
            False,
            f"expected source '{expected_source}' not cited"
        )

    if not contains_equivalent(answer, expected_fact):
        return (
            False,
            f"answer missing expected fact: '{expected_fact}'"
        )

    evidence_supports_fact = any(
        contains_equivalent(
            chunk.get("text", ""),
            expected_fact,
        )
        for chunk in matching_chunks
    )

    if not evidence_supports_fact:
        return (
            False,
            "cited evidence does not contain expected fact"
        )

    # Forbidden facts remain exact-phrase checks.
    # We do not automatically treat equivalent wording
    # as forbidden without explicit configuration.
    for forbidden in forbidden_facts:
        if contains_phrase(answer, forbidden):
            return (
                False,
                f"answer contains forbidden fact: '{forbidden}'"
            )

    return True, ""