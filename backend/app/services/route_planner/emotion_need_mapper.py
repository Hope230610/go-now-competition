"""EmotionNeedMapper — maps emotion to need + recovery sequence.

Pure logic, no DB dependency.
"""

from __future__ import annotations

from app.schemas.route import EmotionNeedResult
from app.services.route_planner.recovery_sequences import get_recovery_profile


def map_emotion_to_need(emotion: str) -> EmotionNeedResult:
    """Map an emotion tag to a structured need + recovery sequence.

    Args:
        emotion: Primary emotion tag (e.g. "fatigue", "stress", "boredom").

    Returns:
        EmotionNeedResult with emotion, need, route_style, and recovery_sequence.
    """
    profile = get_recovery_profile(emotion)
    return EmotionNeedResult(
        emotion=emotion.lower(),
        need=profile.need,
        route_style=profile.route_style,
        recovery_sequence=list(profile.sequence),
    )
