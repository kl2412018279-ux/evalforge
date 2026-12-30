def summarize_accuracy(results, dimension):
    """
    Calculate agreement and evaluation coverage
    for one evaluation dimension.

    Only human-reviewed cases are included.

    Missing automated decisions are counted
    as not evaluated.
    """

    rows = [
        row
        for row in results
        if row.get("dimension") == dimension
        and row.get("human") is not None
    ]

    reviewed = len(rows)

    evaluated = [
        row
        for row in rows
        if row.get("evaluated")
    ]

    compared = len(evaluated)

    agreed = sum(
        1
        for row in evaluated
        if row.get("agree") is True
    )

    false_alarms = sum(
        1
        for row in evaluated
        if row.get("automated") is False
        and row.get("human") is True
    )

    misses = sum(
        1
        for row in evaluated
        if row.get("automated") is True
        and row.get("human") is False
    )

    correct_rejections = sum(
        1
        for row in evaluated
        if row.get("automated") is False
        and row.get("human") is False
    )

    return {
        "dimension": dimension,
        "reviewed": reviewed,
        "evaluated": compared,
        "not_evaluated": reviewed - compared,
        "agreed": agreed,
        "false_alarms": false_alarms,
        "misses": misses,
        "correct_rejections": correct_rejections,
        "agreement": (
            agreed / compared
            if compared
            else None
        ),
        "coverage": (
            compared / reviewed
            if reviewed
            else None
        ),
    }