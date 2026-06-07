"""RecommendationFreshnessService — anti-repetition and diversity engine.

Computes repetition scores, diversity entropy (Shannon), and novelty elasticity
from user behavior history. Outputs FreshnessAdjustment for ScoringService.

This is a READ-ONLY service — no side effects, no DB writes.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta

import structlog
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)

# --- Configuration ---

REPETITION_WINDOW_SESSIONS = 5
DIVERSITY_WINDOW_SESSIONS = 10
NOVELTY_WINDOW_SESSIONS = 20
COLD_START_MIN_SESSIONS = 3

# Freshness bounds
REPETITION_PENALTY_MAX = 0.15
DIVERSITY_BOOST_MAX = 0.15
NOVELTY_WEIGHT_MAX = 0.10


@dataclass
class FreshnessAdjustment:
    """Output of FreshnessService for ScoringService consumption."""

    repetition_penalty: float
    diversity_boost: float
    novelty_weight: float
    freshness_score: float

    # Diagnostic detail (not used by ScoringService, useful for replay/logging)
    repetition_score: float = 0.0
    diversity_entropy: float = 0.0
    novelty_elasticity: float = 0.0


# --- Pure computation functions ---


def _shannon_entropy(counts: list[int]) -> float:
    """Compute normalized Shannon entropy for a list of category counts.

    Returns 0.0-1.0 where 1.0 = perfectly uniform distribution.
    """
    total = sum(counts)
    if total == 0 or len(counts) <= 1:
        return 0.0

    entropy = 0.0
    for count in counts:
        if count > 0:
            p = count / total
            entropy -= p * math.log2(p)

    # Normalize by max possible entropy (log2 of number of categories)
    max_entropy = math.log2(len(counts))
    return entropy / max_entropy if max_entropy > 0 else 0.0


def compute_repetition_score(
    activity_types: list[str],
    target_type: str,
    window: int = REPETITION_WINDOW_SESSIONS,
) -> float:
    """Compute repetition score for a target activity_type.

    Returns 0.0-1.0 where higher = more repetitive.
    """
    if not activity_types:
        return 0.0

    recent = activity_types[-window:]
    if not recent:
        return 0.0

    count = sum(1 for at in recent if at == target_type)
    return count / len(recent)


def compute_diversity_entropy(
    activity_types: list[str],
    window: int = DIVERSITY_WINDOW_SESSIONS,
) -> float:
    """Compute normalized Shannon entropy over activity_type distribution.

    Returns 0.0-1.0 where 1.0 = perfectly diverse.
    """
    if not activity_types:
        return 0.0

    recent = activity_types[-window:]
    if not recent:
        return 0.0

    type_counts: dict[str, int] = {}
    for at in recent:
        type_counts[at] = type_counts.get(at, 0) + 1

    return _shannon_entropy(list(type_counts.values()))


def compute_novelty_elasticity(
    accepted_types: list[str],
    rejected_types: list[str],
) -> float:
    """Compute novelty elasticity — ratio of new types accepted vs rejected.

    Returns 0.0-1.0 where higher = user accepts novel types more than rejects.
    """
    accepted_distinct = set(accepted_types)
    rejected_distinct = set(rejected_types)
    all_new = accepted_distinct | rejected_distinct

    if not all_new:
        return 0.5  # neutral default

    accepted_count = len(accepted_distinct & all_new)
    return accepted_count / len(all_new)


# --- DB query helpers ---


async def _get_recent_activity_types(
    db: AsyncSession,
    user_id: int,
    limit: int = DIVERSITY_WINDOW_SESSIONS,
) -> list[str]:
    """Query recent activity_types from completed recommendation items.

    Returns activity_types in chronological order (oldest first).
    """
    from app.models import Recommendation, RecommendationItem
    from app.enums import FeedbackStatus

    result = await db.execute(
        select(RecommendationItem)
        .join(Recommendation, RecommendationItem.recommendation_id == Recommendation.id)
        .where(
            Recommendation.user_id == user_id,
            Recommendation.went_outcome == True,  # noqa: E712
            Recommendation.feedback_status == FeedbackStatus.COMPLETED,
        )
        .order_by(Recommendation.created_at.desc())
        .limit(limit * 3)
    )
    items = result.scalars().all()

    # Deduplicate by recommendation (session) — take first item per recommendation
    seen_recs: set[int] = set()
    activity_types: list[str] = []
    for item in items:
        if item.recommendation_id not in seen_recs:
            seen_recs.add(item.recommendation_id)
            meta = item.metadata_ or {}
            at = meta.get("activity_type", "unknown")
            activity_types.append(at)
            if len(activity_types) >= limit:
                break

    # Reverse to chronological order (oldest first)
    activity_types.reverse()
    return activity_types


async def _get_novelty_data(
    db: AsyncSession,
    user_id: int,
    limit: int = NOVELTY_WINDOW_SESSIONS,
) -> tuple[list[str], list[str]]:
    """Query accepted and rejected activity_types for novelty elasticity."""
    from app.models import Recommendation, RecommendationItem
    from app.enums import FeedbackStatus

    accepted_result = await db.execute(
        select(RecommendationItem)
        .join(Recommendation, RecommendationItem.recommendation_id == Recommendation.id)
        .where(
            Recommendation.user_id == user_id,
            Recommendation.went_outcome == True,  # noqa: E712
            Recommendation.feedback_status == FeedbackStatus.COMPLETED,
        )
        .order_by(Recommendation.created_at.desc())
        .limit(limit)
    )
    accepted_items = accepted_result.scalars().all()

    rejected_result = await db.execute(
        select(RecommendationItem)
        .join(Recommendation, RecommendationItem.recommendation_id == Recommendation.id)
        .where(
            Recommendation.user_id == user_id,
            Recommendation.went_outcome == False,  # noqa: E712
            Recommendation.feedback_status == FeedbackStatus.COMPLETED,
        )
        .order_by(Recommendation.created_at.desc())
        .limit(limit)
    )
    rejected_items = rejected_result.scalars().all()

    def _extract_types(items) -> list[str]:
        seen_recs: set[int] = set()
        types: list[str] = []
        for item in items:
            if item.recommendation_id not in seen_recs:
                seen_recs.add(item.recommendation_id)
                meta = item.metadata_ or {}
                types.append(meta.get("activity_type", "unknown"))
        return types

    return _extract_types(accepted_items), _extract_types(rejected_items)


async def _get_outing_count(db: AsyncSession, user_id: int) -> int:
    """Count completed outings for cold-start check."""
    from app.models import Recommendation
    from app.enums import FeedbackStatus

    result = await db.execute(
        select(func.count(Recommendation.id)).where(
            Recommendation.user_id == user_id,
            Recommendation.went_outcome == True,  # noqa: E712
            Recommendation.feedback_status == FeedbackStatus.COMPLETED,
        )
    )
    return result.scalar_one() or 0


# --- Main public API ---


async def compute_freshness_adjustment(
    db: AsyncSession,
    user_id: int,
    candidate_activity_types: list[str] | None = None,
) -> FreshnessAdjustment:
    """Compute freshness adjustment for ScoringService.

    Args:
        db: Async database session
        user_id: Target user
        candidate_activity_types: Activity types of current candidates
            (used for repetition scoring of specific types)

    Returns:
        FreshnessAdjustment with all computed signals
    """
    # Cold start: no adjustment
    outing_count = await _get_outing_count(db, user_id)
    if outing_count < COLD_START_MIN_SESSIONS:
        logger.info(
            "freshness.cold_start",
            user_id=user_id,
            outing_count=outing_count,
        )
        return FreshnessAdjustment(
            repetition_penalty=0.0,
            diversity_boost=0.0,
            novelty_weight=0.0,
            freshness_score=0.8,
        )

    # Get recent activity types
    activity_types = await _get_recent_activity_types(db, user_id)

    # 1. Repetition score: max across candidate types
    repetition_score = 0.0
    if candidate_activity_types and activity_types:
        for at in candidate_activity_types:
            score = compute_repetition_score(activity_types, at)
            repetition_score = max(repetition_score, score)

    # 2. Diversity entropy
    diversity_entropy = compute_diversity_entropy(activity_types)

    # 3. Novelty elasticity
    accepted, rejected = await _get_novelty_data(db, user_id)
    novelty_elasticity = compute_novelty_elasticity(accepted, rejected)

    # 4. Compute adjustments
    repetition_penalty = 0.0
    if repetition_score >= 0.6:
        repetition_penalty = min(
            (repetition_score - 0.6) / 0.4 * REPETITION_PENALTY_MAX,
            REPETITION_PENALTY_MAX,
        )

    diversity_boost = 0.0
    if diversity_entropy <= 0.4:
        diversity_boost = min(
            (0.4 - diversity_entropy) / 0.4 * DIVERSITY_BOOST_MAX,
            DIVERSITY_BOOST_MAX,
        )

    novelty_weight = novelty_elasticity * NOVELTY_WEIGHT_MAX

    # Freshness score: composite health indicator
    freshness_score = (
        0.4 * diversity_entropy
        + 0.3 * novelty_elasticity
        + 0.3 * (1.0 - repetition_score)
    )

    adjustment = FreshnessAdjustment(
        repetition_penalty=round(repetition_penalty, 4),
        diversity_boost=round(diversity_boost, 4),
        novelty_weight=round(novelty_weight, 4),
        freshness_score=round(max(0.0, min(1.0, freshness_score)), 4),
        repetition_score=round(repetition_score, 4),
        diversity_entropy=round(diversity_entropy, 4),
        novelty_elasticity=round(novelty_elasticity, 4),
    )

    logger.info(
        "freshness.computed",
        user_id=user_id,
        repetition_score=adjustment.repetition_score,
        diversity_entropy=adjustment.diversity_entropy,
        novelty_elasticity=adjustment.novelty_elasticity,
        penalty=adjustment.repetition_penalty,
        boost=adjustment.diversity_boost,
        freshness=adjustment.freshness_score,
    )

    return adjustment
