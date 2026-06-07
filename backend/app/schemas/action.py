"""Pydantic schemas for ActionSession API."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ActionSessionCreate(BaseModel):
    """Request body for creating an action session."""

    emotion_session_id: str = Field(
        ...,
        description="Public ID of the originating emotion session",
    )
    place_id: str | None = Field(
        default=None,
        description="Public ID of the destination place",
    )
    place_name: str | None = Field(
        default=None,
        max_length=200,
        description="Destination place name",
    )
    latitude: float | None = Field(
        default=None,
        description="Destination latitude",
    )
    longitude: float | None = Field(
        default=None,
        description="Destination longitude",
    )
    recommendation_item_id: str | None = Field(
        default=None,
        description="Public ID of the selected recommendation item",
    )


class ActionSessionResponse(BaseModel):
    """Response for action session operations."""

    action_session_id: str = Field(..., description="Public UUID of the action session")
    action_state: str = Field(..., description="Current action lifecycle state")
    place_name: str | None = Field(default=None)
    navigation_opened_at: datetime | None = None
    departure_confirmed_at: datetime | None = None
    arrival_confirmed_at: datetime | None = None
    abandoned_at: datetime | None = None
    reflected_at: datetime | None = None

    model_config = {"from_attributes": True}


class ActionSessionUpdate(BaseModel):
    """Request body for updating action state."""

    action_state: str = Field(
        ...,
        description="Target action state (must be a valid transition)",
    )


class ReflectionSubmit(BaseModel):
    """Request body for submitting a reflection."""

    text: str | None = Field(
        default=None,
        max_length=2000,
        description="Optional reflection text",
    )
