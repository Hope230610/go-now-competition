"""Frozen contracts for recommendation output."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RecommendationItemContract:
    """Immutable API contract for a single recommendation item."""

    title: str
    description: str
    reason: str
    location_name: str
    activity_type: str
    estimated_time: str
    motivation_message: str


@dataclass(frozen=True)
class RecommendationContract:
    """Immutable API contract for the full recommendation output."""

    items: tuple[RecommendationItemContract, ...]
    schema_version: str
