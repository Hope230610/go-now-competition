"""RrsScoringStage — wraps rrs_scorer into a RuntimeStage."""

from __future__ import annotations

from typing import Any

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.behavior.action_session import ActionSession

logger = structlog.get_logger(__name__)


class RrsScoringStage:
    """Pipeline stage that computes and persists Reality Reconnection Score."""

    name = "rrs_scoring"

    async def execute(
        self,
        session: ActionSession,
        db: AsyncSession,
        context: dict[str, Any],
    ) -> None:
        from app.services.behavior.rrs_scorer import compute_rrs, compute_rti, persist_rrs

        signal_vector = context.get("signal_vector")
        if signal_vector is None:
            logger.warning(
                "runtime.stage.rrs_scoring.no_signal_vector",
                action_session_id=session.id,
            )
            return

        rti = await compute_rti(session.user_id, db)
        rrs_result = compute_rrs(signal_vector, rti=rti)
        await persist_rrs(session.id, session.user_id, rrs_result, db)

        context["rrs_result"] = rrs_result

        logger.debug(
            "runtime.stage.rrs_scoring.done",
            action_session_id=session.id,
            rrs=rrs_result.get("rrs"),
        )
