"""BehavioralPhase — overlay state machine for ActionSession behavioral interpretation.

Sits on top of ActionState lifecycle without modifying it.
Stored in ActionSession.metadata_["behavioral_phase"].
"""

from __future__ import annotations

import enum
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.behavior.action_session import ActionSession, ActionState

logger = structlog.get_logger(__name__)

COOLDOWN_MINUTES = 15


class BehavioralPhase(str, enum.Enum):
    """Behavioral interpretation overlay states."""

    EXPLORING = "EXPLORING"
    HESITATING = "HESITATING"
    REENTRY = "REENTRY"
    DISENGAGED = "DISENGAGED"
    RECOVERING = "RECOVERING"


@dataclass
class PhaseTransitionRule:
    """Defines when a phase transition should occur."""

    target: BehavioralPhase
    trigger_reason: str
    condition: Callable[[ActionSession, list[ActionSession], dict[str, Any]], bool]


def _check_hesitation(
    session: ActionSession,
    history: list[ActionSession],
    ctx: dict[str, Any],
) -> bool:
    """2+ abandoned sessions within 7 days OR scroll_back_detected triggers HESITATING."""
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=7)
    abandon_count = sum(
        1
        for s in history
        if s.action_state == ActionState.ABANDONED.value
        and s.created_at
        and s.created_at >= cutoff
    )
    if abandon_count >= 2:
        return True

    # scroll_back_detected event in payload also triggers hesitation
    if ctx.get("scroll_back_detected"):
        return True

    return False


def _check_disengaged(
    session: ActionSession,
    _history: list[ActionSession],
    _ctx: dict[str, Any],
) -> bool:
    """Session timeout (>30min inaction) in non-terminal state."""
    if session.action_state in (
        ActionState.ABANDONED.value,
        ActionState.REFLECTED.value,
    ):
        return False
    last_active = session.last_active_at or session.created_at
    if last_active is None:
        return False
    elapsed = (datetime.now(timezone.utc) - last_active).total_seconds() / 60.0
    return elapsed > 30


def _check_reentry(
    session: ActionSession,
    _history: list[ActionSession],
    ctx: dict[str, Any],
) -> bool:
    """User returned after HESITATING or DISENGAGED phase."""
    current_phase = ctx.get("current_phase")
    return current_phase in (
        BehavioralPhase.HESITATING.value,
        BehavioralPhase.DISENGAGED.value,
    )


def _check_recovering(
    session: ActionSession,
    _history: list[ActionSession],
    ctx: dict[str, Any],
) -> bool:
    """Positive emotion delta after ARRIVED triggers RECOVERING."""
    emotion_delta = ctx.get("emotion_delta")
    if emotion_delta is None:
        return False
    if session.action_state != ActionState.ARRIVED.value:
        return False
    return emotion_delta > 0.2


# Transition rules in priority order (first match wins)
TRANSITION_RULES: list[PhaseTransitionRule] = [
    PhaseTransitionRule(
        target=BehavioralPhase.RECOVERING,
        trigger_reason="positive_emotion_delta",
        condition=_check_recovering,
    ),
    PhaseTransitionRule(
        target=BehavioralPhase.REENTRY,
        trigger_reason="returned_after_hesitation_or_disengagement",
        condition=_check_reentry,
    ),
    PhaseTransitionRule(
        target=BehavioralPhase.HESITATING,
        trigger_reason="repeated_abandonment",
        condition=_check_hesitation,
    ),
    PhaseTransitionRule(
        target=BehavioralPhase.DISENGAGED,
        trigger_reason="session_timeout",
        condition=_check_disengaged,
    ),
]


