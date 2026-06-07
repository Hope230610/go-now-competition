"""Unit tests for app/ai/client.py — Gemini client (provider-based architecture)."""

import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.ai.client import GeminiClient
from app.core.exceptions import AIAnalysisError, AIRecommendationError, AISchemaError


# ---------------------------------------------------------------------------
# GeminiClient init
# ---------------------------------------------------------------------------

def _make_mock_settings(**overrides):
    defaults = dict(
        AI_PROVIDER="gemini",
        AI_MODEL="",
        GEMINI_MODEL="gemini-pro",
        GEMINI_API_KEY="test-key",
        AI_API_KEY="",
        AI_API_BASE_URL="",
        AI_TIMEOUT_SECONDS=30.0,
        AI_MAX_RETRIES=3,
        AI_RETRY_MIN_WAIT=1,
        AI_RETRY_MAX_WAIT=10,
    )
    defaults.update(overrides)
    return MagicMock(**defaults)


@patch("google.generativeai.GenerativeModel")
@patch("google.generativeai.configure")
@patch("app.ai.client.get_settings")
def test_gemini_client_init(mock_settings, mock_configure, mock_gen_model):
    mock_settings.return_value = _make_mock_settings(
        GEMINI_API_KEY="test-key", GEMINI_MODEL="gemini-pro",
    )
    client = GeminiClient()
    mock_configure.assert_called_once_with(api_key="test-key")
    mock_gen_model.assert_called_once_with("gemini-pro")
    assert client.model_name == "gemini-pro"


# ---------------------------------------------------------------------------
# analyze_emotion_from_prompt
# ---------------------------------------------------------------------------

MOCK_EMOTION_RESPONSE_JSON = json.dumps({
    "primary_emotion": "tired",
    "primary_emotion_label": "疲惫",
    "intensity": 0.7,
    "confidence": 0.85,
})


@patch("google.generativeai.GenerativeModel")
@patch("google.generativeai.configure")
@patch("app.ai.client.get_settings")
async def test_analyze_emotion_success(mock_settings, mock_configure, mock_gen_model):
    mock_settings.return_value = _make_mock_settings()
    client = GeminiClient()
    # Mock _generate to return pre-parsed JSON text
    client._generate = AsyncMock(return_value=MOCK_EMOTION_RESPONSE_JSON)

    result = await client.analyze_emotion_from_prompt("今天有点累")

    assert result["primary_emotion"] == "tired"
    assert "latency_ms" in result
    assert "model_version" in result


@patch("google.generativeai.GenerativeModel")
@patch("google.generativeai.configure")
@patch("app.ai.client.get_settings")
async def test_analyze_emotion_ai_analysis_error(mock_settings, mock_configure, mock_gen_model):
    mock_settings.return_value = _make_mock_settings()
    client = GeminiClient()
    with patch("app.ai.client.parse_emotion_analysis", side_effect=AIAnalysisError("parse fail")):
        client._generate = AsyncMock(return_value="invalid")
        with pytest.raises(AIAnalysisError, match="parse fail"):
            await client.analyze_emotion_from_prompt("test")


@patch("google.generativeai.GenerativeModel")
@patch("google.generativeai.configure")
@patch("app.ai.client.get_settings")
async def test_analyze_emotion_generic_error(mock_settings, mock_configure, mock_gen_model):
    mock_settings.return_value = _make_mock_settings()
    client = GeminiClient()
    client._generate = AsyncMock(side_effect=RuntimeError("timeout"))

    with pytest.raises(AIAnalysisError):
        await client.analyze_emotion_from_prompt("test")


# ---------------------------------------------------------------------------
# generate_recommendation_from_prompt
# ---------------------------------------------------------------------------

MOCK_RECOMMENDATION_RESPONSE_JSON = json.dumps({
    "strategy_used": "emotional_comfort",
    "items": [
        {
            "place_name": "cafe",
            "place_type": "cafe",
            "reason": "relax",
            "emotion_match_score": 0.8,
            "scenario_fit_score": 0.9,
            "confidence": 0.85,
        }
    ],
    "motivation_message": "go out",
})


