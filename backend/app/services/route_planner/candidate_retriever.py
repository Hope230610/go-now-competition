"""CandidateRetriever — fetches candidate POIs for each stop type.

Bridges the stop-scene mapping with ScenePlaceMatcher to provide
a candidate pool for the RouteBuilder. Supports filtering by
opening hours, weather suitability, and price budget.
Integrates Emotion Space Map for emotion-enriched candidates.
"""

from __future__ import annotations

import os
from datetime import datetime

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.route import ConstraintSet
from app.schemas.place_scene import PlaceMatchResult
from app.services.price_normalizer import budget_to_price_levels, price_match_score
from app.services.scene_place_matcher import ScenePlaceMatcher
from app.services.route_planner.stop_scene_mapping import get_scene_ids_for_stop
from app.services.route_planner.scene_profile import SCENE_PROFILES

logger = structlog.get_logger(__name__)

CANDIDATES_PER_STOP = 5
ENABLE_EMOTION_MAP = os.environ.get("ENABLE_EMOTION_MAP_SCORING", "true").lower() == "true"

# Day-of-week mapping for open_hours keys
_DOW_KEYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def _parse_open_hours(
    open_hours: dict | None,
    departure_time: datetime | None,
) -> tuple[bool, bool]:
    """Check if a place is open at the expected arrival time.

    Returns:
        (is_open, closing_soon): Whether the place is open and whether
        it closes within 30 minutes.
    """
    if not open_hours or not departure_time:
        return True, False  # Assume open if no data

    dow = _DOW_KEYS[departure_time.weekday()]
    hours_str = open_hours.get(dow)
    if not hours_str:
        return True, False  # No hours for this day → assume open

    # Parse "09:00-22:00" format
    try:
        parts = hours_str.split("-")
        if len(parts) != 2:
            return True, False
        open_h, open_m = map(int, parts[0].split(":"))
        close_h, close_m = map(int, parts[1].split(":"))
        open_minutes = open_h * 60 + open_m
        close_minutes = close_h * 60 + close_m
        current_minutes = departure_time.hour * 60 + departure_time.minute

        if current_minutes < open_minutes or current_minutes >= close_minutes:
            return False, False  # Closed

        closing_soon = (close_minutes - current_minutes) <= 30
        return True, closing_soon

    except (ValueError, IndexError):
        return True, False  # Parse error → assume open


def _weather_matches(
    weather_suitability: list | None,
    current_weather: str | None,
) -> bool:
    """Check if weather is suitable for a scene.

    Returns True if suitable, False if not.
    """
    if not weather_suitability or not current_weather:
        return True  # No data → assume suitable

    if "any" in weather_suitability:
        return True

    return current_weather in weather_suitability


