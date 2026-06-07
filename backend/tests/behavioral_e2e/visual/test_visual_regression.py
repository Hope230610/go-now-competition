"""Visual regression: validate VisualConfig outputs are deterministic and stable."""

import pytest
from app.services.emotion_visual_mapper import map_emotion_to_visual
from app.schemas.visual_config import VisualConfig


def _visual(primary_emotion, valence, arousal, intensity, scenario_type, place_type):
    return map_emotion_to_visual(
        primary_emotion=primary_emotion, valence=valence, arousal=arousal,
        intensity=intensity, scenario_type=scenario_type, place_type=place_type,
    )


@pytest.mark.visual
class TestVisualRegression:
    """VisualConfig snapshots for each primary emotion."""

    EMOTION_PARAMS = [
        ("sadness", -0.6, 0.3, 0.7, "quiet", "cafe"),
        ("anxiety", -0.5, 0.7, 0.75, "calming", "park"),
        ("fatigue", -0.3, 0.2, 0.8, "rest", "cafe"),
        ("excitement", 0.8, 0.8, 0.7, "active", "sports"),
        ("loneliness", -0.5, 0.25, 0.65, "social", "cafe"),
        ("boredom", -0.1, 0.3, 0.5, "explore", "park"),
        ("stress", -0.6, 0.65, 0.75, "calming", "park"),
        ("happiness", 0.9, 0.7, 0.8, "active", "park"),
    ]

    @pytest.mark.parametrize("emotion,valence,arousal,intensity,scenario,place", EMOTION_PARAMS)
    def test_visual_config_deterministic(self, emotion, valence, arousal, intensity, scenario, place):
        """Same inputs must always produce the same VisualConfig."""
        config1 = _visual(emotion, valence, arousal, intensity, scenario, place)
        config2 = _visual(emotion, valence, arousal, intensity, scenario, place)
        assert config1.model_dump() == config2.model_dump()

    @pytest.mark.parametrize("emotion,valence,arousal,intensity,scenario,place", EMOTION_PARAMS)
    def test_visual_config_valid_ranges(self, emotion, valence, arousal, intensity, scenario, place):
        """All VisualConfig fields must be within valid ranges."""
        config = _visual(emotion, valence, arousal, intensity, scenario, place)
        assert 0 <= config.filter_intensity <= 0.6
        assert 0 <= config.color_temperature <= 1.0
        assert 0.6 <= config.saturation <= 1.2
        assert 0 <= config.blur_radius <= 4
        assert 0.8 <= config.brightness <= 1.2
        assert 0.8 <= config.contrast <= 1.1
        assert 0.1 <= config.overlay_opacity <= 0.5
        assert 0 <= config.grain_intensity <= 0.3
        assert 2 <= len(config.overlay_colors) <= 3

    def test_different_emotions_produce_different_configs(self):
        """Sadness and excitement must produce visually distinct configs."""
        sad = _visual("sadness", -0.6, 0.3, 0.7, "quiet", "cafe")
        excited = _visual("excitement", 0.8, 0.8, 0.7, "active", "sports")
        assert sad.model_dump() != excited.model_dump()

    def test_high_intensity_increases_filter(self):
        """Higher intensity should increase filter_intensity."""
        low = _visual("sadness", -0.6, 0.3, 0.3, "quiet", "cafe")
        high = _visual("sadness", -0.6, 0.3, 0.9, "quiet", "cafe")
        assert high.filter_intensity >= low.filter_intensity
