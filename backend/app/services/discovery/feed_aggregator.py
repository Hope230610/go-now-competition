"""Discovery feed aggregator — hybrid emotional discovery.

Three sections:
1. Space Curation — nearby real places when location is available, otherwise
   rule-based archetype filtering by emotion
2. Ambient Memory — user's recent positive outing
3. Contextual Suggestions — time + behavior_state rules

No LLM calls. Location-grounded when user coordinates are available.
"""

from __future__ import annotations

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.preferences.preference_signal import PreferenceSignal
from app.repositories.behavior_state import BehaviorStateRepository
from app.schemas.discovery import (
    AmbientMemory,
    ContextualSuggestion,
    DiscoveryFeedResponse,
    NearbyPlaceSummary,
    SpaceCurationCard,
)
from app.services.memory.memory_service import get_memory_summary
from app.services.discovery.space_rules import get_contextual_suggestion
from app.services.nearby_search import NearbyPlaceResult, NearbySearchService

logger = structlog.get_logger(__name__)

# Emotion -> preferred archetype dimensions for space curation
# Maps primary_emotion to a set of archetype IDs that match the emotional need
_EMOTION_SPACE_PREFERENCES: dict[str, list[str]] = {
    "fatigue": ["cozy_rest", "quiet_cafe", "slow_walk"],
    "exhaustion": ["cozy_rest", "quiet_cafe"],
    "boredom": ["cultural_exploration", "slow_walk", "quiet_cafe"],
    "restlessness": ["slow_walk", "active_outdoor", "cultural_exploration"],
    "stress": ["quiet_cafe", "slow_walk", "cozy_rest"],
    "anxiety": ["cozy_rest", "quiet_cafe"],
    "sadness": ["quiet_cafe", "slow_walk", "cozy_rest"],
    "loneliness": ["social_hub", "quiet_cafe", "cultural_exploration"],
    "overwhelm": ["cozy_rest", "quiet_cafe"],
    "rest": ["quiet_cafe", "cozy_rest", "slow_walk"],
}

# Default archetypes when emotion is unknown
_DEFAULT_ARCHETYPES = ["quiet_cafe", "slow_walk", "cozy_rest"]

_EMOTION_FILTER_ALIASES: dict[str, list[str]] = {
    "fatigue": ["疲惫"],
    "exhaustion": ["疲惫"],
    "boredom": ["无聊"],
    "restlessness": ["想散心"],
    "stress": ["压力大"],
    "anxiety": ["焦虑"],
    "sadness": ["低落"],
    "loneliness": ["孤独"],
    "overwhelm": ["压力大", "焦虑"],
    "rest": ["疲惫"],
}

_PLACE_TYPE_ARCHETYPES: dict[str, str] = {
    "cafe": "quiet_cafe",
    "coffee": "quiet_cafe",
    "bookstore": "quiet_cafe",
    "library": "quiet_cafe",
    "dessert": "cozy_rest",
    "restaurant": "cozy_rest",
    "park": "slow_walk",
    "garden": "slow_walk",
    "museum": "cultural_exploration",
    "gallery": "cultural_exploration",
    "art": "cultural_exploration",
    "mall": "social_hub",
    "market": "social_hub",
    "gym": "active_outdoor",
    "sports": "active_outdoor",
}

# Emotion-specific match reasons
_EMOTION_MATCH_REASONS: dict[str, dict[str, str]] = {
    "fatigue": {
        "quiet_cafe": "安静的环境适合放松",
        "cozy_rest": "短暂休息可以帮助恢复",
        "slow_walk": "轻度活动有助于舒缓疲劳",
        "cultural_exploration": "轻松的文化活动可以转移注意力",
        "social_hub": "和朋友聊聊可能让你放松",
        "active_outdoor": "适当运动可以提振精神",
    },
    "boredom": {
        "quiet_cafe": "换个环境，感受不同的氛围",
        "cozy_rest": "安静独处也可以是一种享受",
        "slow_walk": "走走看看，发现身边的小美好",
        "cultural_exploration": "探索新地方，满足好奇心",
        "social_hub": "找人聊聊，分享一下感受",
        "active_outdoor": "出去活动一下，感受活力",
    },
    "stress": {
        "quiet_cafe": "安静的环境可以帮助你平静下来",
        "slow_walk": "散步是很好的减压方式",
        "cozy_rest": "给自己一些独处的时间",
        "cultural_exploration": "沉浸式体验可以让你暂时忘记压力",
        "social_hub": "和朋友聊聊可能有帮助",
        "active_outdoor": "运动可以帮助释放压力",
    },
    "restlessness": {
        "slow_walk": "出去走走，让身体动起来",
        "active_outdoor": "户外活动可以消耗多余的精力",
        "cultural_exploration": "探索新地方可以满足探索欲",
        "quiet_cafe": "换个环境坐坐也不错",
        "social_hub": "找人聊聊可能有帮助",
        "cozy_rest": "安静待一会儿也可以",
    },
}

