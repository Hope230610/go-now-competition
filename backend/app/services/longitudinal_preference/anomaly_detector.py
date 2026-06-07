"""AnomalyDetector — flags rapid preference shifts.

Detects value changes > 0.5 within 7 days for short/medium timescales.
When detected, reduces confidence ×0.5 and requires 3 confirming
observations before restoring.

Governance: anomaly detection is logged for audit.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

# Threshold for anomalous shift
SHIFT_THRESHOLD = 0.5

# Confidence reduction factor during anomaly
ANOMALY_CONFIDENCE_FACTOR = 0.5

# Confirming observations needed to restore confidence
CONFIRMING_OBSERVATIONS_NEEDED = 3

# Timescales subject to anomaly detection
DETECTABLE_TIMESCALES = {"short", "medium"}


@dataclass
class AnomalyResult:
    """Result of anomaly detection."""
    is_anomalous: bool = False
    shift_magnitude: float = 0.0
    dampened_confidence: float = 0.0
    requires_confirmation: bool = False


class AnomalyDetector:
    """Detects anomalous preference shifts in longitudinal data.

    Pure computation — no DB access.
    """

    def check_shift(
        self,
        previous_value: float,
        current_value: float,
        current_confidence: float,
        timescale: str,
        days_since_update: float,
    ) -> AnomalyResult:
        """Check if a preference shift is anomalous.

        Args:
            previous_value: the signal value before this update
            current_value: the new signal value
            current_confidence: current confidence before dampening
            timescale: the timescale being updated
            days_since_update: days since last update

        Returns:
            AnomalyResult with dampening info if anomalous
        """
        if timescale not in DETECTABLE_TIMESCALES:
            return AnomalyResult()

        # Only flag if shift happened quickly (< 7 days)
        if days_since_update > 7.0:
            return AnomalyResult()

        shift = abs(current_value - previous_value)
        if shift <= SHIFT_THRESHOLD:
            return AnomalyResult()

        return AnomalyResult(
            is_anomalous=True,
            shift_magnitude=round(shift, 4),
            dampened_confidence=round(current_confidence * ANOMALY_CONFIDENCE_FACTOR, 4),
            requires_confirmation=True,
        )

    def check_confirmation(
        self,
        subsequent_observations: int,
        consistent_direction: bool,
    ) -> bool:
        """Check if anomalous shift has been confirmed.

        Args:
            subsequent_observations: number of observations after anomaly
            consistent_direction: do subsequent observations confirm the shift

        Returns:
            True if shift is confirmed (confidence should be restored)
        """
        return (
            subsequent_observations >= CONFIRMING_OBSERVATIONS_NEEDED
            and consistent_direction
        )
