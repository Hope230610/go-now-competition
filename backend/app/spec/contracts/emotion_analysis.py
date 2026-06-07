"""Frozen contract for emotion analysis output."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EmotionAnalysisContract:
    """Immutable API contract for emotion analysis response.

    This is the stable shape that the frontend consumes.
    Tuples are used instead of lists to support frozen dataclasses.
    """

    primary_emotion: str
    secondary_emotion: str | None
    intensity: int
    confidence: float
    raw_labels_matched: tuple[str, ...]
    schema_version: str
