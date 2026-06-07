"""Visual-emotion consistency: validate that visual output matches emotional state."""

import pytest
from app.services.emotion_visual_mapper import map_emotion_to_visual


def _visual(primary_emotion, valence, arousal, intensity, scenario_type, place_type):
    return map_emotion_to_visual(
        primary_emotion=primary_emotion, valence=valence, arousal=arousal,
        intensity=intensity, scenario_type=scenario_type, place_type=place_type,
    )


@pytest.mark.visual
class TestVisualEmotionConsistency:
    """Visual parameters must be consistent with emotional states."""

    def test_negative_valence_warm_color_temperature(self):
        """Negative valence (sadness) should produce warm color temperature (compensation model)."""
        config = _visual("sadness", -0.6, 0.3, 0.7, "quiet", "cafe")
        assert config.color_temperature >= 0.5, (
            f"Sadness should have warm color temperature (compensation), got {config.color_temperature}"
        )

    def test_positive_valence_cool_color_temperature(self):
        """Positive valence (excitement) should produce cool color temperature (compensation model)."""
        config = _visual("excitement", 0.8, 0.8, 0.7, "active", "sports")
        assert config.color_temperature < 0.5, (
            f"Excitement should have cool color temperature (compensation), got {config.color_temperature}"
        )

    def test_low_arousal_high_blur(self):
        """Low arousal (fatigue) should increase blur radius."""
        config = _visual("fatigue", -0.3, 0.1, 0.8, "rest", "cafe")
        assert config.blur_radius > 0, "Low arousal should have some blur"

    def test_high_arousal_low_blur(self):
        """High arousal (excitement) should have low blur radius."""
        config = _visual("excitement", 0.8, 0.9, 0.7, "active", "sports")
        assert config.blur_radius <= 2.0, "High arousal should have low blur"

    def test_anxiety_sparse_spatial(self):
        """Anxiety (high arousal, negative valence) should have lower saturation."""
        config = _visual("anxiety", -0.5, 0.7, 0.75, "calming", "park")
        assert config.saturation <= 1.1, (
            f"Anxiety should have relatively muted saturation, got {config.saturation}"
        )

    def test_overlay_colors_are_valid_hex(self):
        """All overlay colors must be valid hex strings."""
        config = _visual("sadness", -0.6, 0.3, 0.7, "quiet", "cafe")
        for color in config.overlay_colors:
            assert color.startswith("#"), f"Color '{color}' should start with #"
            assert len(color) == 7, f"Color '{color}' should be 7-char hex"

    def test_gradient_fallback_available(self):
        """All configs should have a gradient fallback flag."""
        for emotion in ["sadness", "anxiety", "excitement", "fatigue"]:
            config = _visual(emotion, 0, 0.5, 0.5, "neutral", "park")
            assert isinstance(config.use_gradient_fallback, bool)
