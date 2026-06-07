"""Circulation stage: scene resolution.

Resolves scene candidates from emotion analysis output.
Inserts between scenario_reasoning and recommendation_generation.
Failure: log error, set scene_resolution to null, continue.
"""
from __future__ import annotations

from typing import Any

import structlog

logger = structlog.get_logger(__name__)


async def scene_resolution_stage(
    job: Any,
    context: dict[str, Any],
) -> Any:
    """Resolve scene candidates from emotion tags and intensity.

    Reads from context:
        - emotion_tags: list of emotion labels
        - emotion_intensity: float (0-10)
        - emotion_clarity: float (0-1) or None

    Writes to context:
        - scene_resolution: SceneResolutionResult or None
    """
    from app.services.scene_resolution import SceneResolutionService
    from app.db.session import AsyncSessionLocal

    emotion_tags = context.get("emotion_tags", [])
    intensity = context.get("emotion_intensity", 5.0)
    clarity = context.get("emotion_clarity")

    if not emotion_tags:
        logger.debug(
            "scene_resolution.no_emotion_tags",
            job_id=getattr(job, "job_id", "unknown")[:8],
        )
        context["scene_resolution"] = None
        return None

    try:
        async with AsyncSessionLocal() as db:
            service = SceneResolutionService(db)
            result = await service.resolve(
                emotion_tags=emotion_tags,
                intensity=intensity,
                emotion_clarity=clarity,
            )
            context["scene_resolution"] = result

            logger.info(
                "scene_resolution.completed",
                job_id=getattr(job, "job_id", "unknown")[:8],
                top_scene=(
                    result.candidates[0].scene_id if result.candidates else None
                ),
                candidate_count=len(result.candidates),
                low_confidence=result.low_confidence,
            )

            return result

    except Exception as e:
        logger.error(
            "scene_resolution.failed",
            job_id=getattr(job, "job_id", "unknown")[:8],
            error=str(e),
        )
        context["scene_resolution"] = None
        return None
