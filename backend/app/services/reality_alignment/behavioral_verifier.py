"""BehavioralVerifier — monthly verification of personalization effectiveness.

Compares personalized recommendation outcomes against a baseline.
Dampens longitudinal influence if personalization underperforms.

Governance: prevents self-reinforcing hallucinated learning.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class VerificationResult:
    """Result of monthly behavioral verification."""
    personalization_beneficial: bool = True
    personalized_avg_score: float = 0.0
    baseline_avg_score: float = 0.0
    dampening_factor: float = 1.0
    recommendation: str = ""


class BehavioralVerifier:
    """Verifies that personalization produces better outcomes than baseline.

    Pure computation — no DB access.
    """

    # Minimum outcome evaluations needed for verification
    MIN_EVALUATIONS = 5

    # Threshold below which personalization is considered underperforming
    UNDERPERFORMANCE_THRESHOLD = 0.05

    def verify(
        self,
        personalized_outcome_scores: list[float],
        baseline_outcome_scores: list[float],
    ) -> VerificationResult:
        """Verify personalization effectiveness.

        Args:
            personalized_outcome_scores: outcome scores for personalized recs
            baseline_outcome_scores: outcome scores for baseline/random recs

        Returns:
            VerificationResult with comparison and recommendations
        """
        if (len(personalized_outcome_scores) < self.MIN_EVALUATIONS
                or len(baseline_outcome_scores) < self.MIN_EVALUATIONS):
            return VerificationResult(
                personalization_beneficial=True,
                recommendation="insufficient_data",
            )

        personalized_avg = sum(personalized_outcome_scores) / len(personalized_outcome_scores)
        baseline_avg = sum(baseline_outcome_scores) / len(baseline_outcome_scores)

        diff = personalized_avg - baseline_avg
        beneficial = diff > -self.UNDERPERFORMANCE_THRESHOLD

        if beneficial:
            dampening = 1.0
            rec = "personalization_validated"
        else:
            dampening = 0.5
            rec = "personalization_underperforming"

        return VerificationResult(
            personalization_beneficial=beneficial,
            personalized_avg_score=round(personalized_avg, 4),
            baseline_avg_score=round(baseline_avg, 4),
            dampening_factor=dampening,
            recommendation=rec,
        )
