from evalforge.citation import verify_citations


def test_valid_citation():
    result = verify_citations(
        "Bookings require approval [1].",
        retrieved_count=3
    )
    assert result["valid"] is True


def test_multiple_citations():
    result = verify_citations(
        "Approval is required [1] and receipts must be kept [2].",
        retrieved_count=3
    )
    assert result["valid"] is True


def test_invalid_citation():
    result = verify_citations(
        "Approval is required [5].",
        retrieved_count=3
    )
    assert result["valid"] is False
    assert result["invalid"] == (5,)


def test_zero_citation():
    result = verify_citations(
        "Approval is required [0].",
        retrieved_count=3
    )
    assert result["valid"] is False


def test_missing_citation():
    result = verify_citations(
        "Approval is required.",
        retrieved_count=3
    )
    assert result["valid"] is False


def test_optional_citation():
    result = verify_citations(
        "I don't know based on the policy documents.",
        retrieved_count=3,
        require_citation=False
    )
    assert result["valid"] is True


def test_no_documents():
    result = verify_citations(
        "Approval is required [1].",
        retrieved_count=0
    )
    assert result["valid"] is False
