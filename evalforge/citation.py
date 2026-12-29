import re


def extract_citations(answer):
    """Find numbered citations such as [1], [2], and [3]."""
    return tuple(
        int(number)
        for number in re.findall(r"\[(\d+)\]", answer)
    )


def verify_citations(answer, retrieved_count, require_citation=True):
    """
    Check whether citations refer to retrieved documents.

    This checks reference numbers, not whether a document
    actually supports the AI's claim.
    """
    if not isinstance(retrieved_count, int) or retrieved_count < 0:
        raise ValueError("retrieved_count must be a non-negative integer")

    citations = extract_citations(answer)

    invalid = tuple(
        number
        for number in citations
        if number < 1 or number > retrieved_count
    )

    if invalid:
        return {
            "valid": False,
            "citations": citations,
            "invalid": invalid,
            "reason": f"Invalid citation numbers: {invalid}",
        }

    if require_citation and not citations:
        return {
            "valid": False,
            "citations": (),
            "invalid": (),
            "reason": "Answer contains no source citations",
        }

    return {
        "valid": True,
        "citations": citations,
        "invalid": (),
        "reason": "Citation references are valid",
    }