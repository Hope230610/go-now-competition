"""POI Retrieval Service — retrieves real-world places for recommendation grounding.

Two-tier retrieval:
  Tier 1: Seed cache (PlaceEmotion table) — instant, curated
  Tier 2: AmapClient live search — broad, real-time
  Tier 3: City fallback — curated real places when all else fails
"""

from __future__ import annotations

import math
import time
from typing import TYPE_CHECKING

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.poi_categories import (
    ARCHETYPE_TO_POI_CATEGORY,
    CITY_FALLBACK_PLACES,
)
from app.models.discovery.place import Place, PlaceEmotion
from app.schemas.poi import POICandidate

if TYPE_CHECKING:
    from app.services.poi_client import AmapClient

logger = structlog.get_logger(__name__)

# In-memory cache for Amap results: key -> (results, expiry)
_amap_cache: dict[str, tuple[list[dict], float]] = {}
_AMAP_CACHE_TTL = 24 * 3600  # 24 hours
_LOCATION_BOUND_RADIUS_KM = 8.0

# Archetype → (emotion_label, scenario_type) mapping (mirrors place_lookup.py)
# Keys must match space_archetypes.yaml archetype IDs.
_ARCHETYPE_EMOTION_MAP = {
    "quiet_cafe": ("疲惫", "安静放松"),
    "slow_walk": ("压力大", "自然疗愈"),
    "cozy_rest": ("焦虑", "安静放松"),
    "social_hub": ("孤独", "社交充电"),
    "active_outdoor": ("压力大", "运动释放"),
    "cultural_exploration": ("无聊", "文化探索"),
}


