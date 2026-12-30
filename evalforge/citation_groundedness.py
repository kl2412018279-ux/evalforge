import re

from evalforge.citation import extract_citations


def normalize(text):
    """Normalize text for case-insensitive phrase comparisons."""
    return " ".join(
        re.findall(r"\w+", text.lower())
    )


def contains_phrase(text, phrase):
    """Check whether a normalized phrase appears in text."""
    normalized_text = normalize(text)
    normalized_phrase = normalize(phrase)

    if not normalized_phrase:
        return False

    return (
        f" {normalized_phrase} "
        in f" {normalized_text} "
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

    Checks:
    1. Retrieved evidence exists.
    2. Citation numbers are valid.
    3. The expected source is cited.
    4. The answer contains the expected fact.
    5. The cited passage contains the expected fact.
    6. The answer avoids configured forbidden facts.

    This is deterministic verification, not general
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

    if not contains_phrase(answer, expected_fact):
        return (
            False,
            f"answer missing expected fact: '{expected_fact}'"
        )

    evidence_supports_fact = any(
        contains_phrase(
            chunk.get("text", ""),
            expected_fact
        )
        for chunk in matching_chunks
    )

    if not evidence_supports_fact:
        return (
            False,
            "cited evidence does not contain expected fact"
        )

    for forbidden in forbidden_facts:
        if contains_phrase(answer, forbidden):
            return (
                False,
                f"answer contains forbidden fact: '{forbidden}'"
            )

    return True, ""