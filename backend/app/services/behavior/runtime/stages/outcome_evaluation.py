"""OutcomeEvaluationStage — wraps outcome_evaluator into a RuntimeStage."""

from __future__ import annotations

from typing import Any

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.behavior.action_session import ActionSession

logger = structlog.get_logger(__name__)


class OutcomeEvaluationStage:
    """Pipeline stage that creates/updates outcome records for terminal sessions."""

    name = "outcome_evaluation"

    async def execute(
        self,
        session: ActionSession,
        db: AsyncSession,
        context: dict[str, Any],
    ) -> None:
        from app.services.behavior.outcome_evaluator import create_outcome_record

        record = await create_outcome_record(session, db)
        context["outcome_record"] = record

        logger.debug(
            "runtime.stage.outcome_evaluation.done",
            action_session_id=session.id,
            has_record=record is not None,
        )
