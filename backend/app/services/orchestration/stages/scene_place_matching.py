"""Circulation stage: scene-place matching.

Matches resolved scenes to real places using ScenePlaceMatcher.
Reads scene_resolution from context, writes scene_place_matches.
Failure: log error, set matches to empty, continue.
"""
from __future__ import annotations

from typing import Any

import structlog

logger = structlog.get_logger(__name__)


async def scene_place_matching_stage(
    job: Any,
    context: dict[str, Any],
) -> Any:
    """Match resolved scenes to real nearby places.

    Reads from context:
        - scene_resolution: SceneResolutionResult or None
        - user_lat: float or None
        - user_lng: float or None

    Writes to context:
        - scene_place_matches: list of PlaceMatchResult or None
    """
    from app.services.scene_place_matcher import ScenePlaceMatcher
    from app.db.session import AsyncSessionLocal

    scene_resolution = context.get("scene_resolution")
    user_lat = context.get("user_lat")
    user_lng = context.get("user_lng")

    if not scene_resolution or not scene_resolution.candidates:
        logger.debug(
            "scene_place_matching.no_scene_resolution",
            job_id=getattr(job, "job_id", "unknown")[:8],
        )
        context["scene_place_matches"] = None
        return None

    top_scene = scene_resolution.candidates[0]

    try:
        async with AsyncSessionLocal() as db:
            matcher = ScenePlaceMatcher(db)
            matches = await matcher.match(
                scene_id=top_scene.scene_id,
                user_lat=user_lat,
                user_lng=user_lng,
                radius_km=3.0,
                limit=3,
            )
            context["scene_place_matches"] = matches

            logger.info(
                "scene_place_matching.completed",
                job_id=getattr(job, "job_id", "unknown")[:8],
                scene_id=top_scene.scene_id,
                match_count=len(matches),
            )

            return matches

    except Exception as e:
        logger.error(
            "scene_place_matching.failed",
            job_id=getattr(job, "job_id", "unknown")[:8],
            error=str(e),
        )
        context["scene_place_matches"] = None
        return None
