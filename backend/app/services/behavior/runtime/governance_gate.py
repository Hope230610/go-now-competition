"""InterventionGate — governance checkpoint for intervention dispatch.

All interventions (reentry prompts, scheduler notifications) must pass
through this gate before reaching the user.
"""

from __future__ import annotations

from typing import Any

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.behavior.action_session import ActionSession
from app.services.behavior.governance_v2_enforcer import GovernanceV2Enforcer

logger = structlog.get_logger(__name__)

# Intervention types that require governance validation
_GOVERNED_INTERVENTIONS = frozenset({
    "reentry_prompt",
    "hesitation_nudge",
    "scheduler_notification",
    "phase_based_intervention",
})


class InterventionGate:
    """Governance checkpoint for intervention decisions.

    Validates interventions through GovernanceV2Enforcer before dispatch.
    Suppresses rejected interventions and logs the decision.
    """

    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._enforcer = GovernanceV2Enforcer()

    async def check(
        self,
        intervention_type: str,
        session: ActionSession,
        context: dict[str, Any] | None = None,
    ) -> bool:
        """Check whether an intervention is permitted.

        Returns True if the intervention should proceed, False if suppressed.
        """
        ctx = context or {}

        # Non-governed interventions pass through
        if intervention_type not in _GOVERNED_INTERVENTIONS:
            return True

        # Validate the intervention signal key
        signal_key = ctx.get("signal_key", intervention_type)
        is_valid, reason = self._enforcer.validate_creation(
            signal_key=signal_key,
            user_id=session.user_id,
        )

        logger.info(
            "runtime.gate.checked",
            intervention_type=intervention_type,
            user_id=session.user_id,
            action_session_id=session.id,
            allowed=is_valid,
            reason=reason,
        )

        if not is_valid:
            logger.warning(
                "runtime.gate.suppressed",
                intervention_type=intervention_type,
                user_id=session.user_id,
                reason=reason,
            )

        return is_valid