# Default match reasons for unknown emotions
_DEFAULT_MATCH_REASONS: dict[str, str] = {
    "quiet_cafe": "安静的环境适合放松",
    "slow_walk": "散步可以帮助你调整状态",
    "cozy_rest": "舒适的空间适合休息",
    "cultural_exploration": "探索新地方可以带来新鲜感",
    "social_hub": "社交空间可以让你感受连接",
    "active_outdoor": "户外活动可以提振精神",
}


def _get_space_curation(
    emotion: str | None = None,
    intensity: int | None = None,
) -> list[SpaceCurationCard]:
    """Generate space curation cards based on emotion.

    Rule-based filtering of existing archetype data. No LLM.
    """
    from app.spec.core.registry import get_spec_registry

    registry = get_spec_registry()
    archetypes = registry.get_space_archetypes()

    # Determine which archetypes to show
    preferred_ids = _EMOTION_SPACE_PREFERENCES.get(emotion, _DEFAULT_ARCHETYPES)

    cards: list[SpaceCurationCard] = []
    for arch_id in preferred_ids:
        archetype = archetypes.get(arch_id)
        if not archetype:
            continue

        match_reasons = _EMOTION_MATCH_REASONS.get(emotion, _DEFAULT_MATCH_REASONS)
        reason = match_reasons.get(arch_id, archetype.description)

        cards.append(
            SpaceCurationCard(
                space_type=arch_id,
                title=archetype.name_zh,
                emotion_match_reason=reason,
                tags=archetype.tags,
            )
        )

    # Return top 3
    return cards[:3]


def _emotion_filters(emotion: str | None) -> list[str | None]:
    """Return strict-to-loose emotion filters for nearby place search."""
    if not emotion:
        return [None]

    filters: list[str | None] = []
    filters.extend(_EMOTION_FILTER_ALIASES.get(emotion, []))
    filters.append(emotion)
    filters.append(None)

    deduped: list[str | None] = []
    for item in filters:
        if item not in deduped:
            deduped.append(item)
    return deduped


async def _get_nearby_results(
    db: AsyncSession,
    lat: float,
    lng: float,
    emotion: str | None,
    radius_km: float,
    city_id: int | None,
    limit: int,
) -> list[NearbyPlaceResult]:
    """Search nearby places, relaxing emotion filtering if needed."""
    service = NearbySearchService(db)
    for emotion_filter in _emotion_filters(emotion):
        results = await service.search(
            lat=lat,
            lng=lng,
            radius_km=radius_km,
            emotion_filter=emotion_filter,
            city_id=city_id,
            limit=limit,
        )
        if results:
            return results
    return []


def _tags_from_place(result: NearbyPlaceResult) -> list[str]:
    raw_tags = result.place.tags
    tags: list[str] = []

    if isinstance(raw_tags, list):
        tags.extend(str(tag) for tag in raw_tags if tag)
    elif isinstance(raw_tags, dict):
        for value in raw_tags.values():
            if isinstance(value, list):
                tags.extend(str(tag) for tag in value if tag)
            elif value:
                tags.append(str(value))

    if result.primary_emotion:
        tags.insert(0, result.primary_emotion)
    if result.distance_km is not None:
        tags.insert(0, f"{result.distance_km}km")
    if result.place.place_type:
        tags.append(result.place.place_type)

    deduped: list[str] = []
    for tag in tags:
        if tag not in deduped:
            deduped.append(tag)
    return deduped[:5]


# --- Preference-aware ranking ---

# Maps preference signal keys to place type keywords for boosting
_SIGNAL_PLACE_KEYWORDS: dict[str, list[str]] = {
    "indoor_affinity": ["cafe", "coffee", "bookstore", "library", "dessert"],
    "outdoor_affinity": ["park", "garden", "nature"],
    "exploration_tendency": ["museum", "gallery", "art", "market"],
    "social_openness": ["mall", "market", "bar", "social"],
    "quiet_space_preference": ["cafe", "bookstore", "library", "garden"],
    "active_lifestyle": ["gym", "sports", "park"],
    "cultural_curiosity": ["museum", "gallery", "art", "theater"],
}


