"""ScenePlaceMatcher — 基于场景的地点匹配引擎。

Scores real places against a resolved scene using:
match_score = scene_affinity × atmosphere_fit × distance_decay × preference_adjustment

Each component is inspectable for explainability.

When USE_ESM_SCORER env var is "true", also runs EmotionSpaceScorer in shadow mode
and logs comparison for validation before full cutover.
"""

from __future__ import annotations

import os

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.category_affordance_mapping import SCENE_REQUIRED_ATMOSPHERE
from app.models.discovery.place import Place
from app.repositories.place_scene import PlaceSceneRepository
from app.schemas.place_scene import PlaceMatchResult

logger = structlog.get_logger(__name__)

MIN_SCORE_THRESHOLD = 0.2
DEFAULT_PREFERENCE_ADJUSTMENT = 1.0
MAX_RESULTS = 5

_PRICE_LEVEL_MAP = {"$": 1, "$$": 2, "$$$": 3, "$$$$": 4}
_INDOOR_PLACE_TYPES = {"cafe", "library", "museum", "cinema", "mall", "restaurant", "bar", "bookstore", "gallery"}
_OUTDOOR_PLACE_TYPES = {"park", "garden", "plaza", "riverfront", "lake", "trail", "square", "pier"}


def _price_level_numeric(price_level: str | None) -> int:
    if not price_level:
        return 2
    return _PRICE_LEVEL_MAP.get(price_level, 2)


def _weather_suitability_score(place_type: str | None) -> float:
    if not place_type:
        return 0.6
    pt = place_type.lower()
    if any(t in pt for t in _INDOOR_PLACE_TYPES):
        return 0.9
    if any(t in pt for t in _OUTDOOR_PLACE_TYPES):
        return 0.5
    return 0.7


def _compute_atmosphere_fit(
    place_atmosphere: dict | None,
    scene_requirements: dict[str, list[str]],
) -> float:
    """Compute atmosphere fit by comparing place attrs against scene requirements.

    Returns proportion of matched attributes (0.0 - 1.0).
    """
    if not place_atmosphere or not scene_requirements:
        return 0.5  # Neutral when no data

    total_attrs = 0
    matched_attrs = 0

    for attr_name, allowed_values in scene_requirements.items():
        place_value = place_atmosphere.get(attr_name)
        if place_value is not None:
            total_attrs += 1
            if place_value in allowed_values:
                matched_attrs += 1

    if total_attrs == 0:
        return 0.5  # No attributes to compare

    return matched_attrs / total_attrs


def _compute_distance_decay(
    distance_km: float,
    decay_factor: float = 0.3,
) -> float:
    """Compute distance decay: closer places get higher scores.

    Uses exponential decay: score = e^(-decay_factor * distance_km)
    """
    import math
    return math.exp(-decay_factor * distance_km)


