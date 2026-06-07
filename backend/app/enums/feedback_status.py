"""Feedback status enum — tracks whether feedback has been collected."""

import enum


class FeedbackStatus(str, enum.Enum):
    """Tracks feedback collection state for a Recommendation.

    - PENDING: feedback not yet collected
    - SUBMITTED: user has provided feedback
    - EXPIRED: feedback window expired without response
    """

    PENDING = "pending"
    SUBMITTED = "submitted"
    COMPLETED = "completed"
    EXPIRED = "expired"
