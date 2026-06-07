"""GovernanceRepository — DB access layer for governance state.

Handles all governance-related database operations:
  - GovernanceLearningState CRUD (adaptive pause)
  - GovernanceAuditLog append-only writes + queries
  - RuntimeCapabilityState CRUD (pipeline-time enforcement)
  - ShadowPolicyLog append-only writes

Pattern: async, session-injected, follows existing repository conventions.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import structlog
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.runtime.governance_audit_log import GovernanceAuditLogEntry
from app.models.runtime.governance_learning_state import GovernanceLearningState
from app.models.runtime.runtime_capability_state import RuntimeCapabilityState
from app.models.runtime.shadow_policy_log import ShadowPolicyLogEntry
from app.schemas.governance import (
    CapabilityPermissions,
    GovernanceAuditEntry,
    RuntimeState,
)

logger = structlog.get_logger(__name__)


class GovernanceRepository:
    """DB access layer for governance state and audit log."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Learning State CRUD
    # ------------------------------------------------------------------

    async def get_learning_state(
        self,
        user_id: int,
        intervention_family: str,
    ) -> GovernanceLearningState | None:
        """Get adaptive learning state for a user + family."""
        result = await self.db.execute(
            select(GovernanceLearningState).where(
                GovernanceLearningState.user_id == user_id,
                GovernanceLearningState.intervention_family == intervention_family,
            )
        )
        return result.scalar_one_or_none()

    async def upsert_learning_state(
        self,
        state: GovernanceLearningState,
    ) -> GovernanceLearningState:
        """Insert or update learning state (upsert)."""
        stmt = (
            insert(GovernanceLearningState)
            .values(
                user_id=state.user_id,
                intervention_family=state.intervention_family,
                adaptive_enabled=state.adaptive_enabled,
                pause_reason=state.pause_reason,
                paused_at=state.paused_at,
                consecutive_negative_count=state.consecutive_negative_count,
                last_reward_score=state.last_reward_score,
                last_evaluated_at=state.last_evaluated_at,
            )
            .on_conflict_do_update(
                index_elements=["user_id", "intervention_family"],
                set_={
                    "adaptive_enabled": state.adaptive_enabled,
                    "pause_reason": state.pause_reason,
                    "paused_at": state.paused_at,
                    "consecutive_negative_count": state.consecutive_negative_count,
                    "last_reward_score": state.last_reward_score,
                    "last_evaluated_at": state.last_evaluated_at,
                },
            )
        )
        await self.db.execute(stmt)
        await self.db.flush()
        return state

    async def get_all_learning_states(
        self,
        user_id: int,
    ) -> list[GovernanceLearningState]:
        """Get all learning states for a user."""
        result = await self.db.execute(
            select(GovernanceLearningState).where(
                GovernanceLearningState.user_id == user_id,
            )
        )
        return list(result.scalars().all())

    async def reset_learning_state(
        self,
        user_id: int,
        intervention_family: str,
    ) -> None:
        """Reset learning state to defaults (adaptive_enabled=True)."""
        state = GovernanceLearningState(
            user_id=user_id,
            intervention_family=intervention_family,
            adaptive_enabled=True,
            pause_reason=None,
            paused_at=None,
            consecutive_negative_count=0,
            last_reward_score=None,
            last_evaluated_at=None,
        )
        await self.upsert_learning_state(state)

    # ------------------------------------------------------------------
    # Audit Log (append-only)
    # ------------------------------------------------------------------

    async def append_audit_entry(
        self,
        entry: GovernanceAuditEntry,
    ) -> None:
        """Append a single audit entry to governance_audit_log.

        Does NOT flush — caller must flush after batching all entries
        to avoid reentrancy during an active flush.
        """
        # usage_context is VARCHAR/Text — must be a string, not a dict.
        # event_payload.get("reasoning") returns dict[str, str] from RiskProfile.
        reasoning = entry.event_payload.get("reasoning", "") if isinstance(entry.event_payload, dict) else ""
        usage_ctx = json.dumps(reasoning, ensure_ascii=False) if isinstance(reasoning, dict) else str(reasoning)

        row = GovernanceAuditLogEntry(
            user_id=entry.user_id,
            signal_key=entry.event_type,
            creation_rationale=entry.event_type,
            usage_context=usage_ctx,
            enforcement_point="governance",
            event_type=entry.event_type,
            event_payload=entry.event_payload,
            risk_snapshot=entry.risk_snapshot,
            decision_trace=entry.decision_trace,
            timestamp=entry.timestamp,
        )
        self.db.add(row)

    async def append_audit_entries(
        self,
        entries: list[GovernanceAuditEntry],
    ) -> None:
        """Append multiple audit entries (batch) and flush once."""
        for entry in entries:
            await self.append_audit_entry(entry)
        if entries:
            await self.db.flush()

    async def query_audit_entries(
        self,
        user_id: int,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        event_type: str | None = None,
    ) -> list[GovernanceAuditLogEntry]:
        """Query audit entries with filters."""
        stmt = select(GovernanceAuditLogEntry).where(
            GovernanceAuditLogEntry.user_id == user_id,
        )
        if start_time:
            stmt = stmt.where(GovernanceAuditLogEntry.timestamp >= start_time)
        if end_time:
            stmt = stmt.where(GovernanceAuditLogEntry.timestamp <= end_time)
        if event_type:
            stmt = stmt.where(GovernanceAuditLogEntry.event_type == event_type)
        stmt = stmt.order_by(GovernanceAuditLogEntry.timestamp.asc())
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    # ------------------------------------------------------------------
    # Runtime Capability State CRUD
    # ------------------------------------------------------------------

    async def get_capability_state(
        self,
        user_id: int,
    ) -> RuntimeCapabilityState | None:
        """Get persisted runtime capability state for a user."""
        result = await self.db.execute(
            select(RuntimeCapabilityState).where(
                RuntimeCapabilityState.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def upsert_capability_state(
        self,
        user_id: int,
        capabilities: CapabilityPermissions,
        runtime_state: str,
        risk_snapshot: dict | None = None,
        ttl_hours: int = 24,
    ) -> RuntimeCapabilityState:
        """Persist capability permissions and runtime state for a user.

        Creates or updates the capability state row with a TTL-based
        validity window. Returns the persisted state.
        """
        now = datetime.now(timezone.utc)
        valid_until = now + timedelta(hours=ttl_hours)

        stmt = (
            insert(RuntimeCapabilityState)
            .values(
                user_id=user_id,
                capabilities=capabilities.to_dict(),
                runtime_state=runtime_state,
                risk_snapshot=risk_snapshot,
                updated_at=now,
                valid_until=valid_until,
                last_governance_evaluation_at=now,
            )
            .on_conflict_do_update(
                index_elements=["user_id"],
                set_={
                    "capabilities": capabilities.to_dict(),
                    "runtime_state": runtime_state,
                    "risk_snapshot": risk_snapshot,
                    "updated_at": now,
                    "valid_until": valid_until,
                    "last_governance_evaluation_at": now,
                },
            )
        )
        await self.db.execute(stmt)
        await self.db.flush()

        # Return the persisted state
        state = await self.get_capability_state(user_id)
        assert state is not None
        return state

    async def update_capability_proposed_runtime(
        self,
        user_id: int,
        proposed_runtime: dict,
    ) -> None:
        """Update proposed_runtime without changing active_runtime."""
        from sqlalchemy import update as sa_update

        stmt = (
            sa_update(RuntimeCapabilityState)
            .where(RuntimeCapabilityState.user_id == user_id)
            .values(proposed_runtime=proposed_runtime)
        )
        await self.db.execute(stmt)
        await self.db.flush()

    async def promote_proposed_to_active(
        self,
        user_id: int,
    ) -> None:
        """Promote proposed_runtime to active_runtime atomically.

        Copies proposed_runtime to active_runtime and last_active_snapshot,
        then clears proposed_runtime.
        """
        from sqlalchemy import update as sa_update

        state = await self.get_capability_state(user_id)
        if state is None or state.proposed_runtime is None:
            return

        now = datetime.now(timezone.utc)
        stmt = (
            sa_update(RuntimeCapabilityState)
            .where(RuntimeCapabilityState.user_id == user_id)
            .values(
                active_runtime=state.proposed_runtime,
                last_active_snapshot=state.active_runtime,
                proposed_runtime=None,
                updated_at=now,
            )
        )
        await self.db.execute(stmt)
        await self.db.flush()

    async def rollback_to_snapshot(
        self,
        user_id: int,
    ) -> None:
        """Rollback active_runtime from last_active_snapshot."""
        from sqlalchemy import update as sa_update

        state = await self.get_capability_state(user_id)
        if state is None or state.last_active_snapshot is None:
            return

        now = datetime.now(timezone.utc)
        stmt = (
            sa_update(RuntimeCapabilityState)
            .where(RuntimeCapabilityState.user_id == user_id)
            .values(
                active_runtime=state.last_active_snapshot,
                updated_at=now,
            )
        )
        await self.db.execute(stmt)
        await self.db.flush()

    # ------------------------------------------------------------------
    # Shadow Policy Log (append-only)
    # ------------------------------------------------------------------

    async def append_shadow_log_entry(
        self,
        user_id: int,
        signal_key: str,
        proposed_value: float | None,
        proposed_confidence: float | None,
        blocked_by: str,
        risk_snapshot: dict | None,
        runtime_state: str,
    ) -> None:
        """Append a shadow policy log entry (append-only)."""
        row = ShadowPolicyLogEntry(
            user_id=user_id,
            signal_key=signal_key,
            proposed_value=proposed_value,
            proposed_confidence=proposed_confidence,
            blocked_by=blocked_by,
            risk_snapshot=risk_snapshot,
            runtime_state=runtime_state,
        )
        self.db.add(row)
        await self.db.flush()
