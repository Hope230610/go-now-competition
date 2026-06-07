"""Pydantic schemas for Memory API responses."""

from pydantic import BaseModel, Field


class LastOutingContext(BaseModel):
    """Context of the user's most recent outing."""
    date: str
    location: str | None = None
    activity: str | None = None
    satisfaction: int | None = Field(None, ge=1, le=5)
    mood_after: str | None = None


class MemorySummaryResponse(BaseModel):
    """Aggregated memory summary for the user."""
    last_outing: LastOutingContext | None = None
    days_since_outing: int | None = None
    total_outings: int = 0
    streak: int = 0
    trajectory_hint: str = Field(
        description="improving | stable | struggling"
    )


class TimelineEntry(BaseModel):
    """Single outing entry in the recovery timeline."""
    date: str
    location: str | None = None
    emotion_before: str | None = None
    satisfaction: int | None = Field(None, ge=1, le=5)
    mood_after: str | None = None
    visit_status: str = Field(
        default="analyzed",
        description="analyzed | visited — whether user confirmed arrival",
    )


class MemoryTimelineResponse(BaseModel):
    """Paginated timeline of outings."""
    entries: list[TimelineEntry]
    page: int = 1
    limit: int = 20
    has_more: bool = False
