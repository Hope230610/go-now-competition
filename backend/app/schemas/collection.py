"""Pydantic schemas for Collection API."""

from pydantic import BaseModel, Field


class CollectionCreateRequest(BaseModel):
    """Request body for creating a collection."""
    place_id: str = Field(..., description="Public ID of the place to collect")


class CollectionResponse(BaseModel):
    """A collection record."""
    id: str
    place_id: str
    place_name: str | None = None
    place_type: str | None = None
    tags: list[str] | None = None
    collected_at: str


class CollectionListResponse(BaseModel):
    """Response for listing user collections."""
    collections: list[CollectionResponse]
    total: int
