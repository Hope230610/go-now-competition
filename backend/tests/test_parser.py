"""Unit tests for app/ai/parser.py — pure functions, no mocks needed."""

import json
import pytest

from app.ai.parser import (
    _extract_json,
    _validate_keys,
    parse_emotion_analysis,
    parse_recommendation,
    parse_motivation_message,
)
from app.core.exceptions import AISchemaError


# ---------------------------------------------------------------------------
# _extract_json
# ---------------------------------------------------------------------------

def test_extract_json_plain():
    assert _extract_json('{"a": 1}') == {"a": 1}


def test_extract_json_markdown_block():
    assert _extract_json('```json\n{"a": 1}\n```') == {"a": 1}


def test_extract_json_markdown_block_no_label():
    assert _extract_json('```\n{"a": 1}\n```') == {"a": 1}


def test_extract_json_with_surrounding_text():
    text = 'Here is the result:\n```json\n{"a": 1}\n```\nDone.'
    assert _extract_json(text) == {"a": 1}


def test_extract_json_invalid():
    with pytest.raises(AISchemaError):
        _extract_json("not json at all")


def test_extract_json_empty_string():
    with pytest.raises(AISchemaError):
        _extract_json("")


# ---------------------------------------------------------------------------
# _validate_keys
# ---------------------------------------------------------------------------

def test_validate_keys_all_present():
    _validate_keys({"a": 1, "b": 2}, ["a", "b"], "ctx")


def test_validate_keys_missing():
    with pytest.raises(AISchemaError, match="b"):
        _validate_keys({"a": 1}, ["a", "b"], "ctx")


# ---------------------------------------------------------------------------
# parse_emotion_analysis
# ---------------------------------------------------------------------------

def test_parse_emotion_analysis_valid():
    raw = json.dumps({
        "primary_emotion": "tired",
        "primary_emotion_label": "疲惫",
        "secondary_emotion": "lonely",
        "secondary_emotion_label": "孤独",
        "intensity": 0.7,
        "valence": -0.3,
        "arousal": 0.2,
        "confidence": 0.85,
        "potential_needs": {"items": ["rest"]},
    })
    result = parse_emotion_analysis(raw)
    assert result["primary_emotion"] == "tired"
    assert result["primary_emotion_label"] == "疲惫"
    assert result["secondary_emotion"] == "lonely"
    assert result["intensity"] == 0.7
    assert result["valence"] == -0.3
    assert result["arousal"] == 0.2
    assert result["confidence"] == 0.85
    assert result["potential_needs"] == {"items": ["rest"]}


def test_parse_emotion_analysis_missing_keys():
    raw = json.dumps({"primary_emotion": "tired"})
    with pytest.raises(AISchemaError, match="primary_emotion_label"):
        parse_emotion_analysis(raw)


def test_parse_emotion_analysis_optional_fields_missing():
    raw = json.dumps({
        "primary_emotion": "tired",
        "primary_emotion_label": "疲惫",
        "intensity": 0.5,
        "confidence": 0.8,
    })
    result = parse_emotion_analysis(raw)
    assert result["secondary_emotion"] is None
    assert result["secondary_emotion_label"] is None
    assert result["valence"] is None
    assert result["arousal"] is None
    assert result["potential_needs"] is None


def test_parse_emotion_analysis_intensity_coercion():
    raw = json.dumps({
        "primary_emotion": "tired",
        "primary_emotion_label": "疲惫",
        "intensity": "0.7",
        "confidence": 0.8,
    })
    result = parse_emotion_analysis(raw)
    assert result["intensity"] == 0.7
    assert isinstance(result["intensity"], float)


# ---------------------------------------------------------------------------
# parse_recommendation
# ---------------------------------------------------------------------------

def test_parse_recommendation_valid():
    raw = json.dumps({
        "strategy_used": "emotional_comfort",
        "items": [
            {
                "place_name": "咖啡馆",
                "place_type": "cafe",
                "reason": "放松",
                "emotion_match_score": 0.8,
                "scenario_fit_score": 0.9,
                "confidence": 0.85,
            }
        ],
        "motivation_message": "出去走走吧",
        "style": "gentle",
    })
    result = parse_recommendation(raw)
    assert result["strategy_used"] == "emotional_comfort"
    assert len(result["items"]) == 1
    assert result["items"][0]["ranking_position"] == 1
    assert result["items"][0]["place_name"] == "咖啡馆"
    assert result["motivation_message"] == "出去走走吧"
    assert result["style"] == "gentle"


def test_parse_recommendation_empty_items():
    raw = json.dumps({
        "strategy_used": "emotional_comfort",
        "items": [],
        "motivation_message": "msg",
    })
    with pytest.raises(AISchemaError, match="at least one"):
        parse_recommendation(raw)


def test_parse_recommendation_not_list():
    raw = json.dumps({
        "strategy_used": "emotional_comfort",
        "items": "something",
        "motivation_message": "msg",
    })
    with pytest.raises(AISchemaError, match="at least one"):
        parse_recommendation(raw)


def test_parse_recommendation_missing_item_keys():
    raw = json.dumps({
        "strategy_used": "emotional_comfort",
        "items": [{"place_name": "cafe"}],
        "motivation_message": "msg",
    })
    with pytest.raises(AISchemaError, match="reason"):
        parse_recommendation(raw)


def test_parse_recommendation_item_defaults():
    raw = json.dumps({
        "strategy_used": "emotional_comfort",
        "items": [
            {
                "reason": "放松",
                "emotion_match_score": 0.8,
                "scenario_fit_score": 0.9,
                "confidence": 0.85,
            }
        ],
        "motivation_message": "msg",
    })
    result = parse_recommendation(raw)
    assert result["items"][0]["place_name"] == "Place 1"
    assert result["items"][0]["place_type"] == "unknown"


def test_parse_recommendation_optional_style():
    raw = json.dumps({
        "strategy_used": "emotional_comfort",
        "items": [
            {
                "reason": "放松",
                "emotion_match_score": 0.8,
                "scenario_fit_score": 0.9,
                "confidence": 0.85,
            }
        ],
        "motivation_message": "msg",
    })
    result = parse_recommendation(raw)
    assert result["style"] == "gentle"


# ---------------------------------------------------------------------------
# parse_motivation_message
# ---------------------------------------------------------------------------

def test_parse_motivation_message_valid():
    raw = json.dumps({"message": "出去走走吧", "style": "gentle"})
    result = parse_motivation_message(raw)
    assert result["message_text"] == "出去走走吧"
    assert result["style"] == "gentle"


def test_parse_motivation_message_missing_message():
    raw = json.dumps({"style": "gentle"})
    with pytest.raises(AISchemaError, match="message"):
        parse_motivation_message(raw)


def test_parse_motivation_message_default_style():
    raw = json.dumps({"message": "出去走走吧"})
    result = parse_motivation_message(raw)
    assert result["style"] == "gentle"