class ScenePlaceMatcher:
    """Match real places to a resolved scene."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self._place_scene_repo = PlaceSceneRepository(db)

    async def match(
        self,
        *,
        scene_id: str,
        user_lat: float | None = None,
        user_lng: float | None = None,
        radius_km: float = 3.0,
        limit: int = MAX_RESULTS,
        preference_adjustment: float = DEFAULT_PREFERENCE_ADJUSTMENT,
        exclude_place_ids: set[int] | None = None,
    ) -> list[PlaceMatchResult]:
        """Find and rank places that match the given scene.

        Args:
            scene_id: Target scene identifier.
            user_lat: User latitude for distance calculation.
            user_lng: User longitude for distance calculation.
            radius_km: Search radius in kilometers.
            limit: Maximum results to return (capped at 10).
            preference_adjustment: Multiplier from preference learning (0.5-1.5).
            exclude_place_ids: Place IDs to exclude from results.

        Returns:
            Ranked list of PlaceMatchResult.
        """
        limit = min(limit, 10)  # hard cap at 10
        exclude = exclude_place_ids or set()
        # Get all place-scene associations for this scene
        associations = await self._place_scene_repo.find_by_scene(scene_id)
        if not associations:
            logger.debug("scene_place_match.no_associations", scene_id=scene_id)
            return []

        results: list[PlaceMatchResult] = []
        scene_atmosphere = SCENE_REQUIRED_ATMOSPHERE.get(scene_id, {})

        for assoc in associations:
            # Skip excluded places
            if assoc.place_id in exclude:
                continue

            # Fetch place details
            from sqlalchemy import select
            result = await self.db.execute(
                select(Place).where(Place.id == assoc.place_id)
            )
            place = result.scalar_one_or_none()
            if not place:
                continue

            # Compute distance if user location available
            distance_km = 0.0
            if user_lat is not None and user_lng is not None:
                distance_km = _haversine_distance(
                    user_lat, user_lng, place.latitude, place.longitude
                )
                if distance_km > radius_km:
                    continue

            # Compute score components
            scene_affinity = assoc.affinity
            atmosphere_fit = _compute_atmosphere_fit(
                place_atmosphere=_get_place_atmosphere(place),
                scene_requirements=scene_atmosphere,
            )
            distance_decay = _compute_distance_decay(distance_km)
            pref_adj = max(0.5, min(1.5, preference_adjustment))

            match_score = scene_affinity * atmosphere_fit * distance_decay * pref_adj
            match_score = min(1.0, match_score)

            if match_score >= MIN_SCORE_THRESHOLD:
                results.append(PlaceMatchResult(
                    place_id=place.id,
                    public_id=str(place.public_id),
                    place_name=place.name,
                    scene_id=scene_id,
                    match_score=round(match_score, 3),
                    score_breakdown={
                        "scene_affinity": round(scene_affinity, 3),
                        "atmosphere_fit": round(atmosphere_fit, 3),
                        "distance_decay": round(distance_decay, 3),
                        "preference_adjustment": round(pref_adj, 3),
                        "price_level": _price_level_numeric(place.price_level),
                        "weather_suitability": _weather_suitability_score(place.place_type),
                    },
                    latitude=place.latitude,
                    longitude=place.longitude,
                    address=place.address,
                    place_type=place.place_type,
                ))

        # Sort by match_score descending
        results.sort(key=lambda r: r.match_score, reverse=True)
        top_results = results[:limit]

        # ESM shadow mode: run EmotionSpaceScorer alongside and log comparison
        if os.environ.get("USE_ESM_SCORER", "").lower() == "true" and top_results:
            try:
                from app.services.emotion_space_scorer import EmotionSpaceScorer
                esm = EmotionSpaceScorer()
                scene_reqs = list(scene_atmosphere.get("atmosphere", []))
                esm_candidates = []
                for r in top_results:
                    esm_candidates.append({
                        "place_id": r.place_id,
                        "place_name": r.place_name,
                        "coordinates": (r.latitude, r.longitude),
                        "place_scenes_affinity": r.score_breakdown.get("scene_affinity", 0.5),
                        "has_emotion_labels": True,
                        "scene_atmosphere_requirements": scene_reqs if scene_reqs else None,
                        "distance_km": r.score_breakdown.get("distance_decay", 1.0),
                    })
                esm_results = esm.score_candidates(esm_candidates, limit=limit)
                for old, new in zip(top_results, esm_results):
                    logger.info("esm_shadow_comparison",
                                scene_id=scene_id, place_id=old.place_id,
                                old_score=old.match_score, esm_score=new.recommendation_score,
                                delta=round(new.recommendation_score - old.match_score, 4))
            except Exception as e:
                logger.warning("esm_shadow_failed", error=str(e))

        return top_results


def _haversine_distance(
    lat1: float, lng1: float, lat2: float, lng2: float
) -> float:
    """Compute haversine distance between two points in km."""
    import math
    R = 6371.0  # Earth radius in km
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = (math.sin(dlat / 2) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         math.sin(dlng / 2) ** 2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


def _get_place_atmosphere(place: Place) -> dict | None:
    """Extract atmosphere attributes from a place's emotions or direct fields."""
    # Try to get from PlaceEmotion contextual_attrs
    if place.emotions:
        for emotion in place.emotions:
            if emotion.contextual_attrs:
                return emotion.contextual_attrs
    return None
