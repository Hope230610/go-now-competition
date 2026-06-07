"""Behavioral E2E: Governance audit trail completeness tests.

Validates that GovernanceAuditLogEntry records are created correctly,
contain the expected structure, and maintain a complete trail through
pipeline processing stages.
"""

import pytest
from datetime import datetime, timezone

from app.models.runtime.governance_audit_log import GovernanceAuditLogEntry


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _seed_audit_entries(
    db,
    user_id: int,
    entries: list[dict],
) -> list[GovernanceAuditLogEntry]:
    """Insert GovernanceAuditLogEntry rows and flush.

    Returns the created entries for easy assertion.
    """
    created = []
    for overrides in entries:
        entry = GovernanceAuditLogEntry(
            user_id=user_id,
            signal_key=overrides.pop("signal_key", "test_signal"),
            enforcement_point=overrides.pop("enforcement_point", "creation"),
            creation_rationale=overrides.pop("creation_rationale", None),
            usage_context=overrides.pop("usage_context", None),
            event_type=overrides.pop("event_type", None),
            event_payload=overrides.pop("event_payload", None),
            risk_snapshot=overrides.pop("risk_snapshot", None),
            decision_trace=overrides.pop("decision_trace", None),
            **overrides,
        )
        db.add(entry)
        created.append(entry)
    await db.flush()
    return created


# ---------------------------------------------------------------------------
# Audit entry creation & querying
# ---------------------------------------------------------------------------

@pytest.mark.behavioral_e2e
@pytest.mark.asyncio
class TestAuditEntryCreation:
    """Verify audit entries can be persisted and retrieved."""

    async def test_audit_entry_persists_and_can_be_queried(self, behavioral_db):
        """An inserted audit entry can be read back with correct fields."""
        entries = await _seed_audit_entries(behavioral_db, user_id=1, entries=[
            {
                "signal_key": "emotion:anxiety",
                "enforcement_point": "creation",
                "creation_rationale": "User reported anxious mood",
            },
        ])
        await behavioral_db.commit()

        from sqlalchemy import select
        result = await behavioral_db.execute(
            select(GovernanceAuditLogEntry).where(
                GovernanceAuditLogEntry.user_id == 1,
                GovernanceAuditLogEntry.signal_key == "emotion:anxiety",
            )
        )
        fetched = result.scalar_one_or_none()

        assert fetched is not None
        assert fetched.enforcement_point == "creation"
        assert fetched.creation_rationale == "User reported anxious mood"

    async def test_multiple_entries_for_same_user(self, behavioral_db):
        """Multiple audit entries for one user are all queryable."""
        await _seed_audit_entries(behavioral_db, user_id=2, entries=[
            {"signal_key": "reward:session_10", "enforcement_point": "scoring", "event_type": "reward_computed"},
            {"signal_key": "reward:session_11", "enforcement_point": "scoring", "event_type": "reward_computed"},
            {"signal_key": "reward:session_12", "enforcement_point": "validation", "event_type": "reward_rejected"},
        ])
        await behavioral_db.commit()

        from sqlalchemy import select, func
        result = await behavioral_db.execute(
            select(func.count()).select_from(GovernanceAuditLogEntry).where(
                GovernanceAuditLogEntry.user_id == 2,
            )
        )
        count = result.scalar()
        assert count == 3


# ---------------------------------------------------------------------------
# Audit entry structure validation
# ---------------------------------------------------------------------------