@patch("google.generativeai.GenerativeModel")
@patch("google.generativeai.configure")
@patch("app.ai.client.get_settings")
async def test_generate_recommendation_success(mock_settings, mock_configure, mock_gen_model):
    mock_settings.return_value = _make_mock_settings()
    client = GeminiClient()
    client._generate = AsyncMock(return_value=MOCK_RECOMMENDATION_RESPONSE_JSON)

    result = await client.generate_recommendation_from_prompt("some prompt")
    assert result["strategy_used"] == "emotional_comfort"
    assert len(result["items"]) == 1
    assert "latency_ms" in result


@patch("google.generativeai.GenerativeModel")
@patch("google.generativeai.configure")
@patch("app.ai.client.get_settings")
async def test_generate_recommendation_schema_error(mock_settings, mock_configure, mock_gen_model):
    mock_settings.return_value = _make_mock_settings()
    client = GeminiClient()
    client._generate = AsyncMock(return_value="bad")
    with patch("app.ai.client.parse_recommendation", side_effect=AISchemaError("bad schema")):
        with pytest.raises(AISchemaError):
            await client.generate_recommendation_from_prompt("prompt")


@patch("google.generativeai.GenerativeModel")
@patch("google.generativeai.configure")
@patch("app.ai.client.get_settings")
async def test_generate_recommendation_ai_recommendation_error(mock_settings, mock_configure, mock_gen_model):
    mock_settings.return_value = _make_mock_settings()
    client = GeminiClient()
    client._generate = AsyncMock(return_value="bad")
    with patch("app.ai.client.parse_recommendation", side_effect=AIRecommendationError("fail")):
        with pytest.raises(AIRecommendationError):
            await client.generate_recommendation_from_prompt("prompt")


@patch("google.generativeai.GenerativeModel")
@patch("google.generativeai.configure")
@patch("app.ai.client.get_settings")
async def test_generate_recommendation_generic_error(mock_settings, mock_configure, mock_gen_model):
    mock_settings.return_value = _make_mock_settings()
    client = GeminiClient()
    client._generate = AsyncMock(side_effect=RuntimeError("boom"))

    with pytest.raises(AIRecommendationError):
        await client.generate_recommendation_from_prompt("prompt")


# ---------------------------------------------------------------------------
# generate_motivation_from_prompt
# ---------------------------------------------------------------------------

MOCK_MOTIVATION_RESPONSE_JSON = json.dumps({
    "message": "出去走走吧",
    "style": "gentle",
})


@patch("google.generativeai.GenerativeModel")
@patch("google.generativeai.configure")
@patch("app.ai.client.get_settings")
async def test_generate_motivation_success(mock_settings, mock_configure, mock_gen_model):
    mock_settings.return_value = _make_mock_settings()
    client = GeminiClient()
    client._generate = AsyncMock(return_value=MOCK_MOTIVATION_RESPONSE_JSON)

    result = await client.generate_motivation_from_prompt("some prompt")
    assert result["message_text"] == "出去走走吧"
    assert result["style"] == "gentle"
    assert "latency_ms" in result


@patch("google.generativeai.GenerativeModel")
@patch("google.generativeai.configure")
@patch("app.ai.client.get_settings")
async def test_generate_motivation_schema_error(mock_settings, mock_configure, mock_gen_model):
    mock_settings.return_value = _make_mock_settings()
    client = GeminiClient()
    client._generate = AsyncMock(return_value="bad")
    with patch("app.ai.client.parse_motivation_message", side_effect=AISchemaError("bad")):
        with pytest.raises(AISchemaError):
            await client.generate_motivation_from_prompt("prompt")


@patch("google.generativeai.GenerativeModel")
@patch("google.generativeai.configure")
@patch("app.ai.client.get_settings")
async def test_generate_motivation_ai_recommendation_error(mock_settings, mock_configure, mock_gen_model):
    mock_settings.return_value = _make_mock_settings()
    client = GeminiClient()
    client._generate = AsyncMock(return_value="bad")
    with patch("app.ai.client.parse_motivation_message", side_effect=AIRecommendationError("fail")):
        with pytest.raises(AIRecommendationError):
            await client.generate_motivation_from_prompt("prompt")


@patch("google.generativeai.GenerativeModel")
@patch("google.generativeai.configure")
@patch("app.ai.client.get_settings")
async def test_generate_motivation_generic_error(mock_settings, mock_configure, mock_gen_model):
    mock_settings.return_value = _make_mock_settings()
    client = GeminiClient()
    client._generate = AsyncMock(side_effect=RuntimeError("boom"))

    with pytest.raises(AIRecommendationError):
        await client.generate_motivation_from_prompt("prompt")
