"""RuntimeObservatoryService — AI runtime health monitoring.

Detects recommendation loops, emotional recurrence, fatigue cascades,
motivation decay, and computes composite runtime health score.

This is a READ-ONLY service — queries existing tables, no writes.
"""

from __future__ import annotations

import math
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta

import structlog
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)

# --- Configuration ---

LOOP_THRESHOLD = 3  # archetypes repeated in N recent sessions
EMOTIONAL_RECURRENCE_CONSECUTIVE = 4
FATIGUE_CASCADE_CONSECUTIVE = 3
MOTIVATION_DECAY_WINDOW = 10
MIN_SESSIONS_FOR_DECAY = 20


# --- Data classes ---


@dataclass
class LoopSignal:
    """Detected recommendation loop."""

    archetype: str
    session_count: int
    severity: str  # "info" | "warning" | "critical"


@dataclass
class RecurrenceSignal:
    """Detected emotional recurrence."""

    emotion: str
    consecutive_sessions: int
    unresolved: bool  # True if mood_after was not positive


@dataclass
class CascadeSignal:
    """Detected fatigue cascade."""

    fatigue_trend: str  # "rising" | "stable" | "falling"
    success_trend: str  # "rising" | "stable" | "falling"
    consecutive_rising_fatigue: int


@dataclass
class DecaySignal:
    """Detected motivation decay."""

    satisfaction_trend: str  # "declining" | "stable" | "improving"
    decline_percentage: float
    window_size: int


@dataclass
class RuntimeHealthScore:
    """Composite runtime health assessment."""

    health_score: float  # 0.0-1.0
    degradation_signals: list[str]
    recommendation_loops: list[LoopSignal]
    emotional_recurrence: RecurrenceSignal | None
    fatigue_cascade: CascadeSignal | None
    motivation_decay: DecaySignal | None
    diversity_entropy: float
    is_healthy: bool


# --- Detection functions ---


async def detect_recommendation_loops(
    db: AsyncSession,
    user_id: int,
    threshold: int = LOOP_THRESHOLD,
) -> list[LoopSignal]:
    """Detect recommendation loops from BehaviorPolicyLog.

    Scans recent sessions for repeated archetypes.
    """
    from app.models.behavior.behavior_policy_log import BehaviorPolicyLog

    result = await db.execute(
        select(BehaviorPolicyLog)
        .where(BehaviorPolicyLog.user_id == user_id)
        .order_by(BehaviorPolicyLog.id.desc())
        .limit(10)
    )
    logs = list(result.scalars().all())

    if len(logs) < threshold:
        return []

    # Extract emotion → archetype patterns from recent sessions
    # We don't have archetype directly in BehaviorPolicyLog,
    # but we can infer from emotion_primary + policy
    archetype_counts: dict[str, int] = {}
    for log in logs:
        # Use emotion_primary + policy as a composite "archetype" proxy
        key = f"{log.emotion_primary}:{log.policy}"
        archetype_counts[key] = archetype_counts.get(key, 0) + 1

    loops: list[LoopSignal] = []
    for archetype, count in archetype_counts.items():
        if count >= threshold:
            severity = "warning" if count < threshold + 2 else "critical"
            loops.append(LoopSignal(
                archetype=archetype,
                session_count=count,
                severity=severity,
            ))

    return loops


async def detect_emotional_recurrence(
    db: AsyncSession,
    user_id: int,
    consecutive: int = EMOTIONAL_RECURRENCE_CONSECUTIVE,
) -> RecurrenceSignal | None:
    """Detect persistent unresolved emotion across consecutive sessions.

    Returns RecurrenceSignal if same emotion appears in N+ consecutive sessions
    without positive mood_after.
    """
    from app.models.emotion.emotion_analysis import EmotionAnalysis
    from app.models import Recommendation
    from app.enums import FeedbackStatus

    result = await db.execute(
        select(EmotionAnalysis.primary_emotion, Recommendation.mood_after)
        .join(Recommendation, EmotionAnalysis.session_id == Recommendation.session_id)
        .where(
            Recommendation.user_id == user_id,
            Recommendation.feedback_status == FeedbackStatus.COMPLETED,
        )
        .order_by(Recommendation.created_at.desc())
        .limit(consecutive + 5)
    )
    rows = list(result.all())

    if len(rows) < consecutive:
        return None

    # Check for consecutive same emotion with non-positive mood
    current_emotion = rows[0][0]
    count = 0
    all_unresolved = True

    for emotion, mood_after in rows:
        if emotion == current_emotion:
            count += 1
            if mood_after in ("better", "much_better"):
                all_unresolved = False
        else:
            break

    if count >= consecutive and all_unresolved:
        return RecurrenceSignal(
            emotion=current_emotion,
            consecutive_sessions=count,
            unresolved=True,
        )

    return None


