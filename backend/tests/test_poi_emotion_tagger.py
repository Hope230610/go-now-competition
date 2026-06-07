"""Tests for POI Emotion Tagger."""

from app.services.poi_emotion_tagger import (
    POIEmotionTagger,
    EMOTION_TAGS,
    _validate_output,
    _build_prompt,
)


class TestEmotionTags:
    """Test tag constants."""

    def test_eight_tags(self):
        assert len(EMOTION_TAGS) == 8

    def test_expected_tags(self):
        expected = {"quiet", "social", "recovery", "exploration",
                    "creative", "nature", "foodie", "romantic"}
        assert set(EMOTION_TAGS) == expected


class TestValidateOutput:
    """Test output validation and clamping."""

    def test_valid_output(self):
        raw = {"quiet": 0.9, "social": 0.2, "recovery": 0.8,
               "exploration": 0.3, "creative": 0.4, "nature": 0.1,
               "foodie": 0.3, "romantic": 0.1}
        result = _validate_output(raw)
        assert result["quiet"] == 0.9
        assert result["social"] == 0.2

    def test_clamp_high(self):
        raw = {"quiet": 1.5}
        result = _validate_output(raw)
        assert result["quiet"] == 1.0

    def test_clamp_low(self):
        raw = {"quiet": -0.3}
        result = _validate_output(raw)
        assert result["quiet"] == 0.0

    def test_missing_tags_default(self):
        raw = {"quiet": 0.9}
        result = _validate_output(raw)
        assert result["social"] == 0.5  # default

    def test_invalid_value(self):
        raw = {"quiet": "not_a_number"}
        result = _validate_output(raw)
        assert result["quiet"] == 0.5  # fallback


class TestBuildPrompt:
    """Test prompt construction."""

    def test_basic_prompt(self):
        prompt = _build_prompt("咖啡厅", ["安静", "有插座"], 4.5, "$$", "温馨安静")
        assert "咖啡厅" in prompt
        assert "安静" in prompt
        assert "4.5" in prompt
        assert "$$" in prompt
        assert "温馨安静" in prompt

    def test_none_values(self):
        prompt = _build_prompt("公园", [], None, None, None)
        assert "未知" in prompt
        assert "无" in prompt