async def _load_preference_boosts(
    db: AsyncSession, user_id: int
) -> tuple[dict[str, float], bool]:
    """Load top preference signals and build place-type boost map.

    Returns (boost_map, is_cold_start).
    boost_map: keyword -> boost value (0.0-0.3)
    is_cold_start: True if user has < 5 active signals
    """
    stmt = (
        select(PreferenceSignal)
        .where(
            PreferenceSignal.user_id == user_id,
            PreferenceSignal.confidence >= 0.1,
        )
        .order_by(PreferenceSignal.confidence.desc())
        .limit(5)
    )
    result = await db.execute(stmt)
    signals = result.scalars().all()

    if len(signals) < 3:
        return {}, True

    boost_map: dict[str, float] = {}
    for signal in signals:
        keywords = _SIGNAL_PLACE_KEYWORDS.get(signal.signal_key, [])
        boost = round(signal.confidence * 0.3, 3)  # max boost 0.3
        for kw in keywords:
            if kw not in boost_map or boost > boost_map[kw]:
                boost_map[kw] = boost

    return boost_map, False


def _apply_preference_boost(
    results: list[NearbyPlaceResult],
    boost_map: dict[str, float],
) -> list[NearbyPlaceResult]:
    """Re-rank results with preference boost. Preserves diversity: top 3
    must include at least 1 result from outside boosted categories."""
    if not boost_map:
        return results

    scored: list[tuple[float, bool, NearbyPlaceResult]] = []
    for r in results:
        ptype = (r.place.place_type or "").lower()
        boosted = any(kw in ptype for kw in boost_map)
        boost = max(
            (v for kw, v in boost_map.items() if kw in ptype), default=0.0
        )
        score = (r.ranking_score or 0.0) + boost
        scored.append((score, boosted, r))

    scored.sort(key=lambda x: x[0], reverse=True)

    # Diversity guarantee: top 3 must have >= 1 non-boosted item
    boosted_items = [(s, b, r) for s, b, r in scored if b]
    non_boosted_items = [(s, b, r) for s, b, r in scored if not b]

    result: list[NearbyPlaceResult] = []
    bi, ni = 0, 0
    for i in range(min(len(scored), 20)):
        if len(result) >= 3 and (len(result) % 3 == 0) and ni < len(non_boosted_items):
            result.append(non_boosted_items[ni][2])
            ni += 1
        elif bi < len(boosted_items):
            result.append(boosted_items[bi][2])
            bi += 1
        elif ni < len(non_boosted_items):
            result.append(non_boosted_items[ni][2])
            ni += 1
        else:
            break

    # Append remaining
    remaining = [r for _, _, r in scored if r not in result]
    result.extend(remaining)
    return result


def _archetype_for_place(place_type: str | None, fallback: str) -> str:
    if not place_type:
        return fallback

    normalized = place_type.lower()
    for keyword, archetype in _PLACE_TYPE_ARCHETYPES.items():
        if keyword in normalized:
            return archetype
    return fallback


def _place_match_reason(result: NearbyPlaceResult) -> str:
    if result.emotion_reason:
        return result.emotion_reason
    if result.primary_emotion:
        return f"距离你约 {result.distance_km}km，也比较贴近现在的「{result.primary_emotion}」状态"
    return f"距离你约 {result.distance_km}km，可以作为一个低压力的出门选项"


def _space_curation_from_places(
    results: list[NearbyPlaceResult],
    emotion: str | None = None,
) -> list[SpaceCurationCard]:
    preferred_ids = _EMOTION_SPACE_PREFERENCES.get(emotion, _DEFAULT_ARCHETYPES)
    cards: list[SpaceCurationCard] = []

    for index, result in enumerate(results[:3]):
        fallback_archetype = preferred_ids[index % len(preferred_ids)]
        space_type = _archetype_for_place(result.place.place_type, fallback_archetype)
        cards.append(
            SpaceCurationCard(
                space_type=space_type,
                title=result.place.name,
                emotion_match_reason=_place_match_reason(result),
                tags=_tags_from_place(result),
                place_id=result.place.id,
                coordinates={
                    "lat": result.place.latitude,
                    "lng": result.place.longitude,
                },
                emotion_rationale=result.emotion_reason,
                match_score=result.ranking_score,
                image_url=result.place.photo_urls[0] if result.place.photo_urls else None,
                atmosphere_description=result.place.atmosphere_summary,
            )
        )

    return cards


