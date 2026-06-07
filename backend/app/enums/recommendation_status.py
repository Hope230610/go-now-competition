"""Recommendation status enum — lifecycle of a recommendation."""

import enum


class RecommendationStatus(str, enum.Enum):
    """Tracks the lifecycle state of a Recommendation.

    State machine:
        generated → delivered → viewed → acted_on →
        navigating → departed → arrived / action_abandoned → completed

    Also supports: failed (generation failed before delivery).
    """

    GENERATED = "generated"
    DELIVERED = "delivered"
    VIEWED = "viewed"
    ACTED_ON = "acted_on"
    # MBAL: Action lifecycle states
    NAVIGATING = "navigating"
    DEPARTED = "departed"
    ARRIVED = "arrived"
    ACTION_ABANDONED = "action_abandoned"
    COMPLETED = "completed"
    # Existing terminal states
    EXPIRED = "expired"
    FAILED = "failed"
