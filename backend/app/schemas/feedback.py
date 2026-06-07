"""Pydantic schemas for feedback submission API."""

from datetime import datetime

from pydantic import BaseModel, Field


class SelectionContext(BaseModel):
    """Context for Top-K recommendation selection feedback."""

    selected_rank: int = Field(
        ...,
        ge=1,
        le=3,
        description="1-based rank of the selected recommendation",
    )
    total_options: int = Field(
        ...,
        ge=1,
        le=3,
        description="Total number of recommendations shown",
    )
    unselected_item_ids: list[str] = Field(
        default_factory=list,
        description="Public IDs of recommendations that were not selected",
    )
    selection_type: str = Field(
        default="chosen",
        pattern="^(chosen|not_chosen)$",
        description="Whether this item was chosen or not chosen",
    )


class FeedbackSubmitRequest(BaseModel):
    recommendation_item_id: str = Field(
        ...,
        description="Public ID of the recommendation item",
    )
    went_out: bool = Field(
        ...,
        description="Whether the user actually went out",
    )
    satisfaction: int | None = Field(
        default=None,
        ge=1,
        le=5,
        description="User satisfaction rating 1-5",
    )
    mood_after: str | None = Field(
        default=None,
        pattern="^(worse|same|better|much_better)$",
        description="Post-action mood",
    )
    selection_context: SelectionContext | None = Field(
        default=None,
        description="Top-K selection context when feedback is part of a selection event",
    )


class FeedbackSubmitResponse(BaseModel):
    acknowledged: bool = True


class PendingFeedbackContext(BaseModel):
    session_id: str
    recommendation_item_id: str
    title: str
    location_name: str
    completed_at: str
    hours_since: float
