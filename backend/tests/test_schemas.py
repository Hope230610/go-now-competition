"""Unit tests for app/schemas/session.py — Pydantic validation edge cases."""

import pytest
from pydantic import ValidationError

from app.schemas.session import (
    AnalyzeRequest,
    EmotionAnalysisResponse,
    ScenarioResponse,
    RecommendationItemResponse,
    AnalyzeResponse,
)


# ---------------------------------------------------------------------------
# AnalyzeRequest
# ---------------------------------------------------------------------------

def test_analyze_request_valid():
    r = AnalyzeRequest(text="hello")
    assert r.text == "hello"


def test_analyze_request_empty_string():
    with pytest.raises(ValidationError):
        AnalyzeRequest(text="")


def test_analyze_request_whitespace_only():
    r = AnalyzeRequest(text="   ")
    assert r.text == "   "


def test_analyze_request_too_long():
    with pytest.raises(ValidationError):
        AnalyzeRequest(text="a" * 2001)


def test_analyze_request_at_max_length():
    r = AnalyzeRequest(text="a" * 2000)
    assert len(r.text) == 2000


# ---------------------------------------------------------------------------
# AnalyzeRequest — Location fields (D7: request-scoped)
# ---------------------------------------------------------------------------

def test_analyze_request_with_location():
    r = AnalyzeRequest(text="好累", user_lat=31.23, user_lng=121.47, user_city="上海")
    assert r.user_lat == 31.23
    assert r.user_lng == 121.47
    assert r.user_city == "上海"


def test_analyze_request_location_defaults_to_none():
    r = AnalyzeRequest(text="好累")
    assert r.user_lat is None
    assert r.user_lng is None
    assert r.user_city is None


def test_analyze_request_lat_out_of_range():
    with pytest.raises(ValidationError):
        AnalyzeRequest(text="hi", user_lat=91.0)
    with pytest.raises(ValidationError):
        AnalyzeRequest(text="hi", user_lat=-91.0)


def test_analyze_request_lng_out_of_range():
    with pytest.raises(ValidationError):
        AnalyzeRequest(text="hi", user_lng=181.0)
    with pytest.raises(ValidationError):
        AnalyzeRequest(text="hi", user_lng=-181.0)


def test_analyze_request_lat_lng_boundary():
    r = AnalyzeRequest(text="hi", user_lat=90.0, user_lng=180.0)
    assert r.user_lat == 90.0
    assert r.user_lng == 180.0


def test_analyze_request_city_too_long():
    with pytest.raises(ValidationError):
        AnalyzeRequest(text="hi", user_city="a" * 81)


# ---------------------------------------------------------------------------
# EmotionAnalysisResponse
# ---------------------------------------------------------------------------

def _make_emotion(**overrides):
    defaults = {
        "primary_emotion": "tired",
        "intensity": 7,
        "confidence": 0.85,
    }
    defaults.update(overrides)
    return defaults


def test_emotion_analysis_response_valid():
    r = EmotionAnalysisResponse(**_make_emotion())
    assert r.primary_emotion == "tired"


def test_emotion_analysis_response_optional_none():
    r = EmotionAnalysisResponse(**_make_emotion())
    assert r.secondary_emotion is None
    assert r.raw_labels_matched == []


def test_emotion_analysis_response_intensity_boundary_min():
    r = EmotionAnalysisResponse(**_make_emotion(intensity=1))
    assert r.intensity == 1


def test_emotion_analysis_response_intensity_boundary_max():
    r = EmotionAnalysisResponse(**_make_emotion(intensity=10))
    assert r.intensity == 10


def test_emotion_analysis_response_intensity_out_of_range():
    with pytest.raises(ValidationError):
        EmotionAnalysisResponse(**_make_emotion(intensity=11))


def test_emotion_analysis_response_confidence_boundary():
    r1 = EmotionAnalysisResponse(**_make_emotion(confidence=0.0))
    r2 = EmotionAnalysisResponse(**_make_emotion(confidence=1.0))
    assert r1.confidence == 0.0
    assert r2.confidence == 1.0



# ---------------------------------------------------------------------------
# ScenarioResponse
# ---------------------------------------------------------------------------

def test_scenario_response_valid():
    r = ScenarioResponse(
        scenario_type="tired_evening",
        strategy="emotional_comfort",
        time_context="evening",
        confidence=0.8,
    )
    assert r.scenario_type == "tired_evening"


# ---------------------------------------------------------------------------
# RecommendationItemResponse
# ---------------------------------------------------------------------------

def test_recommendation_item_response_valid():
    r = RecommendationItemResponse(
        title="去公园散步",
        description="在附近公园散步放松",
        reason="放松",
        location_name="中央公园",
        activity_type="walking",
        estimated_time="30min",
        motivation_message="出去走走吧",
        emotion_match_score=0.8,
        scenario_fit_score=0.9,
    )
    assert r.title == "去公园散步"
    assert r.reason == "放松"


# ---------------------------------------------------------------------------
# AnalyzeResponse (full structure)
# ---------------------------------------------------------------------------

def test_analyze_response_valid():
    r = AnalyzeResponse(
        session_id="uuid-123",
        emotion_analysis=EmotionAnalysisResponse(
            primary_emotion="tired",
            intensity=7,
            confidence=0.85,
        ),
        scenario_reasoning=ScenarioResponse(
            scenario_type="tired_evening",
            strategy="emotional_comfort",
            time_context="evening",
            confidence=0.8,
        ),
        recommendations=[
            RecommendationItemResponse(
                title="去公园散步",
                description="在附近公园散步放松",
                reason="放松",
                location_name="中央公园",
                activity_type="walking",
                estimated_time="30min",
                motivation_message="出去走走吧",
                emotion_match_score=0.8,
                scenario_fit_score=0.9,
            )
        ],
        motivation_message="出去走走吧",
    )
    assert r.session_id == "uuid-123"
    assert r.motivation_message == "出去走走吧"
