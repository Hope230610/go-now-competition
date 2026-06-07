"""Consensus Aggregator — aggregates multi-model evaluations into a single result.

Implements majority-vote with confidence-weighted fallback for
emotion analysis consensus across multiple AI providers.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

import structlog

from app.ai.multi_client import ProviderResult

logger = structlog.get_logger(__name__)


@dataclass
class ConsensusResult:
    """Aggregated result from multi-model consensus evaluation."""

    final_emotion: str
    final_intensity: float  # 0.0-1.0
    final_confidence: float  # 0.0-1.0
    consensus_method: str  # "majority" | "confidence_fallback"
    provider_votes: list[dict] = field(default_factory=list)
    consensus_degraded: bool = False
    secondary_emotions: list[str] = field(default_factory=list)

    def to_context_dict(self) -> dict:
        """Serialize for storage in PipelineContext."""
        return {
            "final_emotion": self.final_emotion,
            "final_intensity": self.final_intensity,
            "final_confidence": self.final_confidence,
            "consensus_method": self.consensus_method,
            "provider_votes": self.provider_votes,
            "consensus_degraded": self.consensus_degraded,
            "secondary_emotions": self.secondary_emotions,
        }


class ConsensusAggregator:
    """Aggregates multi-model emotion evaluations using majority-vote strategy.

    Algorithm:
    1. Parse each provider's response for emotion label, intensity, confidence
    2. If 2+ providers agree on primary emotion → majority vote wins
    3. If all 3 disagree → highest confidence wins
    4. Secondary emotions from 2+ providers are included as supplementary tags
    """

    # Minimum number of successful responses required for consensus
    MIN_SUCCESSFUL = 2

    def aggregate(
        self,
        provider_results: list[ProviderResult],
        fallback_emotion: str = "restlessness",
    ) -> ConsensusResult:
        """Aggregate provider results into a consensus.

        Args:
            provider_results: Results from all providers (including failures)
            fallback_emotion: Default emotion when consensus cannot be reached

        Returns:
            ConsensusResult with the aggregated evaluation
        """
        successful = [r for r in provider_results if r.success and r.response_text]
        failed = [r for r in provider_results if not r.success]

        if failed:
            logger.info(
                "consensus.aggregator.failures",
                failed_providers=[r.provider_name for r in failed],
                errors=[r.error for r in failed],
            )

        # Parse all successful responses
        parsed: list[dict] = []
        for result in successful:
            try:
                data = self._parse_emotion_response(result.response_text)
                data["_provider"] = result.provider_name
                data["_model"] = result.model_id
                data["_latency_ms"] = result.latency_ms
                parsed.append(data)
            except Exception as e:
                logger.warning(
                    "consensus.parse_failed",
                    provider=result.provider_name,
                    error=str(e),
                )

        # Not enough successful parses — degrade
        if len(parsed) < self.MIN_SUCCESSFUL:
            logger.warning(
                "consensus.aggregator.degraded",
                successful=len(parsed),
                required=self.MIN_SUCCESSFUL,
            )
            return ConsensusResult(
                final_emotion=fallback_emotion,
                final_intensity=0.5,
                final_confidence=0.3,
                consensus_method="degraded",
                provider_votes=[self._to_vote(r) for r in provider_results],
                consensus_degraded=True,
            )

        # Count votes for primary emotion
        emotion_votes: dict[str, list[dict]] = {}
        for p in parsed:
            emotion = p.get("primary_emotion", fallback_emotion)
            emotion_votes.setdefault(emotion, []).append(p)

        # Check for majority (2+ providers agree)
        majority_emotion = None
        for emotion, voters in emotion_votes.items():
            if len(voters) >= self.MIN_SUCCESSFUL:
                majority_emotion = emotion
                agreeing = voters
                break

        if majority_emotion is not None:
            # Majority consensus
            avg_intensity = sum(v.get("intensity", 0.5) for v in agreeing) / len(agreeing)
            avg_confidence = sum(v.get("confidence", 0.5) for v in agreeing) / len(agreeing)
            secondary = self._collect_secondary_emotions(agreeing)

            result = ConsensusResult(
                final_emotion=majority_emotion,
                final_intensity=round(avg_intensity, 3),
                final_confidence=round(min(1.0, avg_confidence), 3),
                consensus_method="majority",
                provider_votes=[self._to_vote(r) for r in provider_results],
                secondary_emotions=secondary,
            )
            logger.info(
                "consensus.majority",
                emotion=majority_emotion,
                voter_count=len(agreeing),
                confidence=result.final_confidence,
            )
            return result

        # Three-way disagreement — use highest confidence
        best = max(parsed, key=lambda p: p.get("confidence", 0.0))
        secondary = self._collect_secondary_emotions(parsed)

        result = ConsensusResult(
            final_emotion=best.get("primary_emotion", fallback_emotion),
            final_intensity=round(best.get("intensity", 0.5), 3),
            final_confidence=round(best.get("confidence", 0.5), 3),
            consensus_method="confidence_fallback",
            provider_votes=[self._to_vote(r) for r in provider_results],
            secondary_emotions=secondary,
        )
        logger.info(
            "consensus.confidence_fallback",
            emotion=result.final_emotion,
            provider=best.get("_provider"),
            confidence=result.final_confidence,
        )
        return result

    @staticmethod
    def _parse_emotion_response(text: str) -> dict:
        """Parse a provider's emotion analysis response.

        Handles both JSON and fallback text formats.
        """
        text = text.strip()

        # Try direct JSON parse
        if text.startswith("{"):
            return json.loads(text)

        # Try extracting JSON from markdown code block
        if "```json" in text:
            start = text.index("```json") + 7
            end = text.index("```", start)
            return json.loads(text[start:end].strip())

        if "```" in text:
            start = text.index("```") + 3
            end = text.index("```", start)
            return json.loads(text[start:end].strip())

        # Fallback: try to find JSON object in text
        brace_start = text.find("{")
        brace_end = text.rfind("}")
        if brace_start >= 0 and brace_end > brace_start:
            return json.loads(text[brace_start:brace_end + 1])

        raise ValueError(f"Cannot parse emotion response: {text[:100]}")

    @staticmethod
    def _collect_secondary_emotions(voters: list[dict]) -> list[str]:
        """Collect secondary emotions that appear in 2+ providers."""
        secondary_counts: dict[str, int] = {}
        for v in voters:
            sec = v.get("secondary_emotion")
            if sec:
                secondary_counts[sec] = secondary_counts.get(sec, 0) + 1

        return [e for e, count in secondary_counts.items() if count >= 2]

    @staticmethod
    def _to_vote(result: ProviderResult | dict) -> dict:
        """Convert a provider result or parsed dict to a vote record."""
        if isinstance(result, ProviderResult):
            if result.success:
                try:
                    parsed = ConsensusAggregator._parse_emotion_response(result.response_text)
                    return {
                        "provider": result.provider_name,
                        "model": result.model_id,
                        "emotion": parsed.get("primary_emotion"),
                        "intensity": parsed.get("intensity"),
                        "confidence": parsed.get("confidence"),
                        "latency_ms": result.latency_ms,
                        "success": True,
                    }
                except Exception:
                    pass
            return {
                "provider": result.provider_name,
                "model": result.model_id,
                "error": result.error,
                "latency_ms": result.latency_ms,
                "success": False,
            }
        # Already parsed dict
        return {
            "provider": result.get("_provider", "unknown"),
            "model": result.get("_model", "unknown"),
            "emotion": result.get("primary_emotion"),
            "intensity": result.get("intensity"),
            "confidence": result.get("confidence"),
            "latency_ms": result.get("_latency_ms", 0),
            "success": True,
        }
