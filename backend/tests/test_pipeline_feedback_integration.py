"""Integration test: PipelineAdapter feedback → ScoringService flow."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from app.services.scoring_service import ScoringService, WEIGHTS, BEHAVIORAL_FRESHNESS_MAX


def test_scoring_service_default_freshness():
    """ScoringService with no feedback data defaults behavioral_freshness contribution."""
    service = ScoringService(success_rate=None, place_type_success={})

    assert service._success_rate is None
    assert service._place_type_success == {}


def test_scoring_service_with_feedback_data():
    """ScoringService with feedback-derived success_rate uses it for behavioral_freshness."""
    service = ScoringService(
        success_rate=0.7,
        place_type_success={"outdoor": 0.8, "indoor": 0.6},
    )

    assert service._success_rate == 0.7
    assert service._place_type_success == {"outdoor": 0.8, "indoor": 0.6}


def test_scoring_service_backward_compatibility():
    """Existing success_rate float parameter still works (backward compat)."""
    service = ScoringService(success_rate=0.5)
    assert service._success_rate == 0.5


def test_weight_constants_p3():
    """Verify P3.1 scoring weights."""
    assert WEIGHTS["emotion_match"] == 0.25
    assert WEIGHTS["scenario_fit"] == 0.20
    assert WEIGHTS["behavioral_freshness"] == 0.15
    assert WEIGHTS["diversity_recovery"] == 0.15
    assert WEIGHTS["novelty_elasticity"] == 0.10
    assert WEIGHTS["context_relevance"] == 0.10
    assert BEHAVIORAL_FRESHNESS_MAX == 0.15


@pytest.mark.asyncio
async def test_feedback_aggregator_fallback_on_error():
    """FeedbackAggregator returns safe defaults when DB fails."""
    from app.services.feedback_aggregator import compute_success_rates

    mock_db = AsyncMock()
    mock_db.execute.side_effect = Exception("Connection lost")

    result = await compute_success_rates(mock_db, user_id=42)

    assert result["success_rate"] == 0.0
    assert result["place_type_success"] == {}


@pytest.mark.asyncio
async def test_pipeline_adapter_scoring_factory_includes_feedback():
    """Verify _create_scoring_service calls FeedbackAggregator."""
    from app.services.pipeline_adapter import _create_scoring_service
    from app.spec.runtime.context import PipelineContext

    mock_db = AsyncMock()
    context = PipelineContext(
        session_id=1,
        request_id="test",
        trace_id="test-trace",
        user_input="test",
        user_id=1,
        spec_version="v1",
        runtime_version="0.2.0",
        prompt_version="v1",
    )
    context.emotion_analysis = MagicMock()
    context.emotion_analysis.primary_emotion = "tired"
    context.scenario_result = MagicMock()
    context.scenario_result.scenario_type = "rest"
    context.behavioral_context = {}

    with patch(
        "app.services.behavior_statistics.get_success_rate",
        new_callable=AsyncMock,
    ) as mock_get_success, patch(
        "app.services.feedback_aggregator.compute_success_rates",
        new_callable=AsyncMock,
    ) as mock_agg:
        mock_get_success.return_value = 0.0
        mock_agg.return_value = {
            "success_rate": 0.65,
            "place_type_success": {"outdoor": 0.72},
        }

        service = await _create_scoring_service(mock_db, context)

    assert service is not None
    assert service._success_rate == 0.65
    assert service._place_type_success == {"outdoor": 0.72}
    mock_agg.assert_called_once_with(mock_db, 1)
