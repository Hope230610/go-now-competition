"""CorrectionSignalProcessor — user corrections as ground truth.

Treats dismissals, negative feedback, and abandonment as ground truth
that overrides longitudinal predictions. User corrections always win.

Governance: prevents system from overriding user intent.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class CorrectionImpact:
    """Impact of a user correction on longitudinal signals."""
    signal_key: str
    adjustment_factor: float  # > 1.0 = faster decay, < 1.0 = reinforced
    confidence_multiplier: float
    reason: str


class CorrectionSignalProcessor:
    """Processes user correction signals to override longitudinal predictions.

    Pure computation — no DB access.
    """

    # Correction types and their impact on signal decay
    CORRECTION_IMPACTS: dict[str, float] = {
        "dismiss": 2.0,       # double decay rate
        "negative_feedback": 1.5,  # 50% faster decay
        "abandonment": 1.8,   # 80% faster decay
        "not_helpful": 2.5,   # 2.5x faster decay
    }

    def process_correction(
        self,
        signal_key: str,
        correction_type: str,
        current_confidence: float,
    ) -> CorrectionImpact:
        """Process a user correction signal.

        Args:
            signal_key: the signal being corrected
            correction_type: type of correction (dismiss, negative_feedback, etc.)
            current_confidence: current confidence of the signal

        Returns:
            CorrectionImpact with adjustment factors
        """
        adjustment = self.CORRECTION_IMPACTS.get(correction_type, 1.5)

        # Reduce confidence proportionally to correction strength
        confidence_multiplier = max(0.1, 1.0 - (adjustment - 1.0) * 0.3)

        return CorrectionImpact(
            signal_key=signal_key,
            adjustment_factor=adjustment,
            confidence_multiplier=round(confidence_multiplier, 4),
            reason=f"User correction ({correction_type}) overrides longitudinal prediction",
        )

    def should_override_longitudinal(
        self,
        recent_corrections: int,
        longitudinal_confidence: float,
    ) -> bool:
        """Determine if recent corrections should override longitudinal signals.

        Args:
            recent_corrections: number of corrections in last 7 days
            longitudinal_confidence: confidence in the longitudinal signal

        Returns:
            True if recent behavior should take precedence
        """
        # Strong corrections always override
        if recent_corrections >= 3:
            return True

        # Moderate corrections override low-confidence longitudinal signals
        if recent_corrections >= 2 and longitudinal_confidence < 0.6:
            return True

        return False
