"""Frozen contract for the complete pipeline result."""

from __future__ import annotations

from dataclasses import dataclass

from app.spec.contracts.emotion_analysis import EmotionAnalysisContract
from app.spec.contracts.recommendation import RecommendationItemContract


@dataclass(frozen=True)
class PipelineResultContract:
    """Immutable API contract for the complete pipeline output.

    This is the stable boundary between backend and frontend.
    All fields are immutable. Version fields are always present.
    """

    # Emotion
    emotion_analysis: EmotionAnalysisContract

    # Scenario
    scenario_type: str
    strategy: str
    time_context: str
    scenario_confidence: float
    matched_rules: tuple[str, ...]

    # Recommendations
    recommendations: tuple[RecommendationItemContract, ...]

    # Motivation
    motivation_message: str

    # Versioning
    spec_version: str
    runtime_version: str
