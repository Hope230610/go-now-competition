"""Price Normalizer — maps monetary cost to user-facing price levels.

Converts raw cost values (e.g., 人均消费 from Amap) into categorical
price levels ($/$$/$$$) for constraint matching and display.
"""


def normalize_price(cost: float | None) -> str | None:
    """Map cost (元/人) to price level.

    Args:
        cost: Per-person cost in CNY. None if unavailable.

    Returns:
        "$" for ≤50, "$$" for 51-150, "$$$" for >150, None if input is None.
    """
    if cost is None:
        return None
    if cost <= 50:
        return "$"
    elif cost <= 150:
        return "$$"
    else:
        return "$$$"


def budget_to_price_levels(budget_level: str) -> set[str] | None:
    """Map user budget level to acceptable price levels.

    Args:
        budget_level: "low", "medium", or "high".

    Returns:
        Set of acceptable price levels, or None (no filtering).
    """
    mapping = {
        "low": {"$", "$$"},
        "medium": {"$", "$$", "$$$"},
        "high": {"$$", "$$$"},
    }
    return mapping.get(budget_level)


def price_match_score(price_level: str | None, budget_level: str) -> float:
    """Compute how well a POI's price matches user budget.

    Args:
        price_level: POI price level ($/$$/$$$).
        budget_level: User budget level (low/medium/high).

    Returns:
        Match score 0.0-1.0. 1.0 = perfect match, 0.5 = acceptable, 0.0 = mismatch.
    """
    if price_level is None:
        return 0.5  # Unknown price → neutral

    acceptable = budget_to_price_levels(budget_level)
    if acceptable is None:
        return 0.5

    if price_level in acceptable:
        # Perfect match for the budget tier
        if budget_level == "low" and price_level == "$":
            return 1.0
        if budget_level == "high" and price_level == "$$$":
            return 1.0
        return 0.8
    else:
        return 0.2
