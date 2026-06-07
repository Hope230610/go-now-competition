"""Nearby search service — geo queries with emotion-weighted ranking."""

from __future__ import annotations

from dataclasses import dataclass

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.city_registry import get_city_registry
from app.models.discovery.place import Place, PlaceEmotion
from app.repositories.place_repository import PlaceRepository

logger = structlog.get_logger(__name__)


@dataclass
class NearbyPlaceResult:
    """A place with computed ranking score."""
    place: Place
    distance_km: float
    emotion_match_score: float
    ranking_score: float
    primary_emotion: str | None = None
    emotion_reason: str | None = None


def compute_ranking_score(
    emotion_match: float,
    distance_km: float,
    max_radius_km: float = 5.0,
    distance_decay_factor: float = 1.0,
) -> float:
    """Compute ranking score: emotion_match * 0.6 + proximity * 0.4.

    Applies distance decay to emotion_match before scoring.
    """
    normalized_distance = min(distance_km / max_radius_km, 1.0)
    decayed_emotion = emotion_match * (1 - distance_decay_factor * normalized_distance)
    return decayed_emotion * 0.6 + (1 - normalized_distance) * 0.4


class NearbySearchService:
    """Service for finding and ranking nearby places by emotion + proximity."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.repo = PlaceRepository(db)

    async def search(
        self,
        lat: float,
        lng: float,
        radius_km: float = 5.0,
        emotion_filter: str | None = None,
        city_id: int | None = None,
        limit: int = 20,
    ) -> list[NearbyPlaceResult]:
        """Find nearby places ranked by emotion match + proximity."""
        # Auto-detect city if not provided
        if city_id is None:
            registry = get_city_registry()
            if registry:
                try:
                    nearest = registry.get_nearest(lat, lng)
                    city_id = nearest.id
                except Exception:
                    pass

        # Get nearby places with distances
        places_with_distance = await self.repo.find_nearby(
            lat=lat, lng=lng, radius_km=radius_km,
            city_id=city_id, limit=limit * 2,  # fetch more for ranking
        )

        if not places_with_distance:
            return []

        # Batch-load ALL PlaceEmotion rows for all returned places (single query)
        place_ids = [p.id for p, _ in places_with_distance]
        emotions_by_place = await self._batch_load_emotions(place_ids, emotion_filter)

        results = []
        for place, distance_km in places_with_distance:
            # Get emotion scores from batch-loaded data
            emotion_score, primary_emotion, emotion_reason = self._compute_emotion_score(
                emotions_by_place.get(place.id, [])
            )

            if emotion_filter and emotion_score == 0:
                continue  # Skip places that don't match emotion filter

            # Get distance decay factor from batch-loaded data
            decay_factor = self._compute_distance_decay(
                emotions_by_place.get(place.id, []), primary_emotion
            )

            ranking_score = compute_ranking_score(
                emotion_match=emotion_score,
                distance_km=distance_km,
                max_radius_km=radius_km,
                distance_decay_factor=decay_factor,
            )

            results.append(NearbyPlaceResult(
                place=place,
                distance_km=round(distance_km, 2),
                emotion_match_score=emotion_score,
                ranking_score=round(ranking_score, 4),
                primary_emotion=primary_emotion,
                emotion_reason=emotion_reason,
            ))

        # Sort by ranking score descending
        results.sort(key=lambda r: r.ranking_score, reverse=True)
        return results[:limit]

    async def search_tiered(
        self,
        lat: float,
        lng: float,
        city_id: int | None = None,
        emotion_filter: str | None = None,
    ) -> dict[str, list[NearbyPlaceResult]]:
        """Search with tiered radius: close (≤1km), nearby (1-3km), accessible (3-5km).

        Results are deduplicated across tiers: each place appears in at most one tier.
        Boundary distances are assigned to the closer tier (lower-inclusive, upper-exclusive).
        The accessible tier uses inclusive upper bound since 5.0km is the absolute limit.
        """
        tiers = {
            "close": (0, 1.0, 5),
            "nearby": (1.0, 3.0, 5),
            "accessible": (3.0, 5.01, 5),  # 5.01 to use < upper bound while including 5.0
        }
        seen_ids: set[int] = set()
        results: dict[str, list[NearbyPlaceResult]] = {}
        for tier_name, (min_km, max_km, tier_limit) in tiers.items():
            tier_results = await self.search(
                lat=lat, lng=lng, radius_km=max_km,
                emotion_filter=emotion_filter, city_id=city_id,
                limit=tier_limit + 10,  # fetch extra to filter by min
            )
            filtered = [
                r for r in tier_results
                if min_km <= r.distance_km < max_km
                and r.place.id not in seen_ids
            ][:tier_limit]
            seen_ids.update(r.place.id for r in filtered)
            results[tier_name] = filtered

        return results

    async def _batch_load_emotions(
        self,
        place_ids: list[int],
        emotion_filter: str | None = None,
    ) -> dict[int, list[PlaceEmotion]]:
        """Batch-load all PlaceEmotion rows for given place IDs in a single query.

        Returns a dict mapping place_id -> list of PlaceEmotion rows.
        Replaces the N+1 pattern of querying per-place.
        """
        from sqlalchemy import select

        if not place_ids:
            return {}

        query = select(PlaceEmotion).where(PlaceEmotion.place_id.in_(place_ids))
        if emotion_filter:
            query = query.where(PlaceEmotion.emotion_label == emotion_filter)

        result = await self.db.execute(query)
        all_emotions = result.scalars().all()

        # Group by place_id
        by_place: dict[int, list[PlaceEmotion]] = {}
        for emotion in all_emotions:
            by_place.setdefault(emotion.place_id, []).append(emotion)
        return by_place

    @staticmethod
    def _compute_emotion_score(
        emotions: list[PlaceEmotion],
    ) -> tuple[float, str | None, str | None]:
        """Compute the best emotion match score from pre-loaded emotions.

        P2: Applies contextual_attrs quality boost — places with richer
        contextual data receive a small score boost for data quality.
        """
        if not emotions:
            return 0.0, None, None
        best = max(emotions, key=lambda e: float(e.weight))
        weight = float(best.weight)

        # P2: Contextual attrs quality boost
        if best.contextual_attrs and isinstance(best.contextual_attrs, dict):
            filled = sum(
                1 for v in best.contextual_attrs.values() if v is not None
            )
            # Up to +0.05 boost for fully attributed places
            weight += min(filled * 0.0125, 0.05)

        return min(weight, 1.0), best.emotion_label, best.reason

    @staticmethod
    def _compute_distance_decay(
        emotions: list[PlaceEmotion],
        emotion_label: str | None,
    ) -> float:
        """Compute distance decay factor from pre-loaded emotions."""
        if not emotion_label or not emotions:
            return 1.0
        for e in emotions:
            if e.emotion_label == emotion_label:
                return e.distance_decay_factor
        return 1.0
