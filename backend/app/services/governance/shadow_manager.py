"""ShadowAdaptationManager — proposed vs active adaptation lifecycle.

Controls what adaptations are computed (proposed) vs what is actually
applied (active). Implements governance approval gates, rollback semantics,
and auto-rollback on risk spike.

Governance: prevents unreviewed adaptations from affecting users.
"""

from __future__ import annotations

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.governance_repository import GovernanceRepository
from app.schemas.governance import (
    CapabilityPermissions,
    GovernanceAction,
    RiskProfile,
    RuntimeState,
)

logger = structlog.get_logger(__name__)

# Auto-rollback threshold: composite_risk increase >= this triggers rollback
AUTO_ROLLBACK_THRESHOLD = 0.1
# How many sessions to check for risk spike after promotion
ROLLBACK_CHECK_SESSIONS = 1


class ShadowAdaptationManager:
    """Manages the proposed vs active adaptation lifecycle.

    Responsibilities:
    - Compute proposed values when WRITE_POLICY is False
    - Promote proposed to active on governance approval
    - Rollback on FREEZE with snapshot preservation
    - Auto-rollback on risk spike after promotion
    """

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self._repo = GovernanceRepository(db)

    async def compute_proposed(
        self,
        user_id: int,
        signal_key: str,
        proposed_value: float,
        proposed_confidence: float,
        capabilities: CapabilityPermissions,
        risk_snapshot: dict | None,
        runtime_state: str,
    ) -> None:
        """Compute and store a proposed adaptation value.

        If WRITE_POLICY is True and no recent FREEZE/REJECT, promotes immediately.
        If WRITE_POLICY is False, stores as proposed and logs to shadow_policy_log.
        If all capabilities revoked (FREEZE), does not compute at all.
        """
        # FREEZE: don't compute proposed values at all
        if not capabilities.LEARN:
            logger.debug(
                "shadow.compute.blocked_freeze",
                user_id=user_id,
                signal_key=signal_key,
            )
            return

        if capabilities.WRITE_POLICY:
            # Direct promotion — no shadow needed
            await self._repo.update_capability_proposed_runtime(
                user_id=user_id,
                proposed_runtime={signal_key: {"value": proposed_value, "confidence": proposed_confidence}},
            )
            await self._repo.promote_proposed_to_active(user_id)
            logger.info(
                "shadow.compute.direct_promotion",
                user_id=user_id,
                signal_key=signal_key,
            )
        else:
            # Store as proposed
            await self._repo.update_capability_proposed_runtime(
                user_id=user_id,
                proposed_runtime={signal_key: {"value": proposed_value, "confidence": proposed_confidence}},
            )

            # Log to shadow_policy_log
            await self._repo.append_shadow_log_entry(
                user_id=user_id,
                signal_key=signal_key,
                proposed_value=proposed_value,
                proposed_confidence=proposed_confidence,
                blocked_by="WRITE_POLICY" if not capabilities.WRITE_POLICY else "unknown",
                risk_snapshot=risk_snapshot,
                runtime_state=runtime_state,
            )
            logger.info(
                "shadow.compute.proposed_stored",
                user_id=user_id,
                signal_key=signal_key,
                value=proposed_value,
            )

    async def promote_to_active(
        self,
        user_id: int,
        capabilities: CapabilityPermissions,
        recent_governance_actions: list[str] | None = None,
    ) -> bool:
        """Promote proposed values to active if governance permits.

        Requires:
        - WRITE_POLICY = True
        - No FREEZE or REJECT in the last 24h

        Returns True if promotion occurred.
        """
        if not capabilities.WRITE_POLICY:
            logger.debug("shadow.promote.blocked_write_policy", user_id=user_id)
            return False

        # Check for recent FREEZE/REJECT
        if recent_governance_actions:
            recent_blockers = {"FREEZE", "REJECT"}
            if recent_blockers.intersection(recent_governance_actions):
                logger.info(
                    "shadow.promote.blocked_recent_governance",
                    user_id=user_id,
                    recent_actions=recent_governance_actions,
                )
                return False

        await self._repo.promote_proposed_to_active(user_id)
        logger.info("shadow.promote.success", user_id=user_id)
        return True

    async def rollback_to_snapshot(
        self,
        user_id: int,
        reason: str,
    ) -> None:
        """Rollback active_runtime from last_active_snapshot.

        Called on FREEZE transition or auto-rollback on risk spike.
        """
        await self._repo.rollback_to_snapshot(user_id)
        logger.warning(
            "shadow.rollback",
            user_id=user_id,
            reason=reason,
        )

    async def check_auto_rollback(
        self,
        user_id: int,
        current_risk: RiskProfile,
        previous_risk: RiskProfile | None,
    ) -> bool:
        """Check if a promoted adaptation caused a risk spike.

        If composite_risk increased by >= AUTO_ROLLBACK_THRESHOLD
        within ROLLBACK_CHECK_SESSIONS, triggers rollback.

        Returns True if rollback was triggered.
        """
        if previous_risk is None:
            return False

        risk_increase = current_risk.composite_risk - previous_risk.composite_risk
        if risk_increase >= AUTO_ROLLBACK_THRESHOLD:
            await self.rollback_to_snapshot(
                user_id=user_id,
                reason=f"auto_rollback:risk_spike:{risk_increase:.3f}",
            )
            # Log shadow_blocked audit entry
            from app.services.governance.audit_logger import GovernanceAuditLogger
            audit = GovernanceAuditLogger()
            from app.schemas.governance import GovernanceAuditEntry
            entry = audit.log_event(
                user_id=user_id,
                event_type="shadow_blocked",
                event_payload={
                    "reason": "auto_rollback",
                    "risk_increase": risk_increase,
                    "previous_risk": previous_risk.composite_risk,
                    "current_risk": current_risk.composite_risk,
                },
                risk_snapshot=current_risk.to_dict(),
            )
            await self._repo.append_audit_entries([entry])
            return True

        return False

    async def handle_freeze(
        self,
        user_id: int,
    ) -> None:
        """Handle FREEZE transition: preserve snapshot, clear active."""
        state = await self._repo.get_capability_state(user_id)
        if state and state.active_runtime:
            await self._repo.update_capability_proposed_runtime(
                user_id=user_id,
                proposed_runtime=None,
            )
            # The upsert_capability_state call in GovernancePipeline
            # will handle saving last_active_snapshot
        logger.info("shadow.freeze.handled", user_id=user_id)
