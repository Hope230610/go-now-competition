"""Pydantic schemas for preference signals and profiles."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class PreferenceSignalRead(BaseModel):
    """Read model for a single preference signal."""

    signal_key: str
    value: float = Field(ge=0.0, le=1.0)
    confidence: float = Field(ge=0.0, le=1.0)
    observation_count: int = Field(ge=0)
    last_updated_at: datetime
    decay_rate: float
    derived_from: list[int] | None = None
    stability_score: float = Field(ge=0.0, le=1.0)


class PreferenceSignalWrite(BaseModel):
    """Write model for upserting a preference signal."""

    signal_key: str
    value: float = Field(ge=0.0, le=1.0)
    confidence: float = Field(ge=0.0, le=1.0)
    observation_count: int = Field(ge=0)
    decay_rate: float
    derived_from: list[int] | None = None
    stability_score: float = Field(ge=0.0, le=1.0, default=0.0)


class PreferenceProfile(BaseModel):
    """Snapshot of a user's active preference signals.

    Used by adaptive scoring and intervention to modulate
    recommendations based on accumulated behavioral evidence.
    """

    user_id: int
    signals: list[PreferenceSignalRead] = Field(default_factory=list)
    generated_at: datetime | None = None
