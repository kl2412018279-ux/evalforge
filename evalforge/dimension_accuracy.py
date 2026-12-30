DIMENSION_CHECKS = {
    "factual": (
        "action_deadlines",
    ),
    "citation": (
        "valid_citations",
        "citation_source_match",
    ),
}


def evaluate_dimension(check_results, dimension):
    """
    Calculate one automated evaluation dimension.

    Returns:
        True  = all required checks passed
        False = at least one required check failed
        None  = insufficient evaluation information

    Missing checks are never treated as PASS.
    """

    required = DIMENSION_CHECKS.get(dimension)

    if required is None:
        raise ValueError(
            f"Unknown dimension: {dimension}"
        )

    results = {}

    for check in check_results:

        check_type = check.get("type")

        if check_type in required:
            results.setdefault(
                check_type,
                [],
            ).append(
                bool(check.get("passed"))
            )

    # All required checks must be present.
    if not all(
        check_type in results
        for check_type in required
    ):
        return None

    return all(
        passed
        for check_type in required
        for passed in results[check_type]
    )


def compare_dimension(
    automated,
    human,
):
    """
    Compare an automated decision
    against a human-reviewed label.
    """

    if automated is None or human is None:
        return {
            "evaluated": False,
            "agree": None,
        }

    return {
        "evaluated": True,
        "agree": automated == human,
    }