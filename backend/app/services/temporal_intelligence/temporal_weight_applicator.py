"""TemporalWeightApplicator — applies temporal weighting to scoring.

Multipliers: 1.0-1.2 for active hours, 0.8-1.0 for inactive hours.
Weight is advisory, not a mandatory override.

Governance: weight is advisory. Temporal preference does not
override other scoring signals.
"""

from __future__ import annotations

from app.schemas.runtime import TemporalWeightResult


class TemporalWeightApplicator:
    """Applies temporal weight to scoring based on user's temporal profile.

    Pure computation — no DB access.
    """

    def compute_weight(
        self,
        current_hour: int,
        current_day_of_week: int,
        time_of_day_matrix: dict[str, float] | None = None,
        day_of_week_matrix: dict[str, float] | None = None,
        profile_confidence: float = 0.0,
    ) -> TemporalWeightResult:
        """Compute temporal weight for a recommendation.

        Args:
            current_hour: hour of day (0-23)
            current_day_of_week: day of week (0=Mon, 6=Sun)
            time_of_day_matrix: 24-slot activity probability dict
            day_of_week_matrix: 7-slot activity probability dict
            profile_confidence: confidence in the temporal profile

        Returns:
            TemporalWeightResult with weight and diagnostics
        """
        is_cold_start = time_of_day_matrix is None or day_of_week_matrix is None

        if is_cold_start or profile_confidence < 0.3:
            return TemporalWeightResult(
                weight=1.0,
                is_cold_start=True,
            )

        day_names = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]

        tod_value = time_of_day_matrix.get(str(current_hour), 0.0)
        dow_value = day_of_week_matrix.get(day_names[current_day_of_week], 0.0)

        # Compute weight: active hours get 1.0-1.2, inactive get 0.8-1.0
        # Use average of both matrices
        avg_activity = (tod_value + dow_value) / 2.0

        if avg_activity > 0.06:  # Above average activity
            weight = 1.0 + min(0.2, (avg_activity - 0.06) * 5.0)
        else:
            weight = 0.8 + min(0.2, avg_activity * 3.33)

        # Dampen by confidence
        weight = 1.0 + (weight - 1.0) * min(1.0, profile_confidence)

        return TemporalWeightResult(
            weight=round(max(0.8, min(1.2, weight)), 4),
            time_of_day_value=round(tod_value, 6),
            day_of_week_value=round(dow_value, 6),
            is_cold_start=False,
        )
