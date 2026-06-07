"""Fixtures for EmotionSpacePortal visual regression tests."""

import pytest
from app.services.emotion_visual_mapper import map_emotion_to_visual
from app.schemas.visual_config import VisualConfig


@pytest.fixture
def visual_config_factory():
    """Factory fixture that creates VisualConfig instances from emotion parameters.

    Usage:
        config = visual_config_factory("sadness", -0.6, 0.3, 0.7, "quiet", "cafe")
    """

    def _create(
        primary_emotion: str,
        valence: float,
        arousal: float,
        intensity: float,
        scenario_type: str,
        place_type: str,
    ) -> VisualConfig:
        return map_emotion_to_visual(
            primary_emotion, valence, arousal, intensity, scenario_type, place_type
        )

    return _create


@pytest.fixture
def emotion_visual_samples(visual_config_factory) -> dict[str, VisualConfig]:
    """Pre-built VisualConfig samples for each primary emotion.

    Returns a dict keyed by emotion name.
    """
    emotions = {
        "sadness": ("sadness", -0.6, 0.3, 0.7, "quiet", "cafe"),
        "anxiety": ("anxiety", -0.5, 0.7, 0.75, "calming", "park"),
        "fatigue": ("fatigue", -0.3, 0.2, 0.8, "rest", "cafe"),
        "excitement": ("excitement", 0.8, 0.8, 0.7, "active", "sports"),
        "loneliness": ("loneliness", -0.5, 0.25, 0.65, "social", "cafe"),
        "boredom": ("boredom", -0.1, 0.3, 0.5, "explore", "park"),
        "stress": ("stress", -0.6, 0.65, 0.75, "calming", "park"),
        "happiness": ("happiness", 0.9, 0.7, 0.8, "active", "park"),
    }
    return {name: visual_config_factory(*params) for name, params in emotions.items()}
