"""Pydantic schemas for event ingestion API."""

from pydantic import BaseModel, Field


class EventIngestRequest(BaseModel):
    event_type: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Event type (recommendation_delivered, recommendation_clicked, feedback_submitted)",
    )
    recommendation_item_id: str | None = Field(
        default=None,
        description="Public ID of the specific recommendation item",
    )
    event_data: dict = Field(
        default_factory=dict,
        description="Event-specific payload",
    )


class EventIngestResponse(BaseModel):
    acknowledged: bool = True


class EventRecord(BaseModel):
    type: str
    at: str
    data: dict = {}


class SessionTimelineResponse(BaseModel):
    session_id: str
    events: list[EventRecord]
