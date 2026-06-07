"""Emotion Tag Scorer — computes fit between user emotion and place contextual attributes.

Scores alignment between the user's emotional context (emotion + need_vector)
and a place's contextual_attrs (atmosphere, crowd_level, setting, noise_level).

Part of the unified-place-scoring pipeline, contributing the `emotion_tag_fit`
dimension to the RecommendationScore.
"""

from __future__ import annotations

from dataclasses import dataclass

import structlog

logger = structlog.get_logger(__name__)

# Emotion-to-preference mapping: what the user needs given their emotional state
# Each emotion maps to preferences for each contextual_attr dimension
_EMOTION_PREFERENCES: dict[str, dict[str, dict[str, float]]] = {
    "anxious": {
        "atmosphere": {"quiet": 0.9, "cozy": 0.8, "lively": 0.2, "vibrant": 0.1, "serene": 0.95},
        "crowd_level": {"sparse": 0.9, "moderate": 0.4, "busy": 0.2, "crowded": 0.1},
        "setting": {"nature": 0.9, "indoor": 0.7, "outdoor": 0.6, "urban": 0.3},
        "noise_level": {"silent": 0.9, "low": 0.8, "moderate": 0.4, "loud": 0.1},
    },
    "restless": {
        "atmosphere": {"vibrant": 0.8, "lively": 0.7, "quiet": 0.3, "cozy": 0.4},
        "crowd_level": {"moderate": 0.7, "busy": 0.6, "sparse": 0.3, "crowded": 0.5},
        "setting": {"outdoor": 0.9, "urban": 0.7, "nature": 0.6, "indoor": 0.3},
        "noise_level": {"moderate": 0.7, "loud": 0.5, "low": 0.4, "silent": 0.2},
    },
    "lonely": {
        "atmosphere": {"cozy": 0.8, "lively": 0.6, "quiet": 0.5, "warm": 0.9},
        "crowd_level": {"moderate": 0.7, "sparse": 0.4, "busy": 0.6, "crowded": 0.3},
        "setting": {"indoor": 0.7, "cafe": 0.8, "outdoor": 0.5, "nature": 0.4},
        "noise_level": {"low": 0.6, "moderate": 0.7, "silent": 0.3, "loud": 0.4},
    },
    "bored": {
        "atmosphere": {"vibrant": 0.9, "lively": 0.8, "quiet": 0.3, "cozy": 0.4},
        "crowd_level": {"busy": 0.7, "moderate": 0.6, "sparse": 0.3, "crowded": 0.5},
        "setting": {"outdoor": 0.8, "urban": 0.7, "nature": 0.6, "indoor": 0.4},
        "noise_level": {"moderate": 0.7, "loud": 0.6, "low": 0.4, "silent": 0.2},
    },
    "sad": {
        "atmosphere": {"quiet": 0.7, "cozy": 0.8, "serene": 0.7, "lively": 0.3},
        "crowd_level": {"sparse": 0.7, "moderate": 0.5, "busy": 0.3, "crowded": 0.2},
        "setting": {"nature": 0.8, "indoor": 0.6, "outdoor": 0.5, "urban": 0.3},
        "noise_level": {"silent": 0.7, "low": 0.8, "moderate": 0.4, "loud": 0.2},
    },
    "tired": {
        "atmosphere": {"quiet": 0.9, "cozy": 0.9, "serene": 0.8, "lively": 0.1},
        "crowd_level": {"sparse": 0.9, "moderate": 0.3, "busy": 0.1, "crowded": 0.1},
        "setting": {"indoor": 0.8, "nature": 0.7, "outdoor": 0.3, "urban": 0.2},
        "noise_level": {"silent": 0.9, "low": 0.8, "moderate": 0.3, "loud": 0.1},
    },
    "happy": {
        "atmosphere": {"lively": 0.8, "vibrant": 0.7, "cozy": 0.6, "quiet": 0.4},
        "crowd_level": {"moderate": 0.7, "busy": 0.6, "sparse": 0.4, "crowded": 0.5},
        "setting": {"outdoor": 0.7, "urban": 0.6, "nature": 0.7, "indoor": 0.5},
        "noise_level": {"moderate": 0.7, "low": 0.5, "loud": 0.5, "silent": 0.3},
    },
    "stressed": {
        "atmosphere": {"quiet": 0.9, "serene": 0.9, "cozy": 0.7, "lively": 0.2},
        "crowd_level": {"sparse": 0.8, "moderate": 0.4, "busy": 0.2, "crowded": 0.1},
        "setting": {"nature": 0.9, "indoor": 0.6, "outdoor": 0.5, "urban": 0.2},
        "noise_level": {"silent": 0.9, "low": 0.8, "moderate": 0.3, "loud": 0.1},
    },
}

