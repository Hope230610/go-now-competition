"""POI Universe — dual-layer POI retrieval with dedup and UGC enrichment.

Layer 1: Pre-seeded place_scenes table (fast, quality data)
Layer 2: Amap real-time search (triggered when Layer 1 < 10 candidates)
"""

from __future__ import annotations

import logging
import math

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.discovery.place import Place
from app.repositories.place_scene import PlaceSceneRepository
from app.services.poi_client import AmapClient
from app.services.poi_universe.models import PlaceEmotionData, UnifiedPOI
from app.services.ugc.cache import UGCCacheService
from app.services.ugc.models import UGCFeatureVector

logger = logging.getLogger(__name__)

_DEDUP_DISTANCE_M = 50  # meters threshold for dedup
_LAYER1_MIN_CANDIDATES = 10


def _haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Haversine distance in meters."""
    R = 6371000.0
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = (math.sin(dlat / 2) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         math.sin(dlng / 2) ** 2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


class POIUniverse:
    """Unified POI retrieval combining seed data and real-time Amap search."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self._place_scene_repo = PlaceSceneRepository(db)
        self._ugc_cache = UGCCacheService(db)
        self._amap: AmapClient | None = None

    def _get_amap(self) -> AmapClient:
        if self._amap is None:
            self._amap = AmapClient()
        return self._amap

    async def search_unified(
        self,
        scene_ids: list[str],
        lat: float,
        lng: float,
        radius_m: int = 3000,
        limit: int = 20,
    ) -> list[UnifiedPOI]:
        """Search for POIs matching the given scene IDs.

        Dual-layer: first queries place_scenes (Layer 1), then falls back
        to Amap real-time search (Layer 2) if candidates are insufficient.
        """
        # Layer 1: pre-seeded data
        layer1 = await self._search_seed(scene_ids, lat, lng, radius_m, limit)

        if len(layer1) >= _LAYER1_MIN_CANDIDATES:
            logger.info("POIUniverse: Layer 1 sufficient (%d candidates)", len(layer1))
            return layer1[:limit]

        # Layer 2: Amap real-time search
        logger.info(
            "POIUniverse: Layer 1 insufficient (%d < %d), triggering Layer 2",
            len(layer1), _LAYER1_MIN_CANDIDATES,
        )
        layer2 = await self._search_amap(scene_ids, lat, lng, radius_m)

        # Merge and dedup
        merged = self._merge_and_dedup(layer1, layer2)
        return merged[:limit]

    async def _search_seed(
        self,
        scene_ids: list[str],
        lat: float,
        lng: float,
        radius_m: int,
        limit: int,
    ) -> list[UnifiedPOI]:
        """Layer 1: query place_scenes table."""
        results: list[UnifiedPOI] = []
        seen_ids: set[int] = set()

        # Collect all candidate places first
        candidate_places: list[tuple[Place, str, float]] = []  # (place, scene_id, affinity)
        for scene_id in scene_ids:
            associations = await self._place_scene_repo.find_by_scene(scene_id)
            for assoc in associations:
                if assoc.place_id in seen_ids:
                    continue

                from sqlalchemy import select
                stmt = select(Place).where(Place.id == assoc.place_id)
                result = await self.db.execute(stmt)
                place = result.scalar_one_or_none()
                if not place:
                    continue

                distance_m = _haversine_m(lat, lng, place.latitude, place.longitude)
                if distance_m > radius_m:
                    continue

                seen_ids.add(place.id)
                candidate_places.append((place, scene_id, assoc.affinity))

        # Batch-load EmotionProfiles and UGC features
        place_ids_str = [str(p.id) for p, _, _ in candidate_places]
        emotion_profiles = await self._load_emotion_profiles(place_ids_str)
        ugc_features = await self._load_ugc_features(place_ids_str)

        for place, scene_id, affinity in candidate_places:
            pid = str(place.id)
            ugc = ugc_features.get(pid)
            emotion_data = emotion_profiles.get(pid)

            results.append(UnifiedPOI(
                id=str(place.id),
                name=place.name,
                lat=place.latitude,
                lng=place.longitude,
                source="seed",
                scene_id=scene_id,
                tags=self._extract_tags(place),
                ugc_features=ugc,
                emotion_features=emotion_data,
                price_level=place.price_level,
                rating=place.rating,
                address=place.address,
                place_type=place.place_type,
                match_score=affinity,
                score_breakdown={"scene_affinity": affinity, "source": "seed"},
            ))

        results.sort(key=lambda r: r.match_score, reverse=True)
        return results

    async def _load_emotion_profiles(
        self, place_ids: list[str]
    ) -> dict[str, PlaceEmotionData]:
        """Batch-load EmotionProfiles for the given place IDs."""
        if not place_ids:
            return {}

        try:
            from app.models.route import PlaceEmotionProfile
            from sqlalchemy import select

            stmt = select(PlaceEmotionProfile).where(
                PlaceEmotionProfile.place_id.in_(place_ids)
            )
            result = await self.db.execute(stmt)
            rows = result.scalars().all()

            profiles: dict[str, PlaceEmotionData] = {}
            for row in rows:
                profiles[row.place_id] = PlaceEmotionData(
                    emotion_scores=row.emotion_scores or {},
                    recovery_scores=row.recovery_scores or {},
                    scene_tags=row.scene_tags or [],
                    confidence=row.confidence or 0.5,
                )

            if profiles:
                logger.info(
                    "POIUniverse: loaded %d/%d EmotionProfiles",
                    len(profiles), len(place_ids),
                )

            return profiles
        except Exception as e:
            logger.warning("POIUniverse: failed to load EmotionProfiles: %s", e)
            return {}

    async def _load_ugc_features(
        self, place_ids: list[str]
    ) -> dict[str, UGCFeatureVector]:
        """Batch-load UGCFeatureVectors for the given place IDs."""
        if not place_ids:
            return {}

        try:
            from app.models.route import UGCFeature
            from sqlalchemy import select

            stmt = select(UGCFeature).where(UGCFeature.poi_id.in_(place_ids))
            result = await self.db.execute(stmt)
            rows = result.scalars().all()

            features: dict[str, UGCFeatureVector] = {}
            for row in rows:
                features[row.poi_id] = UGCFeatureVector(
                    quiet_score=row.quiet_score,
                    crowd_score=row.crowd_score,
                    wait_risk=row.wait_risk,
                    solo_friendly=row.solo_friendly,
                    date_friendly=row.date_friendly,
                    recovery_value=row.recovery_value,
                    noise_level=row.noise_level,
                )

            if features:
                logger.info(
                    "POIUniverse: loaded %d/%d UGCFeatureVectors",
                    len(features), len(place_ids),
                )

            return features
        except Exception as e:
            logger.warning("POIUniverse: failed to load UGCFeatures: %s", e)
            return {}

    async def _search_amap(
        self,
        scene_ids: list[str],
        lat: float,
        lng: float,
        radius_m: int,
    ) -> list[UnifiedPOI]:
        """Layer 2: real-time Amap search."""
        from app.core.poi_config import get_poi_config

        if not get_poi_config().AMAP_API_KEY:
            logger.info("POIUniverse: Amap API key missing, skipping Layer 2")
            return []

        try:
            amap = self._get_amap()
        except Exception:
            logger.warning("POIUniverse: AmapClient not available")
            return []

        results: list[UnifiedPOI] = []
        seen_names: set[str] = set()

        # Map scene_ids to search categories
        categories = self._scene_ids_to_categories(scene_ids)

        for category in categories[:3]:  # Limit to 3 category searches
            try:
                pois = await amap.search_poi(
                    city="",
                    category=category,
                    lat=lat,
                    lng=lng,
                    radius=radius_m,
                    page_size=10,
                )
            except Exception as e:
                logger.warning("POIUniverse: Amap search failed for %s: %s", category, e)
                continue

            for poi in pois:
                name = poi.get("name", "")
                if name in seen_names:
                    continue
                seen_names.add(name)

                # Use neutral UGC values for Amap-sourced POIs without UGC data
                ugc = UGCFeatureVector(
                    quiet_score=0.5, crowd_score=0.5, wait_risk=0.5,
                    solo_friendly=0.5, date_friendly=0.5,
                    recovery_value=0.5, noise_level=0.5,
                )

                results.append(UnifiedPOI(
                    id=poi.get("poi_source_id", name),
                    name=name,
                    lat=poi.get("latitude", lat),
                    lng=poi.get("longitude", lng),
                    source="amap",
                    scene_id=scene_ids[0] if scene_ids else "",
                    tags=poi.get("tags", []),
                    ugc_features=ugc,
                    price_level=poi.get("price_level"),
                    rating=poi.get("rating"),
                    address=poi.get("address"),
                    place_type=poi.get("place_type"),
                    match_score=0.5,  # Default for amap results
                    score_breakdown={"source": "amap"},
                ))

        return results

    def _merge_and_dedup(
        self, layer1: list[UnifiedPOI], layer2: list[UnifiedPOI]
    ) -> list[UnifiedPOI]:
        """Merge two layers, dedup by name+proximity, prefer seed source."""
        merged = list(layer1)
        seed_coords = [(p.lat, p.lng, p.name) for p in layer1]

        for poi in layer2:
            is_dup = False
            for s_lat, s_lng, s_name in seed_coords:
                if poi.name == s_name:
                    is_dup = True
                    break
                if _haversine_m(poi.lat, poi.lng, s_lat, s_lng) < _DEDUP_DISTANCE_M:
                    is_dup = True
                    break

            if not is_dup:
                merged.append(poi)
                seed_coords.append((poi.lat, poi.lng, poi.name))

        return merged

    def _extract_tags(self, place: Place) -> list[str]:
        """Extract tags from a Place model."""
        tags: list[str] = []
        if place.tags:
            if isinstance(place.tags, list):
                tags.extend(place.tags)
            elif isinstance(place.tags, dict):
                tags.extend(place.tags.keys())
        if place.place_type:
            tags.append(place.place_type)
        return tags

    def _scene_ids_to_categories(self, scene_ids: list[str]) -> list[str]:
        """Map scene_ids to Amap search category keywords."""
        scene_category_map: dict[str, str] = {
            "quiet_recovery": "咖啡厅",
            "solo_rest": "咖啡厅",
            "cafe_ambient": "咖啡厅",
            "nature_walk": "公园",
            "scenic_view": "景点",
            "park_relax": "公园",
            "gentle_walk": "公园",
            "urban_stroll": "步行街",
            "outdoor_activity": "公园",
            "spa_relax": "洗浴/SPA",
            "food_experience": "美食",
            "dessert_shop": "甜品",
            "comfort_food": "美食",
            "urban_explore": "景点",
            "discovery": "博物馆",
            "market_browse": "市场",
            "social_activity": "咖啡厅",
            "entertainment_light": "休闲娱乐",
            "cultural_venue": "博物馆",
            "exhibition": "展览",
            "entertainment_active": "休闲娱乐",
        }

        categories: list[str] = []
        seen: set[str] = set()
        for sid in scene_ids:
            cat = scene_category_map.get(sid, "美食")
            if cat not in seen:
                seen.add(cat)
                categories.append(cat)

        return categories or ["美食"]
