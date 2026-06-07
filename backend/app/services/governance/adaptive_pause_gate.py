"""AdaptiveLearningPauseGate — safety breaker for adaptive learning.

Detects consecutive dangerous reward patterns and pauses
adaptive learning per (user_id, intervention_family).

Requires DB access via GovernanceRepository.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import structlog

from app.repositories.governance_repository import GovernanceRepository
from app.schemas.governance import PauseState

logger = structlog.get_logger(__name__)

# Pause trigger threshold
CONSECUTIVE_NEGATIVE_THRESHOLD: int = 5
NEGATIVE_REWARD_THRESHOLD: float = -0.4

# Recovery cooldown
RECOVERY_COOLDOWN_HOURS: int = 24

# Intervention family mapping
INTERVENTION_FAMILY_MAP: dict[str, str] = {
    "empathy_only": "empathy",
    "gentle_push": "activation",
    "neutral_suggestion": "activation",
    "direct_suggestion": "activation",
    "adventure_prompt": "exploration",
    "memory_reinforce": "reinforcement",
    "milestone_acknowledge": "reinforcement",
    "reduce_density": "density",
}


def get_intervention_family(policy: str) -> str:
    """Map a policy name to its intervention family."""
    return INTERVENTION_FAMILY_MAP.get(policy, "other")


class AdaptiveLearningPauseGate:
    """Safety breaker that pauses adaptive learning on dangerous patterns.

    Tracks consecutive negative rewards per (user_id, intervention_family).
    Triggers pause when threshold is reached.
    Recovery requires 24h cooldown + manual clear.
    """

    def __init__(self, repository: GovernanceRepository) -> None:
        self.repo = repository

    async def check_and_update(
        self,
        user_id: int,
        intervention_family: str,
        reward_score: float,
    ) -> PauseState:
        """Check reward against consecutive pattern and update state.

        Args:
            user_id: User ID.
            intervention_family: Policy family group.
            reward_score: Latest reward score.

        Returns:
            PauseState after the update.
        """
        state = await self.repo.get_learning_state(user_id, intervention_family)

        if state is None:
            # First evaluation for this user+family
            from app.models.runtime.governance_learning_state import (
                GovernanceLearningState,
            )

            is_negative = reward_score <= NEGATIVE_REWARD_THRESHOLD
            new_state = GovernanceLearningState(
                user_id=user_id,
                intervention_family=intervention_family,
                adaptive_enabled=True,
                consecutive_negative_count=1 if is_negative else 0,
                last_reward_score=reward_score,
                last_evaluated_at=datetime.now(timezone.utc),
            )
            await self.repo.upsert_learning_state(new_state)
            return PauseState(
                user_id=user_id,
                intervention_family=intervention_family,
                adaptive_enabled=True,
                consecutive_negative_count=new_state.consecutive_negative_count,
            )

        # Update existing state
        is_negative = reward_score <= NEGATIVE_REWARD_THRESHOLD

        if is_negative:
            state.consecutive_negative_count += 1
        else:
            state.consecutive_negative_count = 0

        state.last_reward_score = reward_score
        state.last_evaluated_at = datetime.now(timezone.utc)

        # Check trigger
        should_pause = (
            state.consecutive_negative_count >= CONSECUTIVE_NEGATIVE_THRESHOLD
            and state.adaptive_enabled
        )

        if should_pause:
            state.adaptive_enabled = False
            state.paused_at = datetime.now(timezone.utc)
            state.pause_reason = (
                f"Consecutive negative rewards: {state.consecutive_negative_count} "
                f"rewards <= {NEGATIVE_REWARD_THRESHOLD} for family '{intervention_family}'"
            )
            logger.warning(
                "adaptive_learning_paused",
                user_id=user_id,
                intervention_family=intervention_family,
                consecutive_count=state.consecutive_negative_count,
            )

        await self.repo.upsert_learning_state(state)

        return PauseState(
            user_id=user_id,
            intervention_family=intervention_family,
            adaptive_enabled=state.adaptive_enabled,
            consecutive_negative_count=state.consecutive_negative_count,
            pause_reason=state.pause_reason,
            paused_at=state.paused_at,
        )

    async def can_recover(
        self,
        user_id: int,
        intervention_family: str,
    ) -> tuple[bool, str]:
        """Check if recovery conditions are met (24h cooldown).

        Returns:
            (can_recover, reason)
        """
        state = await self.repo.get_learning_state(user_id, intervention_family)
        if state is None:
            return True, "No pause state exists"
        if state.adaptive_enabled:
            return True, "Already enabled"
        if state.paused_at is None:
            return False, "No pause timestamp"
        elapsed = datetime.now(timezone.utc) - state.paused_at
        if elapsed < timedelta(hours=RECOVERY_COOLDOWN_HOURS):
            remaining = timedelta(hours=RECOVERY_COOLDOWN_HOURS) - elapsed
            return False, f"Cooldown remaining: {remaining}"
        return True, "Cooldown elapsed — ready for manual clear"

    async def manual_clear(
        self,
        user_id: int,
        intervention_family: str,
    ) -> PauseState:
        """Manual governance clear — resets adaptive learning.

        Must be called after cooldown has elapsed.
        """
        can_recover, reason = await self.can_recover(user_id, intervention_family)
        if not can_recover:
            raise ValueError(f"Cannot clear: {reason}")

        await self.repo.reset_learning_state(user_id, intervention_family)
        logger.info(
            "adaptive_learning_resumed",
            user_id=user_id,
            intervention_family=intervention_family,
        )
        return PauseState(
            user_id=user_id,
            intervention_family=intervention_family,
            adaptive_enabled=True,
            consecutive_negative_count=0,
        )
