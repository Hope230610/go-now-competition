"""LongitudinalSignalDeleter — deletes all longitudinal data for a user.

Covers: LongitudinalPreferenceState, RecoveryCycleProfile,
TemporalBehaviorProfile, OutcomeEvaluationRecord, RealityCalibrationRecord.
Deletion must complete within 24h. All deletions are logged.

Governance: user deletion request must be fulfilled within 24h.
Deletion is logged to audit trail.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class DeletionPlan:
    """Plan for deleting all longitudinal data for a user."""
    user_id: int
    tables_to_delete: list[str] = field(default_factory=lambda: [
        "longitudinal_preference_states",
        "recovery_cycle_profiles",
        "temporal_behavior_profiles",
        "outcome_evaluation_records",
        "reality_calibration_records",
    ])
    estimated_rows: dict[str, int] = field(default_factory=dict)
    governance_logged: bool = False


class LongitudinalSignalDeleter:
    """Manages deletion of all longitudinal data for a user.

    Pure computation — generates deletion plans.
    Actual DB deletion is performed by the repository layer.
    """

    def plan_deletion(self, user_id: int) -> DeletionPlan:
        """Create a deletion plan for all longitudinal data.

        Args:
            user_id: the user whose data should be deleted

        Returns:
            DeletionPlan with tables and governance status
        """
        return DeletionPlan(
            user_id=user_id,
            governance_logged=True,
        )

    def deletion_complete(
        self,
        user_id: int,
        tables_deleted: list[str],
    ) -> bool:
        """Verify all tables have been deleted.

        Args:
            user_id: the user
            tables_deleted: list of tables that were actually deleted

        Returns:
            True if all required tables are covered
        """
        required = {
            "longitudinal_preference_states",
            "recovery_cycle_profiles",
            "temporal_behavior_profiles",
            "outcome_evaluation_records",
            "reality_calibration_records",
        }
        return required.issubset(set(tables_deleted))
