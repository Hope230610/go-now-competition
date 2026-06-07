"""SignalCollectionStage — wraps pseudo_reality_collector into a RuntimeStage."""

from __future__ import annotations

from typing import Any

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.behavior.action_session import ActionSession

logger = structlog.get_logger(__name__)


class SignalCollectionStage:
    """Pipeline stage that collects pseudo-reality signals on transition."""

    name = "signal_collection"

    async def execute(
        self,
        session: ActionSession,
        db: AsyncSession,
        context: dict[str, Any],
    ) -> None:
        from app.services.behavior.pseudo_reality_collector import (
            collect_on_transition,
            compute_signal_vector,
        )

        await collect_on_transition(db, session.id)
        signal_vector = await compute_signal_vector(session.id, db)
        context["signal_vector"] = signal_vector

        logger.debug(
            "runtime.stage.signal_collection.done",
            action_session_id=session.id,
            is_degraded=signal_vector.get("is_degraded", False),
        )
