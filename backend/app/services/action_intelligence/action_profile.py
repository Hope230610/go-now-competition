"""ActionProfileClassifier — classify users into action archetypes."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from app.services.action_intelligence.models import (
    ActionArchetype,
    ActionProfile,
    BehaviorPattern,
)

logger = logging.getLogger(__name__)


class ActionProfileClassifier:
    """Classify user behavior into ActionArchetype and build ActionProfile."""

    def classify(self, pattern: BehaviorPattern) -> ActionArchetype:
        """Classify based on accept_rate and completion_rate thresholds.

        Rules:
            - accept_rate < 0.3 AND completion_rate < 0.5 → LOW_ACTION
            - accept_rate in [0.3, 0.6] → HESITANT
            - accept_rate > 0.6 AND completion_rate < 0.6 → EXPLORER
            - accept_rate > 0.6 AND completion_rate >= 0.6 → EXECUTOR
        """
        if pattern.total_routes_viewed == 0:
            return ActionArchetype.HESITANT

        ar = pattern.accept_rate
        cr = pattern.completion_rate

        if ar < 0.3 and cr < 0.5:
            return ActionArchetype.LOW_ACTION
        if ar <= 0.6:
            return ActionArchetype.HESITANT
        if cr < 0.6:
            return ActionArchetype.EXPLORER
        return ActionArchetype.EXECUTOR

    def build_profile(
        self, user_id: str, pattern: BehaviorPattern
    ) -> ActionProfile:
        """Build full ActionProfile from behavior pattern."""
        archetype = self.classify(pattern)
        return ActionProfile(
            user_id=user_id,
            archetype=archetype,
            accept_rate=pattern.accept_rate,
            start_rate=pattern.start_rate,
            completion_rate=pattern.completion_rate,
            total_routes_viewed=pattern.total_routes_viewed,
            total_routes_accepted=pattern.total_routes_accepted,
            total_routes_completed=pattern.total_routes_completed,
            behavior_pattern=pattern,
            classified_at=datetime.now(timezone.utc),
        )