class CandidateRetriever:
    """Retrieve candidate POIs for each stop type in a recovery sequence."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self._matcher = ScenePlaceMatcher(db)
        self._emotion_profiles: dict[str, dict] | None = None

    async def _load_emotion_profiles(self) -> dict[str, dict]:
        """Load all place_emotion_profiles into a lookup dict keyed by place_id."""
        if self._emotion_profiles is not None:
            return self._emotion_profiles

        if not ENABLE_EMOTION_MAP:
            self._emotion_profiles = {}
            return self._emotion_profiles

        try:
            from app.models.route import PlaceEmotionProfile
            stmt = select(PlaceEmotionProfile)
            result = await self.db.execute(stmt)
            rows = result.scalars().all()
            self._emotion_profiles = {
                row.place_id: {
                    "emotion_scores": row.emotion_scores or {},
                    "recovery_scores": row.recovery_scores or {},
                    "scene_tags": row.scene_tags or [],
                    "confidence": row.confidence or 0.5,
                }
                for row in rows
            }
            logger.info(
                "Emotion Space Map loaded: %d profiles", len(self._emotion_profiles),
            )
        except Exception as e:
            logger.warning("Failed to load emotion profiles: %s", e)
            self._emotion_profiles = {}

        return self._emotion_profiles

    def _get_scene_fallback(self, scene_id: str) -> dict:
        """Get SceneProfile-based fallback emotion scores for a scene."""
        profile = SCENE_PROFILES.get(scene_id)
        if not profile:
            return {}
        return {
            "quiet": profile.quiet,
            "social": profile.social,
            "recovery": profile.recovery,
            "novelty": profile.novelty,
            "energy": profile.energy,
            "nature": profile.nature,
            "foodie": profile.foodie,
            "creative": profile.creative,
        }

    async def retrieve_candidates(
        self,
        stop_types: list[str],
        user_lat: float,
        user_lng: float,
        constraints: ConstraintSet,
        departure_time: datetime | None = None,
        weather: str | None = None,
    ) -> dict[str, list[PlaceMatchResult]]:
        """Retrieve candidates for each stop type.

        Applies constraint filters:
        - Opening hours: hard filter (closed POIs excluded)
        - Weather: soft filter (unsuitable scenes get score * 0.3)
        - Budget: soft filter (mismatched price gets score penalty)

        Args:
            stop_types: Ordered list of stop types from recovery sequence.
            user_lat: User latitude.
            user_lng: User longitude.
            constraints: User constraints.
            departure_time: Planned departure time for open hours check.
            weather: Current weather for suitability check.

        Returns:
            Mapping of stop_type → list of candidate places.
        """
        # Estimate search radius from walking budget
        max_stops = max(len(stop_types), 1)
        radius_km = max(1.0, constraints.max_walking_distance_meters / max_stops / 1000)
        radius_km = min(radius_km, 10.0)  # cap at 10km

        results: dict[str, list[PlaceMatchResult]] = {}

        for stop_type in stop_types:
            scene_ids = get_scene_ids_for_stop(stop_type)
            all_candidates: list[PlaceMatchResult] = []

            for scene_id in scene_ids:
                try:
                    matches = await self._matcher.match(
                        scene_id=scene_id,
                        user_lat=user_lat,
                        user_lng=user_lng,
                        radius_km=radius_km,
                        limit=CANDIDATES_PER_STOP,
                    )
                    all_candidates.extend(matches)
                except Exception as e:
                    logger.warning(
                        "candidate_retrieval.scene_failed",
                        scene_id=scene_id,
                        error=str(e),
                    )

            # Deduplicate by place_id, keep highest score
            seen: dict[int, PlaceMatchResult] = {}
            for m in all_candidates:
                if m.place_id not in seen or m.match_score > seen[m.place_id].match_score:
                    seen[m.place_id] = m

            candidates = sorted(seen.values(), key=lambda x: x.match_score, reverse=True)

            # Apply constraint filters
            filtered = []
            for c in candidates:
                score = c.match_score

                # Business hours filter (hard) — exclude closed POIs
                if departure_time:
                    # Build a minimal open_hours dict from score_breakdown if available
                    open_hours_data = c.score_breakdown.get("open_hours") if c.score_breakdown else None
                    is_open, _ = _parse_open_hours(open_hours_data, departure_time)
                    if not is_open:
                        continue  # Skip closed POIs

                # Budget filter (soft)
                budget_level = getattr(constraints, 'budget_level', 'medium')
                if budget_level and budget_level != "medium":
                    price_lvl = c.score_breakdown.get("price_level") if c.score_breakdown else None
                    if price_lvl:
                        pms = price_match_score(price_lvl, budget_level)
                        score *= (0.5 + 0.5 * pms)  # 0.5-1.0 multiplier

                # Weather filter (soft)
                if weather:
                    weather_score = c.score_breakdown.get("weather_suitability") if c.score_breakdown else None
                    if weather_score is not None:
                        # weather_suitability is a numeric score (0-1)
                        # Low weather suitability + bad weather = penalty
                        if weather in ("rain", "snow", "storm") and weather_score < 0.7:
                            score *= 0.3

                c.match_score = score
                filtered.append(c)

            # Re-sort after adjustments
            filtered.sort(key=lambda x: x.match_score, reverse=True)
            candidates = filtered[:CANDIDATES_PER_STOP]

            if candidates:
                results[stop_type] = candidates
            else:
                logger.info(
                    "candidate_retrieval.no_candidates",
                    stop_type=stop_type,
                    scene_ids=scene_ids,
                )

        return results

    async def enrich_with_emotion_profiles(
        self,
        candidate_pool: dict[str, list],
    ) -> dict[str, list]:
        """Enrich UnifiedPOI candidates with emotion profile data.

        Looks up place_emotion_profiles for each candidate POI.
        Falls back to SceneProfile defaults for POIs without profiles.

        Args:
            candidate_pool: Mapping of scene_id → list of UnifiedPOI.

        Returns:
            Same pool with emotion_features populated on each UnifiedPOI.
        """
        if not ENABLE_EMOTION_MAP:
            return candidate_pool

        profiles = await self._load_emotion_profiles()
        enriched = 0
        total = 0

        for scene_id, pois in candidate_pool.items():
            for poi in pois:
                total += 1
                if poi.emotion_features is not None:
                    enriched += 1
                    continue

                profile_data = profiles.get(str(poi.id))
                if profile_data:
                    from app.services.poi_universe.models import PlaceEmotionData
                    poi.emotion_features = PlaceEmotionData(
                        emotion_scores=profile_data["emotion_scores"],
                        recovery_scores=profile_data["recovery_scores"],
                        scene_tags=profile_data["scene_tags"],
                        confidence=profile_data["confidence"],
                    )
                    enriched += 1
                else:
                    # SceneProfile fallback
                    fallback_scores = self._get_scene_fallback(poi.scene_id)
                    if fallback_scores:
                        from app.services.poi_universe.models import PlaceEmotionData
                        poi.emotion_features = PlaceEmotionData(
                            emotion_scores=fallback_scores,
                            confidence=0.3,
                        )

        if total > 0:
            logger.info(
                "Emotion enrichment: %d/%d POIs have emotion profiles",
                enriched, total,
            )

        return candidate_pool
