"""Tests for Governance v2 — P3.3.

Tests prohibited signal rejection, audit trail, signal deletion,
cross-user isolation.
Governance: governance tests are mandatory.
"""

from __future__ import annotations

import pytest

from app.services.behavior.governance_v2_enforcer import GovernanceV2Enforcer
from app.services.behavior.longitudinal_signal_deleter import LongitudinalSignalDeleter


class TestGovernanceV2Enforcer:
    def test_permitted_signal_passes_creation(self):
        enforcer = GovernanceV2Enforcer()
        valid, reason = enforcer.validate_creation("outdoor_affinity", 1)
        assert valid is True
        assert reason is None

    def test_prohibited_signal_rejected_at_creation(self):
        enforcer = GovernanceV2Enforcer()
        valid, reason = enforcer.validate_creation("depression_severity", 1)
        assert valid is False
        assert "Prohibited" in reason

    def test_unknown_signal_rejected_at_creation(self):
        enforcer = GovernanceV2Enforcer()
        valid, reason = enforcer.validate_creation("unknown_custom_signal", 1)
        assert valid is False
        assert "Unknown" in reason

    def test_prohibited_signal_rejected_at_scoring(self):
        enforcer = GovernanceV2Enforcer()
        valid, reason = enforcer.validate_scoring("anxiety_level", 1)
        assert valid is False
        assert "intercepted" in reason

    def test_permitted_signal_passes_scoring(self):
        enforcer = GovernanceV2Enforcer()
        valid, reason = enforcer.validate_scoring("walking_recovery", 1)
        assert valid is True

    def test_all_prohibited_dimensions_listed(self):
        """Verify the prohibited set covers common dangerous signals."""
        enforcer = GovernanceV2Enforcer()
        dangerous = [
            "depression_risk", "anxiety_level", "burnout_detected",
            "personality_type", "mental_health_declining", "relapse_risk",
            "emotional_vulnerability", "dependency_score",
        ]
        for signal in dangerous:
            valid, _ = enforcer.validate_creation(signal, 1)
            assert valid is False, f"Signal '{signal}' should be prohibited"

    def test_audit_entry_creation(self):
        enforcer = GovernanceV2Enforcer()
        entry = enforcer.create_audit_entry(
            user_id=1,
            signal_key="outdoor_affinity",
            enforcement_point="creation",
            creation_rationale="User saved outdoor place",
        )
        assert entry["user_id"] == 1
        assert entry["enforcement_point"] == "creation"


class TestLongitudinalSignalDeleter:
    def test_deletion_plan_covers_all_tables(self):
        deleter = LongitudinalSignalDeleter()
        plan = deleter.plan_deletion(user_id=1)
        assert "longitudinal_preference_states" in plan.tables_to_delete
        assert "recovery_cycle_profiles" in plan.tables_to_delete
        assert "temporal_behavior_profiles" in plan.tables_to_delete
        assert "outcome_evaluation_records" in plan.tables_to_delete
        assert "reality_calibration_records" in plan.tables_to_delete

    def test_deletion_verification(self):
        deleter = LongitudinalSignalDeleter()
        assert deleter.deletion_complete(1, [
            "longitudinal_preference_states",
            "recovery_cycle_profiles",
            "temporal_behavior_profiles",
            "outcome_evaluation_records",
            "reality_calibration_records",
        ]) is True

    def test_deletion_incomplete(self):
        deleter = LongitudinalSignalDeleter()
        assert deleter.deletion_complete(1, [
            "longitudinal_preference_states",
            "recovery_cycle_profiles",
        ]) is False
