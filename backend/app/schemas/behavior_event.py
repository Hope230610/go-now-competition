"""Pydantic schemas for user behavior events (P2)."""

from __future__ import annotations

import enum
from datetime import datetime

from pydantic import BaseModel, Field


class BehaviorEventType(str, enum.Enum):
    """Valid behavior event types."""

    VISIT = "visit"
    SAVE = "save"
    UNSAVE = "unsave"
    CLICK_THROUGH = "click_through"
    DWELL = "dwell"
    DISMISS = "dismiss"


class UserBehaviorEventCreate(BaseModel):
    """Request schema for creating a behavior event."""

    event_type: BehaviorEventType = Field(
        ...,
        description="Behavior event type",
    )
    place_id: int | None = Field(
        default=None,
        description="FK to places (nullable for non-place events)",
    )
    device_id: str | None = Field(
        default=None,
        max_length=100,
        description="Device identity string",
    )
    event_data: dict | None = Field(
        default=None,
        description="Flexible event metadata",
    )


class UserBehaviorEventResponse(BaseModel):
    """Response schema for a behavior event."""

    id: int
    public_id: str
    event_type: BehaviorEventType
    place_id: int | None = None
    device_id: str | None = None
    event_data: dict | None = None
    created_at: datetime

    model_config = {"from_attributes": True}
