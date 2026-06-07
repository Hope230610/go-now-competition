"""Perceptual distinguishability: different emotions must be visually distinguishable."""

import pytest
from app.services.emotion_visual_mapper import map_emotion_to_visual
from app.schemas.visual_config import VisualConfig


def _visual(primary_emotion, valence, arousal, intensity, scenario_type, place_type):
    return map_emotion_to_visual(
        primary_emotion=primary_emotion, valence=valence, arousal=arousal,
        intensity=intensity, scenario_type=scenario_type, place_type=place_type,
    )


def _visual_distance(c1: VisualConfig, c2: VisualConfig) -> float:
    """Compute normalized distance between two VisualConfigs."""
    d1 = c1.model_dump()
    d2 = c2.model_dump()
    numeric_keys = [
        "filter_intensity", "color_temperature", "saturation", "blur_radius",
        "brightness", "contrast", "overlay_opacity", "grain_intensity",
    ]
    total = 0.0
    for key in numeric_keys:
        v1, v2 = float(d1[key]), float(d2[key])
        r = max(abs(v1), abs(v2), 0.01)
        total += ((v1 - v2) / r) ** 2
    return total ** 0.5


@pytest.mark.visual
class TestPerceptualDistinguishability:
    """Different emotional states must produce perceptually different visuals."""

    DISTANT_PAIRS = [
        ("sadness", -0.6, 0.3, 0.7, "excitement", 0.8, 0.8, 0.7),
        ("anxiety", -0.5, 0.7, 0.75, "happiness", 0.9, 0.7, 0.8),
        ("fatigue", -0.3, 0.2, 0.8, "excitement", 0.8, 0.8, 0.7),
    ]

    @pytest.mark.parametrize("e1,v1,a1,i1,e2,v2,a2,i2", DISTANT_PAIRS)
    def test_distant_emotions_are_distinguishable(self, e1, v1, a1, i1, e2, v2, a2, i2):
        """Opposite emotions must have significant visual distance."""
        c1 = _visual(e1, v1, a1, i1, "neutral", "park")
        c2 = _visual(e2, v2, a2, i2, "neutral", "park")
        distance = _visual_distance(c1, c2)
        assert distance > 0.5, (
            f"{e1} and {e2} too similar visually (distance={distance:.3f})"
        )

    def test_same_emotion_same_state_identical(self):
        """Same emotion with same parameters must be identical."""
        c1 = _visual("sadness", -0.6, 0.3, 0.7, "quiet", "cafe")
        c2 = _visual("sadness", -0.6, 0.3, 0.7, "quiet", "cafe")
        assert c1.model_dump() == c2.model_dump()

    def test_intensity_gradient_is_monotonic(self):
        """Visual parameters should change monotonically with intensity."""
        configs = []
        for intensity in [0.2, 0.4, 0.6, 0.8]:
            configs.append(_visual("sadness", -0.6, 0.3, intensity, "quiet", "cafe"))

        filters = [c.filter_intensity for c in configs]
        for i in range(len(filters) - 1):
            assert filters[i] <= filters[i + 1], (
                f"filter_intensity not monotonic: {filters}"
            )
