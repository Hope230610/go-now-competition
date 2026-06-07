"""RelapseTracker — tracks intervals between positive and negative states.

Measures the number of sessions between a positive state (valence > 0.2)
and the next negative state (valence < -0.2). Uses EMA of last 5 intervals.

Governance: does not infer "relapse risk" or clinical patterns.
Describes behavioral rhythm, not psychological state.
"""

from __future__ import annotations

from app.schemas.runtime import SessionPairAnalysis

# EMA smoothing factor
ALPHA = 0.3

# Number of recent intervals to track
MAX_RECENT_INTERVALS = 5

# State thresholds
POSITIVE_THRESHOLD = 0.2
NEGATIVE_THRESHOLD = -0.2


def compute_relapse_interval(
    pairs: list[SessionPairAnalysis],
    current_interval: float = 0.0,
) -> float:
    """Compute relapse interval from session pairs.

    Counts sessions between positive state and next negative state.
    Returns EMA of the last MAX_RECENT_INTERVALS such intervals.

    Args:
        pairs: session pair analyses (ordered chronologically)
        current_interval: existing interval for EMA update (0.0 for new)

    Returns:
        Average relapse interval in sessions (0.0 if insufficient data)
    """
    intervals: list[float] = []
    sessions_since_positive = 0

    for pair in pairs:
        # Check if current session is positive
        if pair.valence_b > POSITIVE_THRESHOLD:
            sessions_since_positive = 0
        elif pair.valence_b < NEGATIVE_THRESHOLD and sessions_since_positive > 0:
            # Found a relapse — record the interval
            intervals.append(float(sessions_since_positive))
            sessions_since_positive = 0

        sessions_since_positive += 1

    if not intervals:
        return current_interval

    # Use EMA over recent intervals
    recent = intervals[-MAX_RECENT_INTERVALS:]
    result = current_interval
    for interval in recent:
        result = result + ALPHA * (interval - result)

    return round(max(0.0, result), 2)
