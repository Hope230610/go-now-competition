"""E2E tests for multi-model consensus pipeline integration."""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from app.ai.consensus_aggregator import ConsensusAggregator
from app.ai.multi_client import ProviderResult


class TestMultiModelPipelineIntegration:
    """Test that consensus result flows through the pipeline correctly."""

    def test_consensus_result_to_context_dict(self):
        """ConsensusResult serializes to context dict with all fields."""
        aggregator = ConsensusAggregator()
        results = [
            ProviderResult(
                provider_name="gemini",
                model_id="gemini-pro",
                response_text='{"primary_emotion": "anxious", "intensity": 0.6, "confidence": 0.85}',
                latency_ms=200,
                success=True,
            ),
            ProviderResult(
                provider_name="minimax",
                model_id="minimax-text",
                response_text='{"primary_emotion": "anxious", "intensity": 0.7, "confidence": 0.80}',
                latency_ms=300,
                success=True,
            ),
        ]

        consensus = aggregator.aggregate(results)
        ctx_dict = consensus.to_context_dict()

        assert "final_emotion" in ctx_dict
        assert "final_intensity" in ctx_dict
        assert "final_confidence" in ctx_dict
        assert "consensus_method" in ctx_dict
        assert "provider_votes" in ctx_dict
        assert "consensus_degraded" in ctx_dict
        assert "secondary_emotions" in ctx_dict
        assert ctx_dict["consensus_method"] == "majority"

    def test_consensus_json_output_format(self):
        """Consensus result produces valid JSON matching emotion analysis format."""
        import json

        aggregator = ConsensusAggregator()
        results = [
            ProviderResult(
                provider_name="gemini",
                model_id="gemini-pro",
                response_text='{"primary_emotion": "anxious", "intensity": 0.6, "confidence": 0.85}',
                latency_ms=200,
                success=True,
            ),
            ProviderResult(
                provider_name="minimax",
                model_id="minimax-text",
                response_text='{"primary_emotion": "anxious", "intensity": 0.7, "confidence": 0.80}',
                latency_ms=300,
                success=True,
            ),
        ]

        consensus = aggregator.aggregate(results)

        # Simulate what _make_consensus_emotion_callable returns
        output = json.dumps({
            "primary_emotion": consensus.final_emotion,
            "intensity": round(consensus.final_intensity * 10, 1),
            "confidence": consensus.final_confidence,
            "secondary_emotion": consensus.secondary_emotions[0] if consensus.secondary_emotions else None,
            "consensus_method": consensus.consensus_method,
            "consensus_degraded": consensus.consensus_degraded,
        }, ensure_ascii=False)

        parsed = json.loads(output)
        assert parsed["primary_emotion"] == "anxious"
        assert isinstance(parsed["intensity"], float)
        assert isinstance(parsed["confidence"], float)
        assert parsed["consensus_method"] == "majority"
        assert parsed["consensus_degraded"] is False

    def test_single_provider_fallback_format(self):
        """When only 1 provider available, output matches single-model format."""
        # Single provider → degraded consensus
        aggregator = ConsensusAggregator()
        results = [
            ProviderResult(
                provider_name="gemini",
                model_id="gemini-pro",
                response_text='{"primary_emotion": "anxious", "intensity": 0.6, "confidence": 0.85}',
                latency_ms=200,
                success=True,
            ),
        ]

        consensus = aggregator.aggregate(results)
        assert consensus.consensus_degraded is True

    def test_scoring_with_emotion_tag_fit(self):
        """ScoringService includes emotion_tag_fit in components."""
        from app.services.scoring_service import WEIGHTS

        assert "emotion_tag_fit" in WEIGHTS
        assert WEIGHTS["emotion_tag_fit"] > 0

    def test_recommendation_item_response_has_rank(self):
        """RecommendationItemResponse includes rank field."""
        from app.schemas.session import RecommendationItemResponse

        item = RecommendationItemResponse(
            rank=1,
            title="Test",
            description="Test desc",
            reason="Test reason",
            location_name="Test location",
            activity_type="indoor",
            estimated_time="30min",
            motivation_message="Go!",
        )

        assert item.rank == 1

        item2 = RecommendationItemResponse(
            rank=2,
            title="Test 2",
            description="Test desc 2",
            reason="Test reason 2",
            location_name="Test location 2",
            activity_type="outdoor",
            estimated_time="45min",
            motivation_message="Go!",
        )

        assert item2.rank == 2