class PhaseEngine:
    """Evaluates and applies BehavioralPhase transitions."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_current_phase(self, user_id: int) -> BehavioralPhase:
        """Read the most recent non-terminal ActionSession's phase.

        Returns EXPLORING if no active session exists.
        """
        stmt = (
            select(ActionSession)
            .where(
                ActionSession.user_id == user_id,
                ActionSession.action_state.notin_([
                    ActionState.ABANDONED.value,
                    ActionState.REFLECTED.value,
                ]),
            )
            .order_by(ActionSession.created_at.desc())
            .limit(1)
        )
        result = await self._db.execute(stmt)
        session = result.scalar_one_or_none()

        if session is None or session.metadata_ is None:
            return BehavioralPhase.EXPLORING

        phase_str = session.metadata_.get("behavioral_phase")
        if phase_str is None:
            return BehavioralPhase.EXPLORING

        try:
            return BehavioralPhase(phase_str)
        except ValueError:
            return BehavioralPhase.EXPLORING

    async def evaluate(
        self,
        session: ActionSession,
        context: dict[str, Any] | None = None,
    ) -> BehavioralPhase | None:
        """Evaluate whether a phase transition should occur.

        Returns the target phase if a transition is warranted, None otherwise.
        """
        ctx = context or {}

        # Load current phase into context
        current_phase = (session.metadata_ or {}).get("behavioral_phase")
        ctx["current_phase"] = current_phase

        # Load user history for transition checks
        history_stmt = (
            select(ActionSession)
            .where(
                ActionSession.user_id == session.user_id,
                ActionSession.id != session.id,
            )
            .order_by(ActionSession.created_at.desc())
            .limit(20)
        )
        history_result = await self._db.execute(history_stmt)
        history = list(history_result.scalars().all())

        # Check cooldown
        if not self._check_cooldown(session, ctx.get("governance_override", False)):
            logger.debug(
                "phase.cooldown_active",
                user_id=session.user_id,
                action_session_id=session.id,
            )
            return None

        # Evaluate rules in priority order
        for rule in TRANSITION_RULES:
            if rule.condition(session, history, ctx):
                if rule.target.value == current_phase:
                    continue  # Already in this phase
                logger.info(
                    "phase.transition_detected",
                    user_id=session.user_id,
                    from_phase=current_phase,
                    to_phase=rule.target.value,
                    trigger=rule.trigger_reason,
                )
                return rule.target

        return None

    def apply_transition(
        self,
        session: ActionSession,
        target: BehavioralPhase,
        trigger_reason: str,
    ) -> None:
        """Apply a phase transition to the session metadata."""
        if session.metadata_ is None:
            session.metadata_ = {}

        from_phase = session.metadata_.get("behavioral_phase", BehavioralPhase.EXPLORING.value)
        session.metadata_["behavioral_phase"] = target.value
        session.metadata_["last_phase_transition_at"] = datetime.now(timezone.utc).isoformat()

        # Append to history
        history: list[dict] = session.metadata_.get("phase_history", [])
        history.append(
            {
                "from_phase": from_phase,
                "to_phase": target.value,
                "trigger_reason": trigger_reason,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )
        session.metadata_["phase_history"] = history

        logger.info(
            "phase.transition_applied",
            user_id=session.user_id,
            action_session_id=session.id,
            from_phase=from_phase,
            to_phase=target.value,
            trigger=trigger_reason,
        )

    def _check_cooldown(
        self,
        session: ActionSession,
        governance_override: bool = False,
    ) -> bool:
        """Check if cooldown period has elapsed since last phase transition."""
        if governance_override:
            return True

        meta = session.metadata_ or {}
        last_transition = meta.get("last_phase_transition_at")
        if last_transition is None:
            return True

        if isinstance(last_transition, str):
            last_dt = datetime.fromisoformat(last_transition)
        else:
            last_dt = last_transition

        if last_dt.tzinfo is None:
            last_dt = last_dt.replace(tzinfo=timezone.utc)

        elapsed = (datetime.now(timezone.utc) - last_dt).total_seconds() / 60.0
        return elapsed >= COOLDOWN_MINUTES
