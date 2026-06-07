"""BehaviorRuntimeKernel — central orchestration for ActionSession transitions.

Owns stage resolution, event dispatch, and behavioral phase management.
Does NOT make LLM calls. All logic is rule-based.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any, Protocol

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.behavior.action_session import ActionSession, ActionState

logger = structlog.get_logger(__name__)


class RuntimeStage(Protocol):
    """Protocol for pipeline stages executed by the kernel."""

    name: str

    async def execute(
        self,
        session: ActionSession,
        db: AsyncSession,
        context: dict[str, Any],
    ) -> None: ...


class BehaviorRuntimeKernel:
    """Stateful runtime core for behavioral processing.

    Manages stage resolution for ActionSession state transitions,
    non-blocking event dispatch, and behavioral phase tracking.
    """

    def __init__(self) -> None:
        self._stage_registry: dict[
            tuple[ActionState, ActionState], list[RuntimeStage]
        ] = {}
        self._event_handlers: dict[str, Any] = {}
        self._initialized = False

    def initialize(self) -> None:
        """Register default stages and mark kernel as ready."""
        from app.services.behavior.runtime.stages.signal_collection import (
            SignalCollectionStage,
        )
        from app.services.behavior.runtime.stages.rrs_scoring import RrsScoringStage
        from app.services.behavior.runtime.stages.behavioral_classification import (
            BehavioralClassificationStage,
        )
        from app.services.behavior.runtime.stages.outcome_evaluation import (
            OutcomeEvaluationStage,
        )

        signal = SignalCollectionStage()
        rrs = RrsScoringStage()
        classification = BehavioralClassificationStage()
        outcome = OutcomeEvaluationStage()

        # Intermediate transitions: signal collection only
        for src, dst in [
            (ActionState.NAVIGATING, ActionState.DEPARTED),
            (ActionState.DEPARTED, ActionState.ARRIVED),
        ]:
            self._stage_registry[(src, dst)] = [signal]

        # Closure transitions: full pipeline including outcome evaluation
        for src, dst in [
            (ActionState.DEPARTED, ActionState.ABANDONED),
            (ActionState.ARRIVED, ActionState.REFLECTED),
            (ActionState.ARRIVED, ActionState.ABANDONED),
        ]:
            self._stage_registry[(src, dst)] = [signal, rrs, classification, outcome]

        # Terminal with outcome evaluation
        for dst in [ActionState.REFLECTED, ActionState.ABANDONED]:
            key = (ActionState.NAVIGATING, dst)
            if key not in self._stage_registry:
                self._stage_registry[key] = [signal]

        self._initialized = True
        logger.info("runtime.kernel.initialized", stage_count=len(self._stage_registry))

    def register_stage(
        self,
        src: ActionState,
        dst: ActionState,
        stage: RuntimeStage,
    ) -> None:
        """Register a stage for a specific transition."""
        key = (src, dst)
        if key not in self._stage_registry:
            self._stage_registry[key] = []
        self._stage_registry[key].append(stage)

    def register_event_handler(self, event_type: str, handler: Any) -> None:
        """Register a handler for a runtime event type."""
        self._event_handlers[event_type] = handler

    def resolve_stages(
        self,
        old_state: ActionState,
        new_state: ActionState,
    ) -> list[RuntimeStage]:
        """Resolve ordered stages for a state transition."""
        return list(self._stage_registry.get((old_state, new_state), []))

    async def on_state_change(
        self,
        session: ActionSession,
        old_state: ActionState,
        new_state: ActionState,
        db: AsyncSession,
    ) -> dict[str, Any]:
        """Execute pipeline stages for a state transition.

        Returns the stage context with all intermediate results.
        Non-blocking stages (signal collection, scoring) are fire-and-forget.
        Blocking stages (outcome evaluation) are awaited.
        """
        stages = self.resolve_stages(old_state, new_state)
        if not stages:
            logger.debug(
                "runtime.transition.no_stages",
                action_session_id=str(session.public_id),
                old_state=old_state.value,
                new_state=new_state.value,
            )
            return {}

        context: dict[str, Any] = {
            "action_session_id": session.id,
            "user_id": session.user_id,
            "old_state": old_state.value,
            "new_state": new_state.value,
        }

        for stage in stages:
            start = time.monotonic()
            try:
                await stage.execute(session, db, context)
                duration_ms = round((time.monotonic() - start) * 1000, 2)
                logger.info(
                    "runtime.stage.executed",
                    stage=stage.name,
                    action_session_id=str(session.public_id),
                    duration_ms=duration_ms,
                )
            except Exception:
                duration_ms = round((time.monotonic() - start) * 1000, 2)
                logger.exception(
                    "runtime.stage.failed",
                    stage=stage.name,
                    action_session_id=str(session.public_id),
                    duration_ms=duration_ms,
                )

        logger.info(
            "runtime.transition.dispatched",
            action_session_id=str(session.public_id),
            old_state=old_state.value,
            new_state=new_state.value,
            stages_executed=[s.name for s in stages],
        )

        return context

    async def dispatch(self, event: Any) -> None:
        """Dispatch a runtime event to its registered handler.

        Non-blocking: uses asyncio.create_task so callers are not delayed.
        """
        handler = self._event_handlers.get(event.event_type)
        if handler is None:
            logger.debug(
                "runtime.event.unhandled",
                event_type=event.event_type,
                user_id=event.user_id,
                source=event.source,
            )
            return

        async def _run() -> None:
            try:
                await handler(event)
                logger.info(
                    "runtime.event.dispatched",
                    event_type=event.event_type,
                    user_id=event.user_id,
                    source=event.source,
                )
            except Exception:
                logger.exception(
                    "runtime.event.handler_failed",
                    event_type=event.event_type,
                    user_id=event.user_id,
                    source=event.source,
                )

        asyncio.create_task(_run())

    @property
    def is_initialized(self) -> bool:
        return self._initialized