# Default preference for unknown emotions — neutral
_DEFAULT_PREFERENCES = {
    "atmosphere": {"quiet": 0.5, "cozy": 0.5, "lively": 0.5, "vibrant": 0.5, "serene": 0.5},
    "crowd_level": {"sparse": 0.5, "moderate": 0.6, "busy": 0.5, "crowded": 0.4},
    "setting": {"nature": 0.6, "indoor": 0.5, "outdoor": 0.6, "urban": 0.5},
    "noise_level": {"silent": 0.5, "low": 0.6, "moderate": 0.5, "loud": 0.4},
}

# Per-dimension weights for computing overall fit
_DIMENSION_WEIGHTS = {
    "atmosphere": 0.35,
    "crowd_level": 0.25,
    "setting": 0.25,
    "noise_level": 0.15,
}


@dataclass
class EmotionTagFitResult:
    """Result of emotion-to-place tag fit computation."""

    fit_score: float  # 0.0-1.0
    dimension_scores: dict[str, float]
    emotion_used: str
    contextual_attrs_used: dict[str, str]


class EmotionTagScorer:
    """Computes alignment between user emotion and place contextual attributes.

    Maps emotion to need preferences, then scores each contextual_attr
    dimension against those preferences. Returns a weighted average.
    """

    def compute_fit(
        self,
        contextual_attrs: dict[str, str] | None,
        emotion: str,
        need_vector: dict[str, float] | None = None,
    ) -> EmotionTagFitResult:
        """Compute emotion tag fit score.

        Args:
            contextual_attrs: Place's contextual attributes (atmosphere, crowd_level, etc.)
            emotion: User's primary emotion label
            need_vector: Optional need vector from emotion space (unused for now, reserved)

        Returns:
            EmotionTagFitResult with fit_score and per-dimension breakdown
        """
        if not contextual_attrs:
            return EmotionTagFitResult(
                fit_score=0.5,
                dimension_scores={},
                emotion_used=emotion,
                contextual_attrs_used={},
            )

        preferences = _EMOTION_PREFERENCES.get(emotion, _DEFAULT_PREFERENCES)

        dimension_scores: dict[str, float] = {}
        for dimension, weight in _DIMENSION_WEIGHTS.items():
            place_value = contextual_attrs.get(dimension)
            if place_value is None:
                dimension_scores[dimension] = 0.5  # neutral default
                continue

            dim_prefs = preferences.get(dimension, {})
            score = dim_prefs.get(place_value, 0.5)  # unknown value → neutral
            dimension_scores[dimension] = score

        # Weighted average
        total = sum(
            dimension_scores.get(dim, 0.5) * weight
            for dim, weight in _DIMENSION_WEIGHTS.items()
        )

        return EmotionTagFitResult(
            fit_score=round(min(1.0, max(0.0, total)), 4),
            dimension_scores={k: round(v, 4) for k, v in dimension_scores.items()},
            emotion_used=emotion,
            contextual_attrs_used=contextual_attrs,
        )