async def detect_fatigue_cascade(
    db: AsyncSession,
    user_id: int,
    consecutive: int = FATIGUE_CASCADE_CONSECUTIVE,
) -> CascadeSignal | None:
    """Detect fatigue cascade from UserBehaviorState trajectory.

    Checks if fatigue_level has been rising and success_signal declining.
    """
    from app.models.behavior.user_behavior_state import UserBehaviorState

    result = await db.execute(
        select(UserBehaviorState)
        .where(UserBehaviorState.user_id == user_id)
    )
    state = result.scalar_one_or_none()

    if state is None or not state.trajectory:
        return None

    trajectory = state.trajectory
    if len(trajectory) < consecutive:
        return None

    # Check recent trajectory entries
    recent = trajectory[-consecutive:]

    fatigue_values = [entry.get("fatigue_level", 0.0) for entry in recent if "fatigue_level" in entry]
    success_values = [entry.get("success_signal", 0.5) for entry in recent if "success_signal" in entry]

    if len(fatigue_values) < consecutive:
        return None

    # Check if fatigue is rising
    fatigue_rising = all(
        fatigue_values[i] >= fatigue_values[i - 1]
        for i in range(1, len(fatigue_values))
    )

    # Check success trend
    if success_values and len(success_values) >= 2:
        success_falling = success_values[-1] < success_values[0]
        success_trend = "falling" if success_falling else ("rising" if success_values[-1] > success_values[0] else "stable")
    else:
        success_trend = "stable"

    fatigue_trend = "rising" if fatigue_rising else "stable"

    if fatigue_rising and success_trend == "falling":
        return CascadeSignal(
            fatigue_trend=fatigue_trend,
            success_trend=success_trend,
            consecutive_rising_fatigue=len(fatigue_values),
        )

    return None


async def detect_motivation_decay(
    db: AsyncSession,
    user_id: int,
    window: int = MOTIVATION_DECAY_WINDOW,
) -> DecaySignal | None:
    """Detect motivation message effectiveness decay.

    Compares satisfaction between recent and prior windows.
    """
    from app.models import Recommendation
    from app.enums import FeedbackStatus

    # Recent window
    recent_result = await db.execute(
        select(Recommendation.satisfaction)
        .where(
            Recommendation.user_id == user_id,
            Recommendation.feedback_status == FeedbackStatus.COMPLETED,
            Recommendation.satisfaction.isnot(None),
        )
        .order_by(Recommendation.created_at.desc())
        .limit(window)
    )
    recent_scores = [r[0] for r in recent_result.all() if r[0] is not None]

    # Prior window
    prior_result = await db.execute(
        select(Recommendation.satisfaction)
        .where(
            Recommendation.user_id == user_id,
            Recommendation.feedback_status == FeedbackStatus.COMPLETED,
            Recommendation.satisfaction.isnot(None),
        )
        .order_by(Recommendation.created_at.desc())
        .offset(window)
        .limit(window)
    )
    prior_scores = [r[0] for r in prior_result.all() if r[0] is not None]

    if len(recent_scores) < window // 2 or len(prior_scores) < window // 2:
        return None

    recent_avg = sum(recent_scores) / len(recent_scores)
    prior_avg = sum(prior_scores) / len(prior_scores)

    if prior_avg == 0:
        return None

    decline_pct = (prior_avg - recent_avg) / prior_avg * 100

    if decline_pct >= 20:
        return DecaySignal(
            satisfaction_trend="declining",
            decline_percentage=round(decline_pct, 1),
            window_size=window,
        )

    return None


# --- Health score computation ---


async def compute_health_score(
    db: AsyncSession,
    user_id: int,
) -> RuntimeHealthScore:
    """Compute composite runtime health score from all detection signals.

    Score formula:
    health = base(0.8)
        + diversity_bonus(0.0-0.2)
        - loop_penalty(0.0-0.3)
        - recurrence_penalty(0.0-0.2)
        - cascade_penalty(0.0-0.3)
        - decay_penalty(0.0-0.2)
    Clamped to [0.0, 1.0].
    """
    # Run all detectors
    loops = await detect_recommendation_loops(db, user_id)
    recurrence = await detect_emotional_recurrence(db, user_id)
    cascade = await detect_fatigue_cascade(db, user_id)
    decay = await detect_motivation_decay(db, user_id)

    # Compute diversity entropy for bonus
    try:
        from app.services.runtime.freshness import compute_diversity_entropy, _get_recent_activity_types
        activity_types = await _get_recent_activity_types(db, user_id)
        diversity_entropy = compute_diversity_entropy(activity_types)
    except Exception:
        diversity_entropy = 0.5

    # Base score
    score = 0.8

    # Diversity bonus
    score += diversity_entropy * 0.2

    # Penalties
    degradation_signals: list[str] = []

    if loops:
        worst_loop = max(loops, key=lambda l: l.session_count)
        penalty = min(worst_loop.session_count / 5 * 0.3, 0.3)
        score -= penalty
        degradation_signals.append(f"recommendation_loop:{worst_loop.archetype}")

    if recurrence:
        score -= 0.2
        degradation_signals.append(f"emotional_recurrence:{recurrence.emotion}")

    if cascade:
        score -= 0.3
        degradation_signals.append("fatigue_cascade")

    if decay:
        penalty = min(decay.decline_percentage / 100 * 0.2, 0.2)
        score -= penalty
        degradation_signals.append(f"motivation_decay:{decay.decline_percentage}%")

    # Clamp
    score = max(0.0, min(1.0, score))

    health = RuntimeHealthScore(
        health_score=round(score, 4),
        degradation_signals=degradation_signals,
        recommendation_loops=loops,
        emotional_recurrence=recurrence,
        fatigue_cascade=cascade,
        motivation_decay=decay,
        diversity_entropy=round(diversity_entropy, 4),
        is_healthy=score >= 0.7 and len(degradation_signals) == 0,
    )

    logger.info(
        "observatory.health_computed",
        user_id=user_id,
        health_score=health.health_score,
        is_healthy=health.is_healthy,
        signals=degradation_signals,
    )

    return health


