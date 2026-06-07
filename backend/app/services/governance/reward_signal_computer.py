"""RewardSignalComputer — passive reward computation from behavioral outcomes.

Pure computation module. No DB access. Stateless.

Computes RewardSignalData from PendingEvaluation + BehaviorOutcome + SessionTrace.
Current phase: compute only — rewards do NOT flow to weight modification.
"""

from __future__ import annotations

from dataclasses import dataclass

import structlog

from app.schemas.governance import RewardSignalData

logger = structlog.get_logger(__name__)

# ---------------------------------------------------------------------------
# Reward component weights (must sum to ~1.0, positive + negative)
# ---------------------------------------------------------------------------

COMPONENT_WEIGHTS: dict[str, float] = {
    "route_click": 0.15,
    "revisit": 0.20,
    "favorite": 0.25,
    "emotional_delta": 0.30,
    "dismiss": -0.20,
    "rapid_close": -0.15,
}

# Confidence tiers by evaluation window hours
CONFIDENCE_TIER_1: float = 1.0   # <= 24h
CONFIDENCE_TIER_2: float = 0.7   # 24-48h
CONFIDENCE_TIER_3: float = 0.4   # 48h-7d
SPARSE_PENALTY: float = 0.6

# Thresholds
HOURS_TIER_1: float = 24.0
HOURS_TIER_2: float = 48.0
HOURS_TIER_3: float = 168.0  # 7 days
MIN_EVENTS_FOR_FULL_CONFIDENCE: int = 3


@dataclass
class BehaviorOutcome:
    """Outcome data from delayed evaluation."""

    emotion_delta: float = 0.0
    behavioral_completion: bool = False
    stabilization_signal: float = 0.5


@dataclass
class SessionTrace:
    """Behavior events during the evaluation window."""

    route_clicks: int = 0
    revisits: int = 0
    favorites: int = 0
    dismissals: int = 0
    rapid_closes: int = 0
    total_events: int = 0


@dataclass
class EvaluationInput:
    """Input from PendingEvaluation for reward computation."""

    recommendation_item_id: int = 0
    user_id: int = 0
    hours_since_recommendation: float = 0.0
    valence_at_recommendation: float = 0.0


class RewardSignalComputer:
    """Passive reward computation from behavioral outcomes.

    Stateless. No DB access. Produces RewardSignalData.
    """

    def compute(
        self,
        evaluation: EvaluationInput,
        outcome: BehaviorOutcome,
        trace: SessionTrace,
    ) -> RewardSignalData:
        """Compute reward signal from evaluation, outcome, and trace.

        Args:
            evaluation: Pending evaluation context.
            outcome: Behavior outcome from delayed evaluation.
            trace: Session trace of behavior events.

        Returns:
            RewardSignalData with reward_score, components, and confidence.
        """
        components = self._compute_components(outcome, trace)
        reward_score = sum(components.values())
        reward_score = max(-1.0, min(1.0, reward_score))

        confidence = self._compute_confidence(
            evaluation.hours_since_recommendation,
            trace.total_events,
        )

        logger.info(
            "reward_signal_computed",
            user_id=evaluation.user_id,
            recommendation_item_id=evaluation.recommendation_item_id,
            reward_score=round(reward_score, 4),
            confidence=confidence,
        )

        return RewardSignalData(
            reward_score=round(reward_score, 4),
            component_signals={k: round(v, 4) for k, v in components.items()},
            confidence=confidence,
            recommendation_item_id=evaluation.recommendation_item_id,
            user_id=evaluation.user_id,
        )

    # ------------------------------------------------------------------
    # Component scoring
    # ------------------------------------------------------------------

    def _compute_components(
        self,
        outcome: BehaviorOutcome,
        trace: SessionTrace,
    ) -> dict[str, float]:
        """Compute individual reward components normalized to [-1.0, +1.0]."""
        components: dict[str, float] = {}

        # Positive engagement signals
        components["route_click"] = self._normalize_count(trace.route_clicks, max_count=5)
        components["revisit"] = self._normalize_count(trace.revisits, max_count=3)
        components["favorite"] = self._normalize_count(trace.favorites, max_count=2)

        # Emotional outcome (already in [-1, 1] range)
        components["emotional_delta"] = max(-1.0, min(1.0, outcome.emotion_delta))

        # Negative engagement signals
        components["dismiss"] = -self._normalize_count(trace.dismissals, max_count=3)
        components["rapid_close"] = -self._normalize_count(trace.rapid_closes, max_count=2)

        # Apply weights
        return {
            name: value * abs(COMPONENT_WEIGHTS[name])
            for name, value in components.items()
        }

    @staticmethod
    def _normalize_count(count: int, max_count: int) -> float:
        """Normalize a count to [0.0, 1.0] using sqrt dampening."""
        if count <= 0:
            return 0.0
        return min(1.0, (count / max_count) ** 0.5)

    # ------------------------------------------------------------------
    # Confidence computation
    # ------------------------------------------------------------------

    def _compute_confidence(
        self,
        hours_since_recommendation: float,
        total_events: int,
    ) -> float:
        """Compute reward confidence based on timing and data quality."""
        # Time-based tier
        if hours_since_recommendation <= HOURS_TIER_1:
            confidence = CONFIDENCE_TIER_1
        elif hours_since_recommendation <= HOURS_TIER_2:
            confidence = CONFIDENCE_TIER_2
        elif hours_since_recommendation <= HOURS_TIER_3:
            confidence = CONFIDENCE_TIER_3
        else:
            return 0.0

        # Sparse data penalty
        if total_events < MIN_EVENTS_FOR_FULL_CONFIDENCE:
            confidence *= SPARSE_PENALTY

        return round(confidence, 2)
