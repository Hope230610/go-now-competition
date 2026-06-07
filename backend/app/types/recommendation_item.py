"""TypedDict definitions for JSONB columns — RecommendationItem."""

from typing import TypedDict


class RecommendationMetadata(TypedDict, total=False):
    """Schema for RecommendationItem.metadata JSONB field.

    Additional scoring and ranking data for a single recommendation item.
    """

    emotion_match_score: float
    scenario_fit_score: float
    distance_score: float
    overall_confidence: float
    ranking_position: int
    strategy_weights: dict[str, float]
