"""LearningPipeline — feedback → memory → pattern → profile → future recommendation."""

from __future__ import annotations

import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.action_intelligence.action_profile import ActionProfileClassifier
from app.services.action_intelligence.action_success import ActionSuccessCalculator
from app.services.action_intelligence.behavior_insights import BehaviorInsightEngine
from app.services.action_intelligence.models import ActionProfile, BehaviorPattern
from app.services.action_intelligence.route_memory import RouteMemoryService

logger = logging.getLogger(__name__)


class LearningPipeline:
    """Orchestrate the learning loop after feedback events.

    Feedback Event → RouteMemory → BehaviorPattern → ActionProfile
    """

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self._memory_service = RouteMemoryService(db)
        self._insights = BehaviorInsightEngine()
        self._classifier = ActionProfileClassifier()
        self._success_calc = ActionSuccessCalculator()

    async def process_event(
        self, user_id: int, route_id: str, event_type: str
    ) -> None:
        """Process a feedback event through the learning pipeline.

        Called after a route event is recorded. Triggers:
        - Behavior pattern update (always)
        - Action profile reclassification (on complete/abort)
        """
        try:
            memories = await self._memory_service.list_memories(user_id, limit=50)
            pattern = self._insights.analyze(memories)

            if event_type in ("route_complete", "route_abort"):
                profile = self._classifier.build_profile(
                    str(user_id), pattern
                )
                logger.info(
                    "LearningPipeline: user=%s archetype=%s accept=%.2f completion=%.2f",
                    user_id,
                    profile.archetype.value,
                    profile.accept_rate,
                    profile.completion_rate,
                )
        except Exception:
            logger.exception(
                "LearningPipeline: error processing event for user=%s route=%s",
                user_id, route_id,
            )

    async def get_action_profile(self, user_id: int) -> ActionProfile:
        """Get current action profile for a user."""
        memories = await self._memory_service.list_memories(user_id, limit=50)
        pattern = self._insights.analyze(memories)
        return self._classifier.build_profile(str(user_id), pattern)

    async def get_behavior_pattern(self, user_id: int) -> BehaviorPattern:
        """Get current behavior pattern for a user."""
        memories = await self._memory_service.list_memories(user_id, limit=50)
        return self._insights.analyze(memories)
