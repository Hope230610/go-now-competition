"""TypedDict definitions for JSONB columns — EmotionAnalysis."""

from typing import TypedDict, NotRequired


class StressIndicator(TypedDict, total=False):
    """Individual stress indicator detected by AI."""

    factor: str
    severity: float
    source: str


class EmotionAnalysisResult(TypedDict, total=False):
    """Schema for EmotionAnalysis.analysis_result JSONB field.

    Structured output from AI emotion recognition.
    Must include _schema_version for forward-compatible parsing.
    """

    _schema_version: str
    primary_emotion: str
    primary_emotion_label: str
    secondary_emotion: str
    secondary_emotion_label: str
    intensity: float
    valence: float
    arousal: float
    potential_needs: list[str]
    stress_indicators: list[StressIndicator]
    confidence: float
    model_version: str


class PotentialNeeds(TypedDict, total=False):
    """Schema for EmotionAnalysis.potential_needs JSONB field.

    AI-inferred user needs based on emotion analysis.
    """

    items: list[str]
    confidence: float
    reasoning: str
