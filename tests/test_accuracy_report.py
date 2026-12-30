from evalforge.accuracy_report import calculate_accuracy


def make_row(case_id, check_type, passed):
    return {
        "case_id": case_id,
        "check_type": check_type,
        "passed": int(passed),
    }


def test_correct_automated_decisions():
    labels = {
        "case-1": {
            "factual": True,
            "citation": True,
        }
    }

    rows = [
        make_row("case-1", "action_deadlines", True),
        make_row("case-1", "valid_citations", True),
        make_row("case-1", "citation_source_match", True),
    ]

    results = calculate_accuracy(labels, rows)

    assert len(results) == 2
    assert all(r["agree"] is True for r in results)


def test_factual_false_alarm():
    labels = {
        "case-1": {
            "factual": True,
            "citation": True,
        }
    }

    rows = [
        make_row("case-1", "action_deadlines", False),
        make_row("case-1", "valid_citations", True),
        make_row("case-1", "citation_source_match", True),
    ]

    results = calculate_accuracy(labels, rows)

    factual = next(
        r for r in results
        if r["dimension"] == "factual"
    )

    assert factual["automated"] is False
    assert factual["human"] is True
    assert factual["agree"] is False


def test_citation_missed_failure():
    labels = {
        "case-1": {
            "factual": True,
            "citation": False,
        }
    }

    rows = [
        make_row("case-1", "action_deadlines", True),
        make_row("case-1", "valid_citations", True),
        make_row("case-1", "citation_source_match", True),
    ]

    results = calculate_accuracy(labels, rows)

    citation = next(
        r for r in results
        if r["dimension"] == "citation"
    )

    assert citation["automated"] is True
    assert citation["human"] is False
    assert citation["agree"] is False


def test_missing_automated_checks():
    labels = {
        "case-1": {
            "factual": True,
            "citation": False,
        }
    }

    rows = [
        {
            "case_id": "case-1",
            "check_type": None,
            "passed": None,
        }
    ]

    results = calculate_accuracy(labels, rows)

    assert len(results) == 2

    for result in results:
        assert result["automated"] is None
        assert result["evaluated"] is False
        assert result["agree"] is None


def test_partial_citation_evaluation():
    labels = {
        "case-1": {
            "factual": True,
            "citation": True,
        }
    }

    rows = [
        make_row("case-1", "action_deadlines", True),
        make_row("case-1", "valid_citations", True),
    ]

    results = calculate_accuracy(labels, rows)

    citation = next(
        r for r in results
        if r["dimension"] == "citation"
    )

    assert citation["automated"] is None
    assert citation["evaluated"] is False