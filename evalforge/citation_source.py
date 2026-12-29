from evalforge.citation import extract_citations


def verify_citation_sources(
    answer,
    retrieved_chunks,
    expected_source,
):
    """
    Check whether an AI answer cites the expected document.

    Citation [1] corresponds to retrieved_chunks[0].
    Citation [2] corresponds to retrieved_chunks[1].
    """

    if retrieved_chunks is None:
        return False, "retrieved evidence is unavailable"

    if not expected_source:
        return False, "expected source is missing"

    citations = extract_citations(answer)

    if not citations:
        return False, "answer contains no citations"

    for number in citations:
        if number < 1 or number > len(retrieved_chunks):
            return False, f"invalid citation [{number}]"

    cited_sources = {
        retrieved_chunks[number - 1].get("source")
        for number in citations
    }

    if expected_source not in cited_sources:
        return (
            False,
            f"expected source '{expected_source}' "
            f"not cited; found: {sorted(str(s) for s in cited_sources)}",
        )

    return True, ""