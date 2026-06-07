"""Pydantic schemas for recommendation feedback (P2)."""

from __future__ import annotations

import enum
from datetime import datetime

from pydantic import BaseModel, Field


class FeedbackType(str, enum.Enum):
    """Feedback signal type."""

    EXPLICIT = "explicit"
    IMPLICIT = "implicit"


class FeedbackAction(str, enum.Enum):
    """Specific feedback action."""

    LIKE = "like"
    DISLIKE = "dislike"
    SKIP = "skip"
    CLICK_THROUGH = "click_through"
    DWELL = "dwell"
    # Place-level feedback (Section 7)
    PLACE_CONFIRMED = "place_confirmed"
    PLACE_WRONG = "place_wrong"
    PLACE_VISITED = "place_visited"


class ExplicitFeedbackRequest(BaseModel):
    """Request for explicit feedback (like/dislike/skip/place_confirmed/place_wrong/place_visited)."""

    feedback_action: FeedbackAction = Field(
        ...,
        description="Explicit action: like, dislike, skip, place_confirmed, place_wrong, place_visited",
    )
    correct_place_name: str | None = Field(
        default=None,
        max_length=200,
        description="When feedback_action=place_wrong, the correct place name the user had in mind",
    )


class ImplicitFeedbackRequest(BaseModel):
    """Request for implicit feedback (click-through, dwell)."""

    feedback_action: FeedbackAction = Field(
        ...,
        description="Implicit action: click_through or dwell",
    )
    dwell_seconds: float | None = Field(
        default=None,
        ge=3.0,
        description="Dwell time in seconds (min 3s threshold)",
    )


class RecommendationFeedbackResponse(BaseModel):
    """Response for a submitted feedback."""

    id: int
    public_id: str
    feedback_type: FeedbackType
    feedback_action: FeedbackAction
    feedback_value: float
    created_at: datetime

    model_config = {"from_attributes": True}


class FeedbackStatsResponse(BaseModel):
    """Aggregated feedback statistics for a user."""

    total_feedbacks: int
    success_rate: float
    place_type_success: dict[str, float] = Field(
        default_factory=dict,
        description="Per-activity-type success rates",
    )
    data_points_by_type: dict[str, int] = Field(
        default_factory=dict,
        description="Feedback count per activity type",
    )
