"""StabilizationDetector — detects consecutive stable emotional states.

Finds windows where emotion state variance remains below 0.15.
Tracks the duration (session count) of stabilization windows.

Governance: treats stabilization as behavioral, not clinical.
Stability is a behavioral pattern, not a mental health indicator.
"""

from __future__ import annotations

from app.schemas.runtime import SessionPairAnalysis

# Variance threshold for "stable" state
VARIANCE_THRESHOLD = 0.15


def detect_longest_stabilization_window(
    pairs: list[SessionPairAnalysis],
) -> int:
    """Find the longest consecutive window of stable emotion states.

    A "stable" state is defined by the session's valence being within
    VARIANCE_THRESHOLD of the mean of the current window.

    Args:
        pairs: session pair analyses (ordered chronologically)

    Returns:
        Longest stabilization window duration (session count)
    """
    if not pairs:
        return 0

    # Collect all valences from pairs (use valence_b as the "current" state)
    valences = [p.valence_b for p in pairs]

    max_window = 1
    current_window = 1
    window_values = [valences[0]]

    for i in range(1, len(valences)):
        val = valences[i]
        # Compute variance of current window + new value
        candidate = window_values + [val]
        mean_val = sum(candidate) / len(candidate)
        variance = sum((v - mean_val) ** 2 for v in candidate) / len(candidate)

        if variance < VARIANCE_THRESHOLD:
            current_window += 1
            window_values = candidate
            max_window = max(max_window, current_window)
        else:
            # Reset window
            current_window = 1
            window_values = [val]

    return max_window
