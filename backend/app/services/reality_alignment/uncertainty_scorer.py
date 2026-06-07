"""UncertaintyScorer — maintains uncertainty score per signal.

Uncertainty increases when: observation count is low, recent
observations contradict older patterns, or temporal context is
unusual. High uncertainty reduces signal influence.

Governance: uncertainty is transparent, logged in scoring metadata.
"""

from __future__ import annotations

from dataclasses import dataclass


# Observation count at which uncertainty reaches minimum
MIN_OBSERVATIONS = 20

# Divergence at which uncertainty is maximum
MAX_DIVERGENCE = 0.5


@dataclass
class UncertaintyResult:
    """Result of uncertainty computation."""
    uncertainty: float = 0.0
    factors: list[str] = None

    def __post_init__(self) -> None:
        if self.factors is None:
            self.factors = []


class UncertaintyScorer:
    """Computes uncertainty scores for longitudinal signals.

    Pure computation — no DB access.
    """

    def compute(
        self,
        observation_count: int,
        recent_divergence: float = 0.0,
        temporal_unusualness: float = 0.0,
    ) -> UncertaintyResult:
        """Compute uncertainty score for a signal.

        Args:
            observation_count: total observations for this signal
            recent_divergence: divergence between recent and older observations (0.0-1.0)
            temporal_unusualness: how unusual the current temporal context is (0.0-1.0)

        Returns:
            UncertaintyResult with score and contributing factors
        """
        factors: list[str] = []
        total_uncertainty = 0.0

        # Factor 1: Low observation count
        obs_uncertainty = max(0.0, 1.0 - observation_count / MIN_OBSERVATIONS)
        if obs_uncertainty > 0.1:
            total_uncertainty += obs_uncertainty * 0.4
            factors.append(f"low_observations({observation_count})")

        # Factor 2: Recent divergence from older patterns
        if recent_divergence > 0.1:
            div_factor = min(1.0, recent_divergence / MAX_DIVERGENCE)
            total_uncertainty += div_factor * 0.4
            factors.append(f"pattern_divergence({recent_divergence:.2f})")

        # Factor 3: Temporal unusualness
        if temporal_unusualness > 0.2:
            total_uncertainty += temporal_unusualness * 0.2
            factors.append(f"temporal_unusualness({temporal_unusualness:.2f})")

        return UncertaintyResult(
            uncertainty=round(min(1.0, total_uncertainty), 4),
            factors=factors,
        )

    def reduce_signal_weight(self, signal_weight: float, uncertainty: float) -> float:
        """Reduce signal weight based on uncertainty.

        Args:
            signal_weight: original signal weight
            uncertainty: uncertainty score (0.0-1.0)

        Returns:
            Reduced signal weight
        """
        reduction_factor = 1.0 - (uncertainty * 0.5)
        return round(signal_weight * reduction_factor, 4)
