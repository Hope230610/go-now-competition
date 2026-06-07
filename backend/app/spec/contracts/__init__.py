"""Frozen API contracts — stable boundary between backend pipeline and frontend.

These dataclasses enforce immutability at the Python level.
They define what the pipeline MUST produce and what the frontend can depend on.
"""

from app.spec.contracts.emotion_analysis import EmotionAnalysisContract
from app.spec.contracts.pipeline_result import PipelineResultContract
from app.spec.contracts.recommendation import (
    RecommendationContract,
    RecommendationItemContract,
)

__all__ = [
    "EmotionAnalysisContract",
    "PipelineResultContract",
    "RecommendationContract",
    "RecommendationItemContract",
]
