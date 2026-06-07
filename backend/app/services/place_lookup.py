"""Place lookup — finds real-world places matching archetype selections.

Uses the PlaceEmotion table to match archetype-selected emotions
with concrete locations for the recommendation response.
"""

import math

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.discovery.place import Place, PlaceEmotion

logger = structlog.get_logger(__name__)

# Archetype → (emotion_label, scenario_type) mapping
# Keys must match space_archetypes.yaml archetype IDs.
# Values are (emotion_label, scenario_type) pairs that exist in the PlaceEmotion seed data.
ARCHETYPE_TO_EMOTION = {
    "quiet_cafe": ("疲惫", "安静放松"),
    "slow_walk": ("压力大", "自然疗愈"),
    "cozy_rest": ("焦虑", "安静放松"),
    "social_hub": ("孤独", "社交充电"),
    "active_outdoor": ("压力大", "运动释放"),
    "cultural_exploration": ("无聊", "文化探索"),
}

# Fallback: if archetype not found, try these emotion-scenario pairs
# (must match values in seed_places.py PlaceEmotion records)
_FALLBACK_EMOTIONS = [
    ("疲惫", "安静放松"),
    ("想散心", "自然疗愈"),
    ("无聊", "社交充电"),
    ("低落", "美食治愈"),
]


async def find_place_for_archetype(
    db: AsyncSession,
    archetype_id: str | None,
    user_lat: float | None = None,
    user_lng: float | None = None,
) -> Place | None:
    """Find a real-world place matching the selected archetype.

    Args:
        db: Database session
        archetype_id: The archetype selected by the pipeline
        user_lat: Optional user latitude for proximity-aware matching
        user_lng: Optional user longitude for proximity-aware matching

    Returns:
        A Place with matching emotion tags, or None if not found.
    """
    if not archetype_id:
        return None

    # Try archetype-specific emotion mapping
    emotion_pair = ARCHETYPE_TO_EMOTION.get(archetype_id)

    if emotion_pair:
        place = await _find_place_by_emotion(
            db, emotion_pair[0], emotion_pair[1],
            user_lat=user_lat, user_lng=user_lng,
        )
        if place:
            return place

    # Fallback: try generic emotion matches
    for emotion_label, scenario_type in _FALLBACK_EMOTIONS:
        place = await _find_place_by_emotion(
            db, emotion_label, scenario_type,
            user_lat=user_lat, user_lng=user_lng,
        )
        if place:
            return place

    return None


async def _find_place_by_emotion(
    db: AsyncSession,
    emotion_label: str,
    scenario_type: str,
    user_lat: float | None = None,
    user_lng: float | None = None,
) -> Place | None:
    """Find the highest-weight place matching an emotion-scenario pair.

    When user coordinates are provided, prefers places with city_id matching
    the nearest city to reduce irrelevant long-distance results.
    """
    query_limit = 50 if user_lat is not None and user_lng is not None else 5
    query = (
        select(Place, PlaceEmotion.weight)
        .join(PlaceEmotion, PlaceEmotion.place_id == Place.id)
        .where(PlaceEmotion.emotion_label == emotion_label)
        .where(PlaceEmotion.scenario_type == scenario_type)
        .order_by(PlaceEmotion.weight.desc())
        .limit(query_limit)
    )

    result = await db.execute(query)
    rows = result.all()
    places = [row[0] for row in rows]
    weight_by_place_id = {row[0].id: float(row[1] or 0.7) for row in rows}

    if not places:
        return None

    # If user location available, prefer closest place
    if user_lat is not None and user_lng is not None:
        def dist(p: Place) -> float:
            return distance_km(user_lat, user_lng, p.latitude, p.longitude)

        def proximity_aware_score(p: Place) -> float:
            # Main-chain decisions must be grounded in where the user is now.
            # Keep emotion relevance, but let distance strongly break ties across cities.
            weight = weight_by_place_id.get(p.id, 0.7)
            distance = dist(p)
            proximity = max(0.0, 1.0 - min(distance, 20.0) / 20.0)
            return weight * 0.45 + proximity * 0.55

        return max(places, key=proximity_aware_score)

    return places[0]


def distance_km(
    user_lat: float,
    user_lng: float,
    place_lat: float,
    place_lng: float,
) -> float:
    """Compute haversine distance in kilometers."""
    dlat = math.radians(place_lat - user_lat)
    dlng = math.radians(place_lng - user_lng)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(user_lat))
        * math.cos(math.radians(place_lat))
        * math.sin(dlng / 2) ** 2
    )
    return 2 * 6371.0 * math.asin(math.sqrt(a))
