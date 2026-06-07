"""RealityCalibrator — compares predicted vs actual user behavior.

Creates weekly calibration records. Compares predicted environment
preferences, temporal patterns, and emotional states against
actual user choices.

Governance: calibration is per-user, append-only. Prevents the
system from validating against its own predictions.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class CalibrationResult:
    """Result of a reality calibration cycle."""
    calibration_score: float = 0.0
    predicted_vs_actual: dict = field(default_factory=dict)
    divergence_alerts: list[str] = field(default_factory=list)


class RealityCalibrator:
    """Calibrates longitudinal predictions against actual behavior.

    Pure computation — no DB access.
    """

    def calibrate(
        self,
        predicted_preferences: dict[str, float],
        actual_choices: dict[str, int],
        predicted_temporal: dict[str, float] | None = None,
        actual_temporal: dict[str, float] | None = None,
    ) -> CalibrationResult:
        """Run calibration cycle.

        Args:
            predicted_preferences: predicted preference values by signal key
            actual_choices: actual choice counts by environment type
            predicted_temporal: predicted temporal activity by hour
            actual_temporal: actual temporal activity by hour

        Returns:
            CalibrationResult with score and divergence alerts
        """
        alerts: list[str] = []

        # Environment preference calibration
        env_score = self._calibrate_preferences(
            predicted_preferences, actual_choices, alerts
        )

        # Temporal calibration
        temporal_score = self._calibrate_temporal(
            predicted_temporal, actual_temporal, alerts
        )

        # Overall score (weighted average)
        if temporal_score is not None:
            overall_score = env_score * 0.6 + temporal_score * 0.4
        else:
            overall_score = env_score

        return CalibrationResult(
            calibration_score=round(overall_score, 4),
            predicted_vs_actual={
                "environment_score": round(env_score, 4),
                "temporal_score": round(temporal_score, 4) if temporal_score is not None else None,
                "predicted": predicted_preferences,
                "actual_choices": actual_choices,
            },
            divergence_alerts=alerts,
        )

    def _calibrate_preferences(
        self,
        predicted: dict[str, float],
        actual: dict[str, int],
        alerts: list[str],
    ) -> float:
        """Compare predicted preferences against actual choices."""
        if not actual:
            return 0.5  # neutral when no data

        total_choices = sum(actual.values())
        if total_choices == 0:
            return 0.5

        alignment_scores: list[float] = []
        for env_type, count in actual.items():
            actual_ratio = count / total_choices
            predicted_value = predicted.get(env_type, 0.5)
            alignment = 1.0 - abs(predicted_value - actual_ratio)
            alignment_scores.append(alignment)

        score = sum(alignment_scores) / len(alignment_scores) if alignment_scores else 0.5

        # Generate alerts for significant misalignment
        for env_type, count in actual.items():
            actual_ratio = count / total_choices
            predicted_value = predicted.get(env_type, 0.5)
            if abs(predicted_value - actual_ratio) > 0.4:
                alerts.append(
                    f"Preference divergence: predicted {env_type}={predicted_value:.2f} "
                    f"but actual={actual_ratio:.2f}"
                )

        return score

    def _calibrate_temporal(
        self,
        predicted: dict[str, float] | None,
        actual: dict[str, float] | None,
        alerts: list[str],
    ) -> float | None:
        """Compare predicted temporal patterns against actual."""
        if not predicted or not actual:
            return None

        common_hours = set(predicted.keys()) & set(actual.keys())
        if not common_hours:
            return None

        total_divergence = 0.0
        for hour in common_hours:
            total_divergence += abs(predicted[hour] - actual[hour])

        avg_divergence = total_divergence / len(common_hours)
        return max(0.0, 1.0 - avg_divergence)
