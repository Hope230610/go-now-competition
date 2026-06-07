"""GovernanceV2Enforcer — enforces governance boundaries for longitudinal signals.

Validates signals at creation and scoring points. Rejects prohibited
dimensions. Maintains mandatory audit trail.

Governance: enforcement is at creation and scoring points.
Append-only audit trail.
"""

from __future__ import annotations

import structlog

logger = structlog.get_logger(__name__)

# Closed set of permitted signal dimensions
PERMITTED_DIMENSIONS = frozenset({
    # Environment preference
    "indoor_affinity", "outdoor_affinity", "quiet_space_affinity",
    "social_space_affinity", "night_space_affinity", "nature_affinity",
    # Decision style
    "exploration_tendency", "routine_dependence", "novelty_tolerance",
    "choice_overload_sensitivity", "hesitation_tendency",
    # Recovery pattern
    "walking_recovery", "coffee_recovery", "solitude_recovery",
    "ambient_recovery", "movement_recovery",
    # Behavioral rhythm
    "late_night_activity", "after_work_recovery",
    "weekend_escape_pattern", "short_escape_preference",
    # Longitudinal extensions (P3.3)
    "recovery_velocity", "resilience_score", "relapse_interval",
    "stabilization_window",
    # Pseudo-reality signal dimensions
    "reality_contact", "hesitation_structure",
    "trajectory_direction", "reflection_stability",
})

# Explicitly prohibited signal dimensions
PROHIBITED_DIMENSIONS = frozenset({
    # Personality inference
    "introvert_score", "extrovert_score", "personality_type",
    # Mental health
    "depression_risk", "depression_severity", "anxiety_level",
    "anxiety_score", "burnout_detected", "burnout_severity",
    # Clinical labels
    "loneliness_signal", "social_isolation", "mental_health_declining",
    "relapse_risk", "emotional_instability",
    # Vulnerability exploitation
    "emotional_vulnerability", "dependency_score", "addiction_risk",
    "engagement_maximization",
    # Psychological diagnosis
    "mood_disorder", "stress_level", "coping_mechanism",
    "psychological_profile", "attachment_style",
})


class GovernanceV2Enforcer:
    """Enforces governance boundaries for longitudinal signals.

    Validates signals at two enforcement points:
    1. Creation — reject prohibited dimensions
    2. Scoring — intercept signals that bypass creation checks
    """

    def validate_creation(
        self,
        signal_key: str,
        user_id: int,
    ) -> tuple[bool, str | None]:
        """Validate a signal at creation time.

        Args:
            signal_key: the signal key to validate
            user_id: the user this signal belongs to

        Returns:
            Tuple of (is_valid, rejection_reason)
        """
        if signal_key in PROHIBITED_DIMENSIONS:
            reason = f"Prohibited dimension: {signal_key}"
            logger.warning(
                "governance_violation",
                signal_key=signal_key,
                user_id=user_id,
                enforcement_point="creation",
                reason=reason,
            )
            return False, reason

        if signal_key not in PERMITTED_DIMENSIONS:
            reason = f"Unknown dimension: {signal_key} (not in permitted set)"
            logger.warning(
                "governance_violation",
                signal_key=signal_key,
                user_id=user_id,
                enforcement_point="creation",
                reason=reason,
            )
            return False, reason

        return True, None

    def validate_scoring(
        self,
        signal_key: str,
        user_id: int,
    ) -> tuple[bool, str | None]:
        """Validate a signal at scoring time (safety net).

        Args:
            signal_key: the signal key to validate
            user_id: the user this signal belongs to

        Returns:
            Tuple of (is_valid, rejection_reason)
        """
        if signal_key in PROHIBITED_DIMENSIONS:
            reason = f"Prohibited dimension intercepted at scoring: {signal_key}"
            logger.error(
                "governance_violation_scoring",
                signal_key=signal_key,
                user_id=user_id,
                enforcement_point="scoring",
                reason=reason,
            )
            return False, reason

        return True, None

    def create_audit_entry(
        self,
        user_id: int,
        signal_key: str,
        enforcement_point: str,
        creation_rationale: str | None = None,
        usage_context: str | None = None,
    ) -> dict:
        """Create a governance audit log entry.

        Args:
            user_id: the user this entry is about
            signal_key: the signal involved
            enforcement_point: where governance was enforced
            creation_rationale: why the signal was created/modified
            usage_context: how the signal was used

        Returns:
            Dict suitable for persisting as GovernanceAuditLogEntry
        """
        return {
            "user_id": user_id,
            "signal_key": signal_key,
            "enforcement_point": enforcement_point,
            "creation_rationale": creation_rationale,
            "usage_context": usage_context,
        }