@pytest.mark.behavioral_e2e
@pytest.mark.asyncio
class TestAuditEntryStructure:
    """Verify audit entries carry the expected structural fields."""

    async def test_entry_contains_required_columns(self, behavioral_db):
        """Each audit entry must have user_id, signal_key, enforcement_point, timestamp."""
        entries = await _seed_audit_entries(behavioral_db, user_id=1, entries=[
            {
                "signal_key": "policy:warm_presence",
                "enforcement_point": "governance",
            },
        ])
        await behavioral_db.commit()

        entry = entries[0]

        assert entry.user_id == 1
        assert entry.signal_key == "policy:warm_presence"
        assert entry.enforcement_point == "governance"
        assert isinstance(entry.timestamp, datetime)
        # timestamp should be timezone-aware (server_default=func.now())
        assert entry.timestamp.tzinfo is not None

    async def test_event_type_and_payload_fields(self, behavioral_db):
        """event_type, event_payload, risk_snapshot, decision_trace are JSONB-serializable."""
        payload = {
            "session_id": 42,
            "policy_applied": "gentle_push",
            "strength": 0.7,
        }
        risk = {
            "risk_level": "medium",
            "factors": ["repetition", "fatigue"],
        }
        trace = {
            "path": ["emotion_analysis", "cognitive_resolve", "policy_select"],
            "decision": "apply_gentle_push",
        }

        entries = await _seed_audit_entries(behavioral_db, user_id=1, entries=[
            {
                "signal_key": "session:42",
                "enforcement_point": "governance",
                "event_type": "risk_scored",
                "event_payload": payload,
                "risk_snapshot": risk,
                "decision_trace": trace,
            },
        ])
        await behavioral_db.commit()

        from sqlalchemy import select
        result = await behavioral_db.execute(
            select(GovernanceAuditLogEntry).where(
                GovernanceAuditLogEntry.event_type == "risk_scored",
            )
        )
        fetched = result.scalar_one_or_none()

        assert fetched is not None
        assert fetched.event_payload["session_id"] == 42
        assert fetched.event_payload["policy_applied"] == "gentle_push"
        assert fetched.risk_snapshot["risk_level"] == "medium"
        assert "repetition" in fetched.risk_snapshot["factors"]
        assert fetched.decision_trace["decision"] == "apply_gentle_push"

    async def test_enforcement_point_values(self, behavioral_db):
        """Enforcement points should match known governance stages."""
        known_points = ["creation", "scoring", "deletion", "validation", "governance"]
        entries = await _seed_audit_entries(
            behavioral_db,
            user_id=1,
            entries=[{"enforcement_point": ep, "signal_key": f"test:{ep}"} for ep in known_points],
        )
        await behavioral_db.commit()

        from sqlalchemy import select
        result = await behavioral_db.execute(
            select(GovernanceAuditLogEntry).where(GovernanceAuditLogEntry.user_id == 1)
        )
        fetched = {e.enforcement_point for e in result.scalars().all()}

        for ep in known_points:
            assert ep in fetched, f"Missing enforcement_point: {ep}"


# ---------------------------------------------------------------------------
# Audit trail completeness for pipeline stages
# ---------------------------------------------------------------------------

@pytest.mark.behavioral_e2e
@pytest.mark.asyncio
class TestAuditTrailCompleteness:
    """Verify that a mock pipeline produces a complete audit trail."""

    async def test_full_pipeline_audit_trail(self, behavioral_db):
        """Simulate pipeline stages and verify audit entries exist for each."""
        user_id = 1
        session_id = 999

        # Simulate the stages of a recommendation pipeline
        pipeline_stages = [
            {
                "signal_key": f"session:{session_id}",
                "enforcement_point": "creation",
                "event_type": "risk_scored",
                "creation_rationale": "Pipeline initiated — emotion analysis complete",
                "decision_trace": {"stage": "emotion_analysis", "status": "completed"},
            },
            {
                "signal_key": f"session:{session_id}",
                "enforcement_point": "scoring",
                "event_type": "reward_computed",
                "usage_context": "Adaptive scoring applied to recommendation",
                "decision_trace": {"stage": "cognitive_resolve", "status": "completed"},
            },
            {
                "signal_key": f"session:{session_id}",
                "enforcement_point": "validation",
                "event_type": "reward_accepted",
                "usage_context": "Recommendation validated and delivered",
                "decision_trace": {"stage": "recommendation_generate", "status": "delivered"},
            },
        ]

        await _seed_audit_entries(behavioral_db, user_id=user_id, entries=pipeline_stages)
        await behavioral_db.commit()

        # Query all entries for this session
        from sqlalchemy import select
        result = await behavioral_db.execute(
            select(GovernanceAuditLogEntry).where(
                GovernanceAuditLogEntry.user_id == user_id,
                GovernanceAuditLogEntry.signal_key == f"session:{session_id}",
            ).order_by(GovernanceAuditLogEntry.timestamp)
        )
        entries = list(result.scalars().all())

        assert len(entries) == 3
        # Verify chronological ordering of enforcement points
        points = [e.enforcement_point for e in entries]
        assert points == ["creation", "scoring", "validation"]

        # Each entry should have a decision_trace with stage info
        for entry in entries:
            assert entry.decision_trace is not None
            assert "stage" in entry.decision_trace

    async def test_audit_trail_survives_across_users(self, behavioral_db):
        """Audit entries are properly isolated per user."""
        await _seed_audit_entries(behavioral_db, user_id=10, entries=[
            {"signal_key": "u10_signal", "enforcement_point": "creation"},
        ])
        await _seed_audit_entries(behavioral_db, user_id=20, entries=[
            {"signal_key": "u20_signal", "enforcement_point": "creation"},
        ])
        await behavioral_db.commit()

        from sqlalchemy import select
        result_10 = await behavioral_db.execute(
            select(GovernanceAuditLogEntry).where(GovernanceAuditLogEntry.user_id == 10)
        )
        result_20 = await behavioral_db.execute(
            select(GovernanceAuditLogEntry).where(GovernanceAuditLogEntry.user_id == 20)
        )

        entries_10 = list(result_10.scalars().all())
        entries_20 = list(result_20.scalars().all())

        assert len(entries_10) == 1
        assert len(entries_20) == 1
        assert entries_10[0].signal_key == "u10_signal"
        assert entries_20[0].signal_key == "u20_signal"
