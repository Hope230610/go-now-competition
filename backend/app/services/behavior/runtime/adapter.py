"""RuntimeAdapter — bridge between route handlers and BehaviorRuntimeKernel.

Provides handle_transition() for use by action.py route handlers.
Falls through to existing inline logic if kernel is not initialized.
"""

from __future__ import annotations

import os
from typing import Any

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.behavior.action_session import ActionSession, ActionState

logger = structlog.get_logger(__name__)

_USE_KERNEL = os.environ.get("USE_RUNTIME_KERNEL", "false").lower() in ("true", "1", "yes")


class RuntimeAdapter:
    """Wraps BehaviorRuntimeKernel for route handler integration.

    When kernel is available and enabled, delegates transitions to it.
    Otherwise, runs the existing inline signal pipeline as fallback.
    """

    def __init__(self, kernel: Any = None) -> None:
        self._kernel = kernel

    @property
    def kernel_active(self) -> bool:
        return _USE_KERNEL and self._kernel is not None and self._kernel.is_initialized

    async def handle_transition(
        self,
        session: ActionSession,
        old_state: ActionState,
        new_state: ActionState,
        db: AsyncSession,
    ) -> dict[str, Any]:
        """Handle a state transition through the kernel or fallback.

        Returns the stage context dict (from kernel) or empty dict (fallback).
        """
        if self.kernel_active:
            return await self._kernel.on_state_change(session, old_state, new_state, db)

        # Fallback: run inline signal pipeline (matching current action.py logic)
        return await self._fallback_transition(session, new_state, db)

    async def _fallback_transition(
        self,
        session: ActionSession,
        target_state: ActionState,
        db: AsyncSession,
    ) -> dict[str, Any]:
        """Existing inline signal pipeline logic from action.py."""
        context: dict[str, Any] = {}

        # Signal collection (non-blocking)
        try:
            from app.services.behavior.pseudo_reality_collector import collect_on_transition
            await collect_on_transition(db, session.id)
        except Exception:
            logger.debug("fallback.signal_collection.skipped", action_session_id=session.id)

        # RRS computation at session closure
        if target_state in (ActionState.ABANDONED, ActionState.REFLECTED):
            try:
                from app.services.behavior.rrs_scorer import compute_rrs, compute_rti, persist_rrs
                from app.services.behavior.behavioral_level_classifier import classify_level, persist_level
                from app.services.behavior.pseudo_reality_collector import compute_signal_vector

                signal_vector = await compute_signal_vector(session.id, db)
                rti = await compute_rti(session.user_id, db)
                rrs_result = compute_rrs(signal_vector, rti=rti)
                await persist_rrs(session.id, session.user_id, rrs_result, db)

                level = await classify_level(session.user_id, session.id, rrs_result["rrs"], db)
                await persist_level(session.id, level, db)

                context["signal_vector"] = signal_vector
                context["rrs_result"] = rrs_result
                context["behavioral_level"] = level
            except Exception:
                logger.debug("fallback.rrs_computation.skipped", action_session_id=session.id)

        return context
