"""AI contract tests — verify normalize layer stability when LLM output varies."""

import pytest
from app.ai.normalize import (
    normalize_emotion_analysis,
    normalize_recommendation,
    normalize_motivation_message,
    SCHEMA_VERSION,
)


# ---------------------------------------------------------------------------
# Emotion Analysis normalize
# ---------------------------------------------------------------------------

class TestEmotionAnalysisNormalize:
    def test_minimal_valid_input(self):
        data = {
            "primary_emotion": "tired",
            "primary_emotion_label": "疲惫",
            "intensity": 0.7,
            "confidence": 0.85,
        }
        result = normalize_emotion_analysis(data)
        assert result["primary_emotion"] == "tired"
        assert result["_schema_version"] == SCHEMA_VERSION

    def test_missing_optional_fields(self):
        data = {"primary_emotion": "sad", "primary_emotion_label": "难过"}
        result = normalize_emotion_analysis(data)
        assert result["secondary_emotion"] is None
        assert result["valence"] is None
        assert result["arousal"] is None
        assert result["_schema_version"] == SCHEMA_VERSION

    def test_clamps_intensity_above_one(self):
        data = {
            "primary_emotion": "angry",
            "primary_emotion_label": "愤怒",
            "intensity": 1.5,
            "confidence": 0.9,
        }
        result = normalize_emotion_analysis(data)
        assert result["intensity"] == 1.0

    def test_clamps_intensity_below_zero(self):
        data = {
            "primary_emotion": "calm",
            "primary_emotion_label": "平静",
            "intensity": -0.5,
            "confidence": 0.9,
        }
        result = normalize_emotion_analysis(data)
        assert result["intensity"] == 0.0

    def test_none_intensity_gets_default(self):
        data = {"primary_emotion": "x", "primary_emotion_label": "x"}
        result = normalize_emotion_analysis(data)
        assert result["intensity"] == 0.5

    def test_string_intensity_coerced(self):
        data = {
            "primary_emotion": "happy",
            "primary_emotion_label": "开心",
            "intensity": "0.8",
            "confidence": "0.9",
        }
        result = normalize_emotion_analysis(data)
        assert result["intensity"] == 0.8
        assert result["confidence"] == 0.9

    def test_empty_data(self):
        result = normalize_emotion_analysis({})
        assert result["primary_emotion"] == "neutral"
        assert result["_schema_version"] == SCHEMA_VERSION


# ---------------------------------------------------------------------------
# Recommendation normalize
# ---------------------------------------------------------------------------

class TestRecommendationNormalize:
    def test_minimal_valid_input(self):
        data = {
            "strategy_used": "emotional_comfort",
            "items": [{
                "reason": "relax",
                "emotion_match_score": 0.8,
                "scenario_fit_score": 0.9,
                "confidence": 0.85,
            }],
            "motivation_message": "go out",
        }
        result = normalize_recommendation(data)
        assert result["strategy_used"] == "emotional_comfort"
        assert len(result["items"]) == 1
        assert result["_schema_version"] == SCHEMA_VERSION

    def test_empty_items_list(self):
        result = normalize_recommendation({"items": [], "strategy_used": "x"})
        assert result["items"] == []

    def test_missing_items_defaults(self):
        result = normalize_recommendation({})
        assert result["items"] == []
        assert result["strategy_used"] == "general"

    def test_string_item_normalized(self):
        data = {"items": ["just a string"], "strategy_used": "test"}
        result = normalize_recommendation(data)
        assert len(result["items"]) == 1
        assert result["items"][0]["reason"] == "just a string"

    def test_item_with_missing_fields(self):
        data = {"items": [{}], "strategy_used": "test"}
        result = normalize_recommendation(data)
        assert result["items"][0]["place_name"] == "Place 1"
        assert result["items"][0]["place_type"] == "unknown"

    def test_non_list_items_normalized(self):
        data = {"items": "not a list", "strategy_used": "test"}
        result = normalize_recommendation(data)
        assert result["items"] == []


# ---------------------------------------------------------------------------
# Motivation message normalize
# ---------------------------------------------------------------------------

class TestMotivationMessageNormalize:
    def test_minimal_valid_input(self):
        data = {"message_text": "出去走走吧", "style": "gentle"}
        result = normalize_motivation_message(data)
        assert result["message_text"] == "出去走走吧"
        assert result["_schema_version"] == SCHEMA_VERSION

    def test_uses_message_fallback(self):
        data = {"message": "别闷在家里了"}
        result = normalize_motivation_message(data)
        assert result["message_text"] == "别闷在家里了"

    def test_empty_data(self):
        result = normalize_motivation_message({})
        assert result["message_text"] == ""
        assert result["style"] == "gentle"


# ---------------------------------------------------------------------------
# Schema version consistency
# ---------------------------------------------------------------------------

def test_all_normalizers_output_schema_version():
    assert normalize_emotion_analysis({})["_schema_version"] == "v1"
    assert normalize_recommendation({})["_schema_version"] == "v1"
    assert normalize_motivation_message({})["_schema_version"] == "v1"
