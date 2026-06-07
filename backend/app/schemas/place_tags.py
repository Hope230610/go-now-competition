"""Pydantic schemas for place contextual attributes (P2)."""

from __future__ import annotations

import enum

from pydantic import BaseModel, Field


class Atmosphere(str, enum.Enum):
    QUIET = "quiet"
    LIVELY = "lively"
    SERENE = "serene"
    ENERGETIC = "energetic"
    COZY = "cozy"
    MODERN = "modern"


class CrowdLevel(str, enum.Enum):
    EMPTY = "empty"
    LOW = "low"
    MODERATE = "moderate"
    BUSY = "busy"
    PACKED = "packed"


class Setting(str, enum.Enum):
    INDOOR = "indoor"
    OUTDOOR = "outdoor"
    SEMI_OUTDOOR = "semi-outdoor"


class NoiseLevel(str, enum.Enum):
    SILENT = "silent"
    LOW = "low"
    MODERATE = "moderate"
    LOUD = "loud"


class ContextualAttrs(BaseModel):
    """Validated contextual attributes for place-emotion matching."""

    atmosphere: Atmosphere | None = Field(default=None, description="Place atmosphere")
    crowd_level: CrowdLevel | None = Field(default=None, description="Crowd density")
    setting: Setting | None = Field(default=None, description="Indoor/outdoor setting")
    noise_level: NoiseLevel | None = Field(default=None, description="Noise level")


class PlaceTagUpdateRequest(BaseModel):
    """Request to update contextual attributes for a place."""

    contextual_attrs: ContextualAttrs = Field(
        ...,
        description="Contextual attributes to set",
    )


class PlaceTagUpdateResponse(BaseModel):
    """Response for a place tag update."""

    place_id: int
    contextual_attrs: ContextualAttrs