def _haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Compute distance in km between two points using Haversine formula."""
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlng / 2) ** 2
    )
    return 2 * 6371.0 * math.asin(math.sqrt(a))


class POIRetrievalService:
    """Retrieves real POI candidates for recommendation grounding.

    Usage:
        service = POIRetrievalService(db, amap_client)
        candidates = await service.retrieve("quiet_cafe", "上海", lat=31.23, lng=121.47)
    """

    def __init__(self, db: AsyncSession, amap_client: AmapClient | None = None):
        self.db = db
        self.amap_client = amap_client

    async def retrieve(
        self,
        archetype_id: str,
        city: str = "上海",
        lat: float | None = None,
        lng: float | None = None,
        limit: int = 5,
        feedback_adjustments: dict[int | str, float] | None = None,
    ) -> list[POICandidate]:
        """Retrieve POI candidates using two-tier strategy.

        Returns up to `limit` candidates ranked by:
        final_score = emotion_match * 0.6 + proximity * 0.3 + atmosphere_match * 0.1
        + feedback_adjustment (bounded +/-0.15, Section 7)

        Args:
            feedback_adjustments: Optional per-place score adjustments keyed by
                place_id (int) or place_name (str). Values are clamped to +/-0.15.
        """
        # Tier 1: Seed cache from PlaceEmotion table
        seed_results = await self._tier1_seed(archetype_id, city, lat, lng, limit=limit)

        if len(seed_results) >= 2:
            return seed_results[:limit]

        # Tier 2: Amap live search (supplement seed results)
        amap_results = await self._tier2_amap(archetype_id, city, lat, lng)

        # Merge and deduplicate by name
        seen_names = {r.name for r in seed_results}
        merged = list(seed_results)
        for r in amap_results:
            if r.name not in seen_names:
                merged.append(r)
                seen_names.add(r.name)

        if merged:
            return self._rank(merged, lat, lng, feedback_adjustments)[:limit]

        # Tier 3: City fallback
        return self._tier3_fallback(city, lat, lng)[:limit]

    # ── Tier 1: Seed cache ──────────────────────────────────────────────

    async def _tier1_seed(
        self,
        archetype_id: str,
        city: str,
        lat: float | None,
        lng: float | None,
        limit: int = 5,
    ) -> list[POICandidate]:
        """Query PlaceEmotion + Place tables for cached results."""
        emotion_pair = _ARCHETYPE_EMOTION_MAP.get(archetype_id)
        if not emotion_pair:
            return []

        emotion_label, scenario_type = emotion_pair

        row_limit = limit * 8 if lat is not None and lng is not None else limit * 2
        query = (
            select(Place, PlaceEmotion)
            .join(PlaceEmotion, PlaceEmotion.place_id == Place.id)
            .where(PlaceEmotion.emotion_label == emotion_label)
            .where(PlaceEmotion.scenario_type == scenario_type)
            .where(Place.city == city)
            .order_by(PlaceEmotion.weight.desc())
            .limit(row_limit)
        )

        result = await self.db.execute(query)
        rows = result.all()

        candidates = []
        for place, pe in rows:
            dist = None
            if lat is not None and lng is not None:
                dist = _haversine_km(lat, lng, place.latitude, place.longitude)
                if dist > _LOCATION_BOUND_RADIUS_KM:
                    continue

            candidates.append(POICandidate(
                place_id=place.id,
                name=place.name,
                address=place.address,
                latitude=place.latitude,
                longitude=place.longitude,
                city=place.city,
                district=place.district,
                atmosphere_attrs=pe.contextual_attrs,
                atmosphere_summary=getattr(place, "atmosphere_summary", None),
                photo_urls=getattr(place, "photo_urls", []) or [],
                poi_source=place.poi_source or "seed",
                emotion_match_score=float(pe.weight),
                distance_km=round(dist, 2) if dist is not None else None,
            ))

        if lat is not None and lng is not None:
            return self._rank(candidates, lat, lng)[:limit]

        return candidates[:limit]

    # ── Tier 2: Amap live search ────────────────────────────────────────

    async def _tier2_amap(
        self,
        archetype_id: str,
        city: str,
        lat: float | None,
        lng: float | None,
    ) -> list[POICandidate]:
        """Call AmapClient for live POI search."""
        if not self.amap_client or lat is None or lng is None:
            return []

        # Guard: skip if AmapClient has no API key configured
        if not getattr(self.amap_client, "_api_key", ""):
            logger.warning("poi_retrieval.amap_skipped", reason="AMAP_API_KEY not configured")
            return []

        categories = ARCHETYPE_TO_POI_CATEGORY.get(archetype_id, ["风景名胜", "公园广场"])
        all_results: list[POICandidate] = []

        for category in categories[:2]:  # Limit to 2 categories to control API calls
            # Check cache first
            cache_key = f"{city}:{category}:{lat:.2f}:{lng:.2f}"
            cached = _amap_cache.get(cache_key)
            if cached and time.time() < cached[1]:
                raw_pois = cached[0]
            else:
                try:
                    raw_pois = await self.amap_client.search_poi(
                        city=city,
                        category=category,
                        lat=lat,
                        lng=lng,
                        radius=3000,
                        page_size=5,
                    )
                    _amap_cache[cache_key] = (raw_pois, time.time() + _AMAP_CACHE_TTL)
                except Exception as e:
                    logger.warning("poi_retrieval.amap_failed", category=category, error=str(e))
                    continue

            for poi in raw_pois:
                dist = _haversine_km(lat, lng, poi["latitude"], poi["longitude"])
                all_results.append(POICandidate(
                    place_id=None,
                    name=poi["name"],
                    address=poi.get("address"),
                    latitude=poi["latitude"],
                    longitude=poi["longitude"],
                    city=poi.get("city", city),
                    district=poi.get("district"),
                    atmosphere_attrs=None,
                    atmosphere_summary=None,
                    photo_urls=[],
                    poi_source="amap",
                    emotion_match_score=0.5,  # Default for Amap results (no emotion data)
                    distance_km=round(dist, 2),
                ))

        return all_results

    # ── Tier 3: City fallback ───────────────────────────────────────────

    def _tier3_fallback(
        self,
        city: str,
        lat: float | None,
        lng: float | None,
    ) -> list[POICandidate]:
        """Use curated city-level fallback places."""
        places = CITY_FALLBACK_PLACES.get(city, CITY_FALLBACK_PLACES["default"])

        candidates = []
        for p in places:
            dist = None
            if lat is not None and lng is not None and p["latitude"] != 0.0:
                dist = _haversine_km(lat, lng, p["latitude"], p["longitude"])

            candidates.append(POICandidate(
                place_id=None,
                name=p["name"],
                address=p.get("address"),
                latitude=p["latitude"],
                longitude=p["longitude"],
                city=city,
                district=p.get("district"),
                atmosphere_attrs=p.get("atmosphere_attrs"),
                atmosphere_summary=p.get("atmosphere_summary"),
                photo_urls=[],
                poi_source="fallback",
                emotion_match_score=0.6,  # Moderate default for curated places
                distance_km=round(dist, 2) if dist is not None else None,
            ))

        return candidates

    # ── Ranking ─────────────────────────────────────────────────────────

    @staticmethod
    def _rank(
        candidates: list[POICandidate],
        user_lat: float | None,
        user_lng: float | None,
        feedback_adjustments: dict[int | str, float] | None = None,
    ) -> list[POICandidate]:
        """Rank candidates by: emotion_match * 0.6 + proximity * 0.3 + atmosphere * 0.1.

        Section 7: feedback_adjustments provides a per-place bounded adjustment
        (+/-0.15) based on confirmation_rate and visit_rate from user feedback.
        Keyed by place_id (int) or place_name (str) as fallback.
        """
        for c in candidates:
            # Proximity score: closer = higher
            if c.distance_km is not None:
                proximity = max(0.0, 1.0 - c.distance_km / 10.0)
            else:
                proximity = 0.3  # Default when distance unknown

            # Atmosphere match: use attribute completeness as proxy
            atmosphere = 0.5  # Default
            if c.atmosphere_attrs and isinstance(c.atmosphere_attrs, dict):
                filled = sum(1 for v in c.atmosphere_attrs.values() if v is not None)
                atmosphere = min(filled * 0.25, 1.0)

            base_score = c.emotion_match_score * 0.6 + proximity * 0.3 + atmosphere * 0.1

            # Section 7: Apply feedback adjustment (bounded +/-0.15)
            feedback_adj = 0.0
            if feedback_adjustments:
                feedback_adj = feedback_adjustments.get(
                    c.place_id, feedback_adjustments.get(c.name, 0.0)
                )
                feedback_adj = max(-0.15, min(0.15, feedback_adj))  # Clamp

            c.emotion_match_score = round(base_score + feedback_adj, 4)

        candidates.sort(key=lambda c: c.emotion_match_score, reverse=True)
        return candidates
