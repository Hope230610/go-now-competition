"""Unit tests for ConsensusAggregator."""

import pytest
from app.ai.consensus_aggregator import ConsensusAggregator, ConsensusResult
from app.ai.multi_client import ProviderResult


@pytest.fixture
def aggregator():
    return ConsensusAggregator()


class TestConsensusAggregator:
    def test_majority_vote(self, aggregator):
        """Two providers agree on 'anxious' → majority wins."""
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
            ProviderResult(
                provider_name="mimo",
                model_id="mimo-v1",
                response_text='{"primary_emotion": "restless", "intensity": 0.5, "confidence": 0.60}',
                latency_ms=250,
                success=True,
            ),
        ]

        result = aggregator.aggregate(results)

        assert result.final_emotion == "anxious"
        assert result.consensus_method == "majority"
        assert not result.consensus_degraded
        assert 0.6 <= result.final_intensity <= 0.7
        assert result.final_confidence > 0.7

    def test_three_way_disagreement(self, aggregator):
        """All three providers disagree → highest confidence wins."""
        results = [
            ProviderResult(
                provider_name="gemini",
                model_id="gemini-pro",
                response_text='{"primary_emotion": "anxious", "intensity": 0.6, "confidence": 0.50}',
                latency_ms=200,
                success=True,
            ),
            ProviderResult(
                provider_name="minimax",
                model_id="minimax-text",
                response_text='{"primary_emotion": "restless", "intensity": 0.5, "confidence": 0.90}',
                latency_ms=300,
                success=True,
            ),
            ProviderResult(
                provider_name="mimo",
                model_id="mimo-v1",
                response_text='{"primary_emotion": "bored", "intensity": 0.4, "confidence": 0.70}',
                latency_ms=250,
                success=True,
            ),
        ]

        result = aggregator.aggregate(results)

        assert result.final_emotion == "restless"
        assert result.consensus_method == "confidence_fallback"
        assert result.final_confidence == 0.90

    def test_degraded_when_two_fail(self, aggregator):
        """Two providers fail → degraded to fallback."""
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
                success=False,
                error="timeout after 5s",
                latency_ms=5000,
            ),
            ProviderResult(
                provider_name="mimo",
                model_id="mimo-v1",
                success=False,
                error="connection refused",
                latency_ms=100,
            ),
        ]

        result = aggregator.aggregate(results)

        assert result.consensus_degraded
        assert result.consensus_method == "degraded"
        assert result.final_emotion == "restlessness"  # default fallback

    def test_confidence_weighted_aggregation(self, aggregator):
        """Majority vote averages confidence of agreeing providers."""
        results = [
            ProviderResult(
                provider_name="gemini",
                model_id="gemini-pro",
                response_text='{"primary_emotion": "anxious", "intensity": 0.6, "confidence": 0.90}',
                latency_ms=200,
                success=True,
            ),
            ProviderResult(
                provider_name="minimax",
                model_id="minimax-text",
                response_text='{"primary_emotion": "anxious", "intensity": 0.8, "confidence": 0.70}',
                latency_ms=300,
                success=True,
            ),
        ]

        result = aggregator.aggregate(results)

        assert result.final_emotion == "anxious"
        assert result.consensus_method == "majority"
        # Average confidence of agreeing providers: (0.90 + 0.70) / 2 = 0.80
        assert abs(result.final_confidence - 0.80) < 0.05

    def test_secondary_emotions_collected(self, aggregator):
        """Secondary emotions from 2+ providers are collected."""
        results = [
            ProviderResult(
                provider_name="gemini",
                model_id="gemini-pro",
                response_text='{"primary_emotion": "anxious", "secondary_emotion": "tired", "intensity": 0.6, "confidence": 0.85}',
                latency_ms=200,
                success=True,
            ),
            ProviderResult(
                provider_name="minimax",
                model_id="minimax-text",
                response_text='{"primary_emotion": "anxious", "secondary_emotion": "tired", "intensity": 0.7, "confidence": 0.80}',
                latency_ms=300,
                success=True,
            ),
        ]

        result = aggregator.aggregate(results)

        assert "tired" in result.secondary_emotions

    def test_single_provider_degraded(self, aggregator):
        """Only one successful provider → degraded."""
        results = [
            ProviderResult(
                provider_name="gemini",
                model_id="gemini-pro",
                response_text='{"primary_emotion": "anxious", "intensity": 0.6, "confidence": 0.85}',
                latency_ms=200,
                success=True,
            ),
        ]

        result = aggregator.aggregate(results)

        assert result.consensus_degraded

    def test_json_in_markdown_block(self, aggregator):
        """Response with JSON in markdown code block is parsed correctly."""
        results = [
            ProviderResult(
                provider_name="gemini",
                model_id="gemini-pro",
                response_text='```json\n{"primary_emotion": "anxious", "intensity": 0.6, "confidence": 0.85}\n```',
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

        result = aggregator.aggregate(results)

        assert result.final_emotion == "anxious"
        assert result.consensus_method == "majority"
