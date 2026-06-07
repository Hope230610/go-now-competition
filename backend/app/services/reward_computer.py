"""RewardComputer — computes reward scores from passive behavior signals.

Score ∈ [-1.0, +1.0] from weighted signal sum, clamped to bounds.

Positive signals: route_clicked, revisit_within_6h, favorite_added, emotional_improvement
Negative signals: dismissed, rapid_close, emotional_worsening

Governance: scores are "associated with" recommendations, not "caused by" them.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)

# Signal weights
SIGNAL_WEIGHTS = {
    "route_clicked": 0.3,
    "revisit_within_6h": 0.4,
    "favorite_added": 0.2,
    "emotional_improvement": 0.3,
    "recommendation_dismissed": -0.3,
    "rapid_close": -0.2,
    "emotional_worsening": -0.4,
}


@dataclass(frozen=True)
class RewardComputation:
    """Result of reward score computation."""

    reward_score: float
    component_signals: dict[str, float]
    confidence: float


class RewardComputer:
    """Computes reward scores from observed passive behavior signals."""

    def compute(
        self,
        *,
        signals: dict[str, bool],
        valence_delta: float | None = None,
        confidence: float = 1.0,
    ) -> RewardComputation:
        """Compute reward score from observed signals.

        Args:
            signals: Which signals were observed (True = observed).
            valence_delta: Change in valence from recommendation to evaluation.
            confidence: Confidence in the computation [0.0, 1.0].

        Returns:
            RewardComputation with clamped score and component breakdown.
        """
        components: dict[str, float] = {}
        raw_score = 0.0

        for signal_name, weight in SIGNAL_WEIGHTS.items():
            if signals.get(signal_name, False):
                components[signal_name] = weight
                raw_score += weight

        # Emotional signals from valence delta
        if valence_delta is not None:
            if valence_delta > 0.2:
                components["emotional_improvement"] = SIGNAL_WEIGHTS["emotional_improvement"]
                raw_score += SIGNAL_WEIGHTS["emotional_improvement"]
            elif valence_delta < -0.2:
                components["emotional_worsening"] = SIGNAL_WEIGHTS["emotional_worsening"]
                raw_score += SIGNAL_WEIGHTS["emotional_worsening"]

        # Clamp to [-1.0, +1.0]
        clamped_score = max(-1.0, min(1.0, raw_score))

        return RewardComputation(
            reward_score=clamped_score,
            component_signals=components,
            confidence=confidence,
        )
