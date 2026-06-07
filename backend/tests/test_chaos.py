"""Chaos tests — verify system resilience under AI failures."""

import json
import sys
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.ai.client import GeminiClient
from app.core.exceptions import AIAnalysisError, AIRecommendationError, AISchemaError


def _make_client():
    mock_genai = MagicMock()
    with patch.dict(sys.modules, {"google.generativeai": mock_genai}), \
         patch("app.ai.client.get_settings") as mock_settings:
        mock_settings.return_value = MagicMock(
            GEMINI_API_KEY="k", GEMINI_MODEL="m", AI_MODEL="m",
            AI_PROVIDER="gemini",
            AI_TIMEOUT_SECONDS=5.0, AI_MAX_RETRIES=1,
            AI_RETRY_MIN_WAIT=1, AI_RETRY_MAX_WAIT=10,
        )
        client = GeminiClient()
        return client


# ---------------------------------------------------------------------------
# Timeout resilience
# ---------------------------------------------------------------------------

async def test_analyze_emotion_timeout_raises_ai_error():
    client = _make_client()
    with patch.object(client, "_generate", side_effect=TimeoutError("timed out")):
        with pytest.raises(TimeoutError):
            await client.analyze_emotion_from_prompt("test")


async def test_generate_recommendation_timeout():
    client = _make_client()
    with patch.object(client, "_generate", side_effect=TimeoutError("timed out")):
        with pytest.raises(TimeoutError):
            await client.generate_recommendation_from_prompt("test")


async def test_generate_motivation_timeout():
    client = _make_client()
    with patch.object(client, "_generate", side_effect=TimeoutError("timed out")):
        with pytest.raises(TimeoutError):
            await client.generate_motivation_from_prompt("test")


# ---------------------------------------------------------------------------
# Invalid JSON resilience
# ---------------------------------------------------------------------------

async def test_analyze_emotion_invalid_json():
    client = _make_client()
    with patch.object(client, "_generate", return_value="not json at all"):
        with pytest.raises(AISchemaError):
            await client.analyze_emotion_from_prompt("test")


async def test_recommendation_invalid_json():
    client = _make_client()
    with patch.object(client, "_generate", return_value="{broken json"):
        with pytest.raises(AISchemaError):
            await client.generate_recommendation_from_prompt("test")


# ---------------------------------------------------------------------------
# Empty AI response
# ---------------------------------------------------------------------------

async def test_analyze_emotion_empty_response():
    client = _make_client()
    with patch.object(client, "_generate", return_value=""):
        with pytest.raises(AISchemaError):
            await client.analyze_emotion_from_prompt("test")


async def test_recommendation_empty_response():
    client = _make_client()
    with patch.object(client, "_generate", return_value=""):
        with pytest.raises(AISchemaError):
            await client.generate_recommendation_from_prompt("test")


async def test_motivation_empty_response():
    client = _make_client()
    with patch.object(client, "_generate", return_value=""):
        with pytest.raises(AISchemaError):
            await client.generate_motivation_from_prompt("test")


# ---------------------------------------------------------------------------
# Network errors (connection failure)
# ---------------------------------------------------------------------------

async def test_analyze_emotion_connection_error():
    client = _make_client()
    with patch.object(client, "_generate", side_effect=ConnectionError("network unreachable")):
        with pytest.raises(ConnectionError):
            await client.analyze_emotion_from_prompt("test")


# ---------------------------------------------------------------------------
# JSON with markdown wrapper (LLM habit)
# ---------------------------------------------------------------------------

async def test_analyze_emotion_json_in_markdown_code_block():
    client = _make_client()
    response_json = json.dumps({
        "primary_emotion": "tired",
        "primary_emotion_label": "疲惫",
        "intensity": 0.7,
        "confidence": 0.85,
    })
    with patch.object(client, "_generate", return_value=f"```json\n{response_json}\n```"):
        result = await client.analyze_emotion_from_prompt("test")
        assert result["primary_emotion"] == "tired"


# ---------------------------------------------------------------------------
# Malformed but recoverable output
# ---------------------------------------------------------------------------

async def test_recommendation_with_extra_fields():
    client = _make_client()
    response_json = json.dumps({
        "strategy_used": "emotional_comfort",
        "items": [{
            "place_name": "cafe",
            "place_type": "cafe",
            "reason": "relax",
            "emotion_match_score": 0.8,
            "scenario_fit_score": 0.9,
            "confidence": 0.85,
            "extra_field": "should not break",
        }],
        "motivation_message": "go out",
        "unexpected_key": True,
    })
    with patch.object(client, "_generate", return_value=response_json):
        result = await client.generate_recommendation_from_prompt("test")
        assert result["strategy_used"] == "emotional_comfort"
        assert len(result["items"]) == 1


# ---------------------------------------------------------------------------
# Session pipeline doesn't crash on AI failure
# ---------------------------------------------------------------------------

@patch("app.services.session.EventService")
@patch("app.services.session.RecommendationRepository")
@patch("app.services.session.EmotionSessionRepository")
@patch("app.services.session.check_and_decay_safety_state", new_callable=AsyncMock)
@patch("app.services.session.load_safety_state", new_callable=AsyncMock)
@patch("app.services.session.PipelineAdapter")
async def test_pipeline_survives_analysis_failure(
    mock_adapter_cls, mock_load_safety, mock_decay_safety,
    mock_session_repo_cls, mock_rec_repo_cls, mock_event_svc_cls,
):
    from app.services.session import process_analyze_request
    from app.enums import SessionStatus

    mock_session = MagicMock()
    mock_session.id = 1
    mock_session.public_id = "uuid"
    mock_session.budget_exceeded = False

    mock_repo = mock_session_repo_cls.return_value
    mock_repo.create = AsyncMock(return_value=mock_session)
    mock_repo.update_status = AsyncMock()

    # Mock safety state
    mock_safety = MagicMock()
    mock_safety.safety_level = "none"
    mock_load_safety.return_value = mock_safety

    # Make PipelineAdapter().execute() raise an error
    mock_adapter = mock_adapter_cls.return_value
    mock_adapter.execute = AsyncMock(side_effect=AIAnalysisError("AI down"))

    db = AsyncMock()
    with pytest.raises(AIAnalysisError):
        await process_analyze_request(db, user_id=1, device_id="dev-1", text="test")

    # Verify update_status was called with FAILED
    mock_repo.update_status.assert_awaited()
    failed_calls = [
        c for c in mock_repo.update_status.call_args_list
        if c.args[1] == SessionStatus.FAILED
    ]
    assert len(failed_calls) == 1
