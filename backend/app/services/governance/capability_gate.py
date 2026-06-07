"""GovernanceCapabilityGate — pipeline-time enforcement of capability permissions.

Loads persisted CapabilityPermissions from DB and injects them into
PipelineContext before the AI pipeline executes. Fail-closed: if
capabilities cannot be loaded, all capabilities default to False.

Governance: single point of enforcement for pipeline-time capability checks.
"""

from __future__ import annotations

import time

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.repositories.governance_repository import GovernanceRepository
from app.schemas.governance import CapabilityPermissions, RuntimeState

logger = structlog.get_logger(__name__)


class GovernanceCapabilityGate:
    """Loads persisted capabilities and gates the pipeline execution.

    Checks GOVERNANCE_ENFORCEMENT_ENABLED flag, loads capabilities from DB,
    applies TTL check, and returns fail-closed defaults on any error.
    """

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self._repo = GovernanceRepository(db)

    async def load_capabilities(
        self,
        user_id: int,
    ) -> tuple[CapabilityPermissions, str, float]:
        """Load persisted capabilities for a user.

        Returns:
            (capabilities, runtime_state, load_time_ms)

        Behavior:
            - If flag is off: returns all-enabled (bypass)
            - If no row: returns all-enabled (new user default)
            - If expired TTL: returns all-False (fail-closed)
            - If DB error: returns all-False (fail-closed)
        """
        settings = get_settings()
        start = time.monotonic()

        # Feature flag check — bypass if disabled
        if not settings.GOVERNANCE_ENFORCEMENT_ENABLED:
            load_ms = (time.monotonic() - start) * 1000
            logger.debug(
                "governance_gate.bypassed",
                user_id=user_id,
                reason="feature_flag_off",
            )
            return CapabilityPermissions.all_enabled(), RuntimeState.ACTIVE.value, load_ms

        try:
            state = await self._repo.get_capability_state(user_id)
        except Exception as e:
            load_ms = (time.monotonic() - start) * 1000
            logger.error(
                "governance_gate.db_error",
                user_id=user_id,
                error=str(e),
            )
            return self._fail_closed(load_ms, "db_error")

        # No row = new user = all capabilities enabled (ALLOW default)
        if state is None:
            load_ms = (time.monotonic() - start) * 1000
            logger.debug(
                "governance_gate.default_all_enabled",
                user_id=user_id,
            )
            return CapabilityPermissions.all_enabled(), RuntimeState.ACTIVE.value, load_ms

        # Check TTL validity
        from datetime import datetime, timezone

        if state.valid_until and state.valid_until < datetime.now(timezone.utc):
            load_ms = (time.monotonic() - start) * 1000
            logger.warning(
                "governance_gate.expired",
                user_id=user_id,
                valid_until=state.valid_until.isoformat(),
            )
            return self._fail_closed(load_ms, "expired_ttl")

        # Parse persisted capabilities
        caps_dict = state.capabilities or {}
        capabilities = CapabilityPermissions(
            LEARN=caps_dict.get("LEARN", True),
            WRITE_POLICY=caps_dict.get("WRITE_POLICY", True),
            PERSONALIZE=caps_dict.get("PERSONALIZE", True),
            EXPERIMENT=caps_dict.get("EXPERIMENT", True),
            MEMORY_MUTATION=caps_dict.get("MEMORY_MUTATION", True),
            reason=caps_dict.get("reason", "persisted"),
        )

        # P3-C: Recovery ramp-up — restore capabilities gradually
        runtime_state = state.runtime_state
        if runtime_state == RuntimeState.RECOVERING.value and state.recovery_started_at:
            capabilities = self._apply_recovery_ramp(capabilities, state.recovery_started_at)
            # Check if fully recovered
            if capabilities.LEARN and capabilities.WRITE_POLICY and capabilities.EXPERIMENT:
                runtime_state = RuntimeState.ACTIVE.value

        load_ms = (time.monotonic() - start) * 1000
        logger.info(
            "governance_gate.loaded",
            user_id=user_id,
            runtime_state=state.runtime_state,
            capabilities=capabilities.to_dict(),
            load_ms=round(load_ms, 2),
        )

        return capabilities, state.runtime_state, load_ms

    def _fail_closed(
        self,
        load_ms: float,
        reason: str,
    ) -> tuple[CapabilityPermissions, str, float]:
        """Return fail-closed defaults: all capabilities False."""
        caps = CapabilityPermissions(
            LEARN=False,
            WRITE_POLICY=False,
            PERSONALIZE=False,
            EXPERIMENT=False,
            MEMORY_MUTATION=False,
            reason=f"fail_closed:{reason}",
        )
        logger.warning(
            "governance_gate.fail_closed",
            reason=reason,
            load_ms=round(load_ms, 2),
        )
        return caps, RuntimeState.FREEZE.value, load_ms

    def _apply_recovery_ramp(
        self,
        capabilities: CapabilityPermissions,
        recovery_started_at: datetime,
    ) -> CapabilityPermissions:
        """Apply gradual capability restoration during RECOVERING state.

        Ramp schedule:
        - LEARN: restored immediately (always True during recovery)
        - WRITE_POLICY: restored after 1 hour
        - EXPERIMENT: restored after 4 hours
        - PERSONALIZE: restored immediately (was read-only during FREEZE)
        - MEMORY_MUTATION: restored when WRITE_POLICY is restored
        """
        from datetime import datetime, timezone

        now = datetime.now(timezone.utc)
        elapsed = now - recovery_started_at
        elapsed_hours = elapsed.total_seconds() / 3600

        # LEARN: immediate (always restored during recovery)
        learn_restored = True
        # WRITE_POLICY: after 1h
        write_policy_restored = elapsed_hours >= 1.0
        # EXPERIMENT: after 4h
        experiment_restored = elapsed_hours >= 4.0

        return CapabilityPermissions(
            LEARN=learn_restored,
            WRITE_POLICY=write_policy_restored,
            PERSONALIZE=True,  # always restored immediately
            EXPERIMENT=experiment_restored,
            MEMORY_MUTATION=write_policy_restored,  # cascades with WRITE_POLICY
            reason=f"recovery_ramp:{elapsed_hours:.1f}h",
        )
