"""BehavioralClassificationStage — wraps behavioral_level_classifier into a RuntimeStage."""

from __future__ import annotations

from typing import Any

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.behavior.action_session import ActionSession

logger = structlog.get_logger(__name__)


class BehavioralClassificationStage:
    """Pipeline stage that classifies and persists behavioral recovery level."""

    name = "behavioral_classification"

    async def execute(
        self,
        session: ActionSession,
        db: AsyncSession,
        context: dict[str, Any],
    ) -> None:
        from app.services.behavior.behavioral_level_classifier import (
            classify_level,
            persist_level,
        )

        rrs_result = context.get("rrs_result")
        rrs_value = rrs_result["rrs"] if rrs_result else None

        level = await classify_level(session.user_id, session.id, rrs_value, db)
        await persist_level(session.id, level, db)

        context["behavioral_level"] = level

        logger.debug(
            "runtime.stage.classification.done",
            action_session_id=session.id,
            level=level,
        )
