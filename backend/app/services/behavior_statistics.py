"""Behavior statistics — minimal emotion→scenario success rate aggregation.

This is NOT a learning system. It computes a single statistic:
  emotion → scenario → success_rate

Success = went_out == true AND satisfaction >= 4.

Used only for scoring boost and debugging insight.
"""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Recommendation
from app.models.emotion.emotion_analysis import EmotionAnalysis
from app.models.emotion.scenario import Scenario

MIN_ATTEMPTS = 10


async def get_success_rate(
    db: AsyncSession,
    *,
    primary_emotion: str,
    scenario_type: str,
) -> float | None:
    """Compute success rate for an emotion→scenario pair.

    Returns success_rate (0.0-1.0) or None if insufficient data.
    """
    query = (
        select(
            func.count().label("total"),
            func.count().filter(
                Recommendation.went_outcome == True,  # noqa: E712
                Recommendation.satisfaction >= 4,
            ).label("successes"),
        )
        .join(EmotionAnalysis, EmotionAnalysis.session_id == Recommendation.session_id)
        .join(Scenario, Scenario.session_id == Recommendation.session_id)
        .where(
            EmotionAnalysis.primary_emotion == primary_emotion,
            Scenario.scenario_type == scenario_type,
            Recommendation.feedback_status == "completed",
        )
    )

    result = await db.execute(query)
    row = result.one()

    if row.total < MIN_ATTEMPTS:
        return None

    return row.successes / row.total if row.total > 0 else None