def _nearby_summaries(results: list[NearbyPlaceResult]) -> list[NearbyPlaceSummary]:
    return [
        NearbyPlaceSummary(
            id=result.place.id,
            public_id=str(result.place.public_id),
            name=result.place.name,
            address=result.place.address,
            place_type=result.place.place_type,
            avg_stay_minutes=result.place.avg_stay_minutes,
            city_id=result.place.city_id,
            distance_km=result.distance_km,
            emotion_match_score=result.emotion_match_score,
            ranking_score=result.ranking_score,
            primary_emotion=result.primary_emotion,
            emotion_reason=result.emotion_reason,
            latitude=result.place.latitude,
            longitude=result.place.longitude,
            image_url=result.place.photo_urls[0] if result.place.photo_urls else None,
            atmosphere_description=result.place.atmosphere_summary,
        )
        for result in results
    ]


def _get_ambient_memory(memory_summary) -> AmbientMemory | None:
    """Generate ambient memory narrative from user's recent outing.

    Rule-based narrative. No LLM.
    """
    if not memory_summary or not memory_summary.last_outing:
        return None

    last = memory_summary.last_outing
    location_part = f"在{last.location}" if last.location else ""

    if last.satisfaction is not None and last.satisfaction >= 4:
        narrative = f"你上次{location_part}体验不错"
        if last.mood_after == "better" or last.mood_after == "much_better":
            narrative += "，回来后心情也变好了"
    elif last.satisfaction is not None and last.satisfaction == 3:
        narrative = f"你上次{location_part}感觉还行"
    else:
        narrative = f"你上次{location_part}有过一次体验"

    return AmbientMemory(narrative=narrative)


async def get_discovery_feed(
    db: AsyncSession,
    user_id: int,
    emotion: str | None = None,
    intensity: int | None = None,
    lat: float | None = None,
    lng: float | None = None,
    radius_km: float = 5.0,
    city_id: int | None = None,
    limit: int = 20,
) -> DiscoveryFeedResponse:
    """Build the hybrid emotional discovery feed.

    Three sections, all rule-based:
    1. Space Curation — archetypes matching the emotion
    2. Ambient Memory — recent positive outing narrative
    3. Contextual Suggestion — time + behavior state
    """
    # Section 1: Space curation. With user coordinates, cards should be
    # backed by concrete nearby places instead of generic archetypes.
    nearby_results: list[NearbyPlaceResult] = []
    if lat is not None and lng is not None:
        try:
            nearby_results = await _get_nearby_results(
                db=db,
                lat=lat,
                lng=lng,
                emotion=emotion,
                radius_km=radius_km,
                city_id=city_id,
                limit=limit,
            )
        except Exception as e:
            logger.warning("discovery.nearby_places.failed", error=str(e))

    # Apply preference-aware ranking when user has established preferences
    if nearby_results:
        try:
            boost_map, _ = await _load_preference_boosts(db, user_id)
            if boost_map:
                nearby_results = _apply_preference_boost(nearby_results, boost_map)
        except Exception as e:
            logger.warning("discovery.preference_boost.failed", error=str(e))

    space_curation = (
        _space_curation_from_places(nearby_results, emotion=emotion)
        if nearby_results
        else _get_space_curation(emotion=emotion, intensity=intensity)
    )

    # Section 2: Ambient memory
    ambient_memory = None
    try:
        summary = await get_memory_summary(db, user_id)
        ambient_memory = _get_ambient_memory(summary)
    except Exception as e:
        logger.warning("discovery.ambient_memory.failed", error=str(e))

    # Section 3: Contextual suggestion
    behavior_state = None
    try:
        state_repo = BehaviorStateRepository(db)
        user_state = await state_repo.get_by_user_id(user_id)
        if user_state:
            behavior_state = user_state.current_state
    except Exception as e:
        logger.warning("discovery.contextual_suggestion.failed", error=str(e))

    suggestion_text = get_contextual_suggestion(behavior_state)
    contextual_suggestion = ContextualSuggestion(text=suggestion_text)

    return DiscoveryFeedResponse(
        space_curation=space_curation,
        ambient_memory=ambient_memory,
        contextual_suggestion=contextual_suggestion,
        nearby_places=_nearby_summaries(nearby_results),
    )
