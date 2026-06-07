"""RecommendationReplayService — full recommendation lifecycle replay.

Assembles data from existing tables (EmotionAnalysis, UserBehaviorState,
BehaviorPolicyLog, Recommendation, RecommendationFeedback) via session_id
for debugging, observability, and runtime audits.

This is a READ-ONLY service — no writes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

logger = structlog.get_logger(__name__)


@dataclass
class ReplayData:
    """Complete recommendation lifecycle replay for a session."""

    session_id: int
    user_id: int | None = None

    # Emotion analysis
    primary_emotion: str | None = None
    secondary_emotion: str | None = None
    emotion_intensity: float | None = None
    emotion_confidence: float | None = None

    # Behavior state snapshot
    behavior_state: str | None = None
    momentum: float | None = None
    resistance_level: float | None = None
    activation_capacity: float | None = None
    fatigue_level: float | None = None
    success_signal: float | None = None

    # Intervention policy
    policy: str | None = None
    policy_source: str | None = None
    strength: float | None = None

    # Scoring breakdown
    scoring_components: dict = field(default_factory=dict)

    # Freshness adjustment
    freshness_repetition_penalty: float | None = None
    freshness_diversity_boost: float | None = None
    freshness_novelty_weight: float | None = None
    freshness_score: float | None = None

    # Recommendation items
    recommendation_items: list[dict] = field(default_factory=list)

    # Feedback outcome
    went_outcome: bool | None = None
    satisfaction: int | None = None
    mood_after: str | None = None
    feedback_at: str | None = None

    # Pipeline metadata
    pipeline_path: str | None = None
    strategy_used: str | None = None
    total_items: int = 0


async def assemble_replay(
    db: AsyncSession,
    session_id: int,
) -> ReplayData | None:
    """Assemble full recommendation lifecycle replay for a session.

    Returns ReplayData or None if session not found.
    """
    from app.models.emotion.emotion_session import EmotionSession
    from app.models.emotion.emotion_analysis import EmotionAnalysis
    from app.models.behavior.behavior_policy_log import BehaviorPolicyLog
    from app.models import Recommendation

    # 1. Get session
    session_result = await db.execute(
        select(EmotionSession).where(EmotionSession.id == session_id)
    )
    session = session_result.scalar_one_or_none()

    if session is None:
        return None

    replay = ReplayData(
        session_id=session_id,
        user_id=getattr(session, "user_id", None),
    )

    # 2. Emotion analysis
    ea_result = await db.execute(
        select(EmotionAnalysis).where(EmotionAnalysis.session_id == session_id)
    )
    ea = ea_result.scalar_one_or_none()
    if ea:
        replay.primary_emotion = ea.primary_emotion
        replay.secondary_emotion = ea.secondary_emotion
        replay.emotion_intensity = ea.intensity
        replay.emotion_confidence = ea.confidence

    # 3. Behavior policy log (includes behavior state snapshot + policy)
    bp_result = await db.execute(
        select(BehaviorPolicyLog)
        .where(BehaviorPolicyLog.session_id == session_id)
        .limit(1)
    )
    bp = bp_result.scalar_one_or_none()
    if bp:
        replay.behavior_state = bp.behavior_state
        replay.momentum = bp.momentum
        replay.resistance_level = bp.resistance_level
        replay.activation_capacity = bp.activation_capacity
        replay.fatigue_level = bp.fatigue_level
        replay.success_signal = bp.success_signal
        replay.policy = bp.policy
        replay.policy_source = bp.policy_source
        replay.strength = bp.strength
        replay.pipeline_path = bp.pipeline_path

    # 4. Recommendation + items
    rec_result = await db.execute(
        select(Recommendation)
        .options(joinedload(Recommendation.items))
        .where(Recommendation.session_id == session_id)
        .limit(1)
    )
    rec = rec_result.unique().scalar_one_or_none()
    if rec:
        replay.went_outcome = rec.went_outcome
        replay.satisfaction = rec.satisfaction
        replay.mood_after = rec.mood_after
        replay.feedback_at = rec.feedback_at.isoformat() if rec.feedback_at else None
        replay.strategy_used = rec.strategy_used
        replay.total_items = rec.total_items

        for item in (rec.items or []):
            meta = item.metadata_ or {}
            replay.recommendation_items.append({
                "ranking_position": item.ranking_position,
                "emotion_match_score": item.emotion_match_score,
                "scenario_fit_score": item.scenario_fit_score,
                "confidence": item.confidence,
                "location_name": meta.get("location_name"),
                "activity_type": meta.get("activity_type"),
                "space_archetype": meta.get("space_archetype"),
                "scoring_breakdown": meta.get("arch_scores", {}),
            })

            # Extract scoring breakdown from first item
            if not replay.scoring_components and meta.get("arch_scores"):
                replay.scoring_components = meta["arch_scores"]

    # 5. Freshness adjustment (from freshness_adjustments table)
    try:
        from app.models.runtime.freshness_adjustment import FreshnessAdjustmentRecord
        fa_result = await db.execute(
            select(FreshnessAdjustmentRecord)
            .where(FreshnessAdjustmentRecord.session_id == session_id)
            .limit(1)
        )
        fa = fa_result.scalar_one_or_none()
        if fa:
            replay.freshness_repetition_penalty = fa.repetition_penalty
            replay.freshness_diversity_boost = fa.diversity_boost
            replay.freshness_novelty_weight = fa.novelty_weight
            replay.freshness_score = fa.freshness_score
    except Exception:
        pass  # freshness_adjustments table may not exist yet

    logger.info(
        "replay.assembled",
        session_id=session_id,
        has_emotion=ea is not None,
        has_policy=bp is not None,
        has_recommendation=rec is not None,
    )

    return replay
