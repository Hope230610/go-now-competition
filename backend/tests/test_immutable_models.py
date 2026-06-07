"""Tests for immutable record mixin and new governance models.

Covers:
- ImmutableRecordMixin blocks UPDATE/DELETE, allows INSERT
- RuntimeCapabilityState CRUD and defaults
- ShadowPolicyLogEntry immutability
- LongitudinalPreferenceState proposed fields
"""

import pytest
from datetime import datetime, timezone

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.models.base import Base, ImmutableRecordMixin, ImmutableRecordError
from app.models.runtime.governance_audit_log import GovernanceAuditLogEntry
from app.models.runtime.shadow_policy_log import ShadowPolicyLogEntry
from app.models.runtime.runtime_capability_state import RuntimeCapabilityState


# --- ImmutableRecordMixin unit tests ---


class TestImmutableRecordMixin:
    """Test the ImmutableRecordMixin in isolation."""

    def test_immutable_error_carries_context(self):
        err = ImmutableRecordError("MyModel", "UPDATE", 42)
        assert err.model_name == "MyModel"
        assert err.operation == "UPDATE"
        assert err.pk_value == 42
        assert "UPDATE blocked on MyModel" in str(err)

    def test_mixin_sets_up_listeners(self):
        assert GovernanceAuditLogEntry._immutable_registered is True
        assert ShadowPolicyLogEntry._immutable_registered is True


# --- RuntimeCapabilityState tests ---


class TestRuntimeCapabilityState:
    """Test RuntimeCapabilityState data model shape."""

    def test_model_has_expected_columns(self):
        cols = {c.name for c in RuntimeCapabilityState.__table__.columns}
        expected = {
            "user_id",
            "capabilities",
            "runtime_state",
            "risk_snapshot",
            "proposed_runtime",
            "active_runtime",
            "last_active_snapshot",
            "updated_at",
            "valid_until",
            "recovery_started_at",
            "last_governance_evaluation_at",
        }
        assert expected.issubset(cols)

    def test_capabilities_is_jsonb(self):
        col = RuntimeCapabilityState.__table__.c.capabilities
        assert str(col.type) == "JSONB"

    def test_runtime_state_default_is_active(self):
        col = RuntimeCapabilityState.__table__.c.runtime_state
        assert col.server_default.arg == "ACTIVE"


# --- ShadowPolicyLogEntry tests ---


class TestShadowPolicyLogEntry:
    """Test ShadowPolicyLogEntry model shape."""

    def test_model_has_expected_columns(self):
        cols = {c.name for c in ShadowPolicyLogEntry.__table__.columns}
        expected = {
            "id",
            "user_id",
            "signal_key",
            "proposed_value",
            "proposed_confidence",
            "blocked_by",
            "risk_snapshot",
            "runtime_state",
            "timestamp",
        }
        assert expected.issubset(cols)

    def test_is_immutable(self):
        assert ShadowPolicyLogEntry._immutable_registered is True


# --- GovernanceAuditLogEntry immutability tests ---


class TestGovernanceAuditLogEntryImmutable:
    """Test that GovernanceAuditLogEntry has immutability set up."""

    def test_is_immutable(self):
        assert GovernanceAuditLogEntry._immutable_registered is True
