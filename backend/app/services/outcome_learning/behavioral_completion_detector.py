"""BehavioralCompletionDetector — detects if user acted on recommendation.

Completion = visited the recommended place within 48h.
Save without visit is NOT completion.
Dismissal is NOT completion.

Governance: completion is behavioral signal, not engagement optimization.
"""

from __future__ import annotations

from datetime import datetime, timezone

# Completion window in hours
COMPLETION_WINDOW_HOURS = 48


def detect_completion(
    recommendation_time: datetime,
    visit_time: datetime | None,
    recommendation_place_id: int | None,
    visit_place_id: int | None,
) -> bool:
    """Detect if user completed the recommended action.

    Args:
        recommendation_time: when recommendation was made
        visit_time: when user visited a place (if any)
        recommendation_place_id: place_id of the recommendation
        visit_place_id: place_id of the visit

    Returns:
        True if user visited the recommended place within 48h
    """
    if visit_time is None or recommendation_place_id is None or visit_place_id is None:
        return False

    # Must be the same place
    if recommendation_place_id != visit_place_id:
        return False

    # Must be within window
    if recommendation_time.tzinfo is None:
        recommendation_time = recommendation_time.replace(tzinfo=timezone.utc)
    if visit_time.tzinfo is None:
        visit_time = visit_time.replace(tzinfo=timezone.utc)

    hours_since = (visit_time - recommendation_time).total_seconds() / 3600.0
    return 0 <= hours_since <= COMPLETION_WINDOW_HOURS