# --- Directive resolution ---


def _resolve_directives(signals: list[str]) -> list[dict]:
    """Map degradation signal strings to RemediationDirective-like dicts.

    Each signal string is prefixed with a known category
    (e.g. "recommendation_loop:...", "emotional_recurrence:...").
    """
    directives: list[dict] = []
    seen_actions: set[str] = set()

    for sig in signals:
        directive: dict | None = None

        if sig.startswith("recommendation_loop"):
            directive = {"action": "increase_novelty_boost", "target": "novelty_weight"}
        elif sig.startswith("emotional_recurrence"):
            directive = {"action": "increase_recovery_support", "target": "recovery_pattern"}
        elif sig.startswith("fatigue_cascade"):
            directive = {"action": "reduce_intervention_frequency", "target": "intervention_cooldown"}
        elif sig.startswith("motivation_decay"):
            directive = {"action": "increase_exploration", "target": "diversity_boost"}

        if directive and directive["action"] not in seen_actions:
            seen_actions.add(directive["action"])
            directives.append(directive)

    return directives


# --- Test harness (gated by GO_NOW_TEST_HOOKS=1) ---


class ObservatoryTestHarness:
    """Testing aid for RuntimeObservatoryService.

    Only active when the environment variable GO_NOW_TEST_HOOKS is set to "1".
    When inactive, all methods are no-ops that return safe defaults.
    """

    _injected_scenarios: dict[int, list] = {}
    _metrics: dict[int, dict] = {}

    def __init__(self) -> None:
        self._active = os.environ.get("GO_NOW_TEST_HOOKS") == "1"

    def inject_scenario(
        self,
        user_id: int,
        scenario_type: str,
        params: dict,
    ) -> None:
        """Store a scenario injection for the given user.

        scenario_type should match a detector category:
        "loop", "recurrence", "cascade", or "decay".
        """
        if not self._active:
            return

        self._injected_scenarios.setdefault(user_id, []).append(
            {"type": scenario_type, "params": params}
        )
        self._ensure_metrics(user_id)

    def reset_state(self, user_id: int) -> None:
        """Clear injected scenarios and metrics for a user."""
        if not self._active:
            return

        self._injected_scenarios.pop(user_id, None)
        self._metrics.pop(user_id, None)

    def get_metrics(self, user_id: int) -> dict:
        """Return accumulated counters for the given user.

        Returns a dict with keys:
        - health_score: last computed health score (float or None)
        - degradation_signal_count: total degradation signals observed
        - remediation_directive_count: total remediation directives generated
        - audit_entry_count: total scenario injections made
        """
        self._ensure_metrics(user_id)
        return dict(self._metrics[user_id])

    # --- internal helpers ---

    def _ensure_metrics(self, user_id: int) -> None:
        if user_id not in self._metrics:
            self._metrics[user_id] = {
                "health_score": None,
                "degradation_signal_count": 0,
                "remediation_directive_count": 0,
                "audit_entry_count": 0,
            }

    def record_health_computation(
        self,
        user_id: int,
        health: RuntimeHealthScore,
    ) -> None:
        """Record metrics from a health score computation (called by tests)."""
        if not self._active:
            return

        self._ensure_metrics(user_id)
        m = self._metrics[user_id]
        m["health_score"] = health.health_score
        m["degradation_signal_count"] += len(health.degradation_signals)
        directives = _resolve_directives(health.degradation_signals)
        m["remediation_directive_count"] += len(directives)
        m["audit_entry_count"] += 1

    def get_injected_scenarios(self, user_id: int) -> list:
        """Return the list of injected scenarios for a user (read-only)."""
        if not self._active:
            return []
        return list(self._injected_scenarios.get(user_id, []))
