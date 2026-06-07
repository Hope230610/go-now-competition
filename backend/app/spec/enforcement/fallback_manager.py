"""Fallback Manager — Graceful degradation when AI outputs fail validation.

Provides rule-based fallbacks for each pipeline step when the LLM
produces unusable output or is unavailable.

D5: All recommendation fallbacks are POI-aware — abstract location_name
values are replaced with real place data from POIRetrievalService or
CITY_FALLBACK_PLACES before returning.
"""

from __future__ import annotations

import re
from typing import Any, TYPE_CHECKING

from app.spec.compiler.schema_compiler import (
    EmotionAnalysisOutput,
    MotivationMessageOutput,
    RecommendationItemOutput,
    RecommendationOutput,
    ScenarioOutput,
)

if TYPE_CHECKING:
    from app.schemas.poi import POICandidate


# ---------------------------------------------------------------------------
# Rule-based emotion analysis fallback
# ---------------------------------------------------------------------------

_EMOTION_KEYWORDS: dict[str, list[str]] = {
    "fatigue": ["累", "疲惫", "困", "没精神", "好累", "倦怠", "乏"],
    "stress": ["压力", "焦虑", "紧张", "烦", "烦躁", "心烦"],
    "boredom": ["无聊", "没意思", "闷", "闲", "没劲", "没劲"],
    "sadness": ["难过", "伤心", "失落", "心情不好", "沮丧", "想哭"],
    "excitement": ["开心", "兴奋", "心情好", "想出去", "嗨", "高兴"],
    "loneliness": ["孤独", "一个人", "寂寞", "想找人", "空虚"],
    "restlessness": ["坐不住", "待不住", "想动", "躁"],
}

_DEFAULT_EMOTION = "restlessness"
_DEFAULT_INTENSITY = 5


def rule_based_emotion(text: str) -> EmotionAnalysisOutput:
    """Keyword-based emotion analysis (no LLM needed)."""
    scores: dict[str, int] = {}
    for emotion, keywords in _EMOTION_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in text)
        if score > 0:
            scores[emotion] = score

    if scores:
        emotion = max(scores, key=scores.get)
        intensity = min(3 + scores[emotion] * 2, 8)
    else:
        emotion = _DEFAULT_EMOTION
        intensity = _DEFAULT_INTENSITY

    return EmotionAnalysisOutput(
        primary_emotion=emotion,
        intensity=intensity,
        confidence=0.3,
        raw_labels_matched=[emotion],
        schema_version="v1",
    )


# ---------------------------------------------------------------------------
# Rule-based scenario fallback
# ---------------------------------------------------------------------------

_EMOTION_SCENARIO_MAP: dict[str, str] = {
    "fatigue": "rest",
    "stress": "nature",
    "boredom": "adventure",
    "sadness": "comfort",
    "excitement": "adventure",
    "loneliness": "social",
    "restlessness": "exercise",
}


def _get_time_context() -> str:
    """Determine time context from current hour."""
    from datetime import datetime
    hour = datetime.now().hour
    if 6 <= hour < 12:
        return "morning"
    elif 12 <= hour < 18:
        return "afternoon"
    elif 18 <= hour < 23:
        return "evening"
    else:
        return "night"


def rule_based_scenario(emotion: EmotionAnalysisOutput) -> ScenarioOutput:
    """Rule-based scenario reasoning (no LLM needed)."""
    scenario_type = _EMOTION_SCENARIO_MAP.get(emotion.primary_emotion, "rest")
    time_ctx = _get_time_context()

    return ScenarioOutput(
        scenario_type=scenario_type,
        strategy=f"基于情绪 '{emotion.primary_emotion}' 的规则推荐",
        time_context=time_ctx,
        confidence=0.3,
        matched_rules=[f"fallback:{emotion.primary_emotion}→{scenario_type}"],
        schema_version="v1",
    )


# ---------------------------------------------------------------------------
# Rule-based recommendation fallback
# ---------------------------------------------------------------------------

_RECOMMENDATION_DEFAULTS: dict[str, list[dict[str, str]]] = {
    "fatigue": [
        {
            "title": "附近安静的地方坐坐",
            "description": "找一个安静的角落，点一杯喜欢的饮品",
            "reason": "疲惫时需要一个安静的空间休息",
            "location_name": "__POI_AWARE__",
            "activity_type": "咖啡",
            "estimated_time": "1-2小时",
            "motivation_message": "不急，先找个舒服的地方坐下来",
        },
        {
            "title": "公园散散步",
            "description": "在附近公园慢慢走走，呼吸新鲜空气",
            "reason": "轻度活动有助于缓解疲劳感",
            "location_name": "__POI_AWARE__",
            "activity_type": "户外",
            "estimated_time": "30分钟",
            "motivation_message": "出去透透气，哪怕只是十分钟也好",
        },
    ],
    "stress": [
        {
            "title": "去公园走走",
            "description": "找一片绿地，慢慢散步",
            "reason": "自然环境有助于缓解紧张情绪",
            "location_name": "__POI_AWARE__",
            "activity_type": "户外",
            "estimated_time": "1小时",
            "motivation_message": "出去走走，让大脑休息一下",
        },
    ],
    "boredom": [
        {
            "title": "探索附近新店",
            "description": "去一家没去过的小店看看",
            "reason": "新鲜感可以打破无聊的循环",
            "location_name": "__POI_AWARE__",
            "activity_type": "漫步",
            "estimated_time": "1-2小时",
            "motivation_message": "也许转角就有惊喜",
        },
    ],
    "sadness": [
        {
            "title": "去一个温暖的小店",
            "description": "找一家氛围温暖的店，坐一会儿",
            "reason": "温暖的环境可以带来安慰",
            "location_name": "__POI_AWARE__",
            "activity_type": "咖啡",
            "estimated_time": "1小时",
            "motivation_message": "没关系，给自己一点温柔的时间",
        },
    ],
    "excitement": [
        {
            "title": "出门探索",
            "description": "趁着好心情，去一个值得去的地方",
            "reason": "好心情值得被好好利用",
            "location_name": "__POI_AWARE__",
            "activity_type": "户外",
            "estimated_time": "2-3小时",
            "motivation_message": "心情好的时候，出门走走最棒了",
        },
    ],
    "loneliness": [
        {
            "title": "去人多的地方坐坐",
            "description": "咖啡厅或书吧，感受周围的人气",
            "reason": "即使不和人交流，在人群中也能缓解孤独感",
            "location_name": "__POI_AWARE__",
            "activity_type": "社交",
            "estimated_time": "1-2小时",
            "motivation_message": "出去走走，世界比你想的更温暖",
        },
    ],
    "restlessness": [
        {
            "title": "出去走走",
            "description": "找一条没走过的路，随便走走",
            "reason": "身体需要动起来释放焦躁感",
            "location_name": "__POI_AWARE__",
            "activity_type": "漫步",
            "estimated_time": "30分钟-1小时",
            "motivation_message": "走起来就好了，不用想太多",
        },
    ],
}

_EMOTION_FALLBACK_PREFERENCES: dict[str, dict[str, list[str]]] = {
    "fatigue": {
        "atmosphere": ["quiet", "serene", "cozy"],
        "crowd_level": ["low"],
        "noise_level": ["low", "silent"],
    },
    "stress": {
        "atmosphere": ["serene", "quiet"],
        "crowd_level": ["low", "moderate"],
        "noise_level": ["low", "silent"],
    },
    "sadness": {
        "atmosphere": ["cozy", "quiet", "serene"],
        "crowd_level": ["low", "moderate"],
    },
    "boredom": {
        "atmosphere": ["modern", "cozy", "lively"],
        "setting": ["semi-outdoor", "outdoor"],
    },
    "excitement": {
        "atmosphere": ["lively", "modern", "cozy"],
        "setting": ["outdoor", "semi-outdoor"],
    },
    "loneliness": {
        "atmosphere": ["lively", "modern", "cozy"],
        "crowd_level": ["moderate", "busy"],
    },
    "restlessness": {
        "atmosphere": ["serene", "quiet", "lively"],
        "setting": ["outdoor", "semi-outdoor"],
    },
}


def rule_based_recommendation(
    emotion: EmotionAnalysisOutput,
    poi_candidates: list[POICandidate] | None = None,
    city: str | None = None,
) -> RecommendationOutput:
    """Keyword-based recommendation fallback (no LLM needed).

    D5: When poi_candidates are provided, fills in real place data.
    Otherwise uses a city-aware fallback instead of the generic default.
    """
    defaults = _RECOMMENDATION_DEFAULTS.get(
        emotion.primary_emotion, _RECOMMENDATION_DEFAULTS["restlessness"]
    )
    items = []
    for i, d in enumerate(defaults[:3]):
        item = RecommendationItemOutput(**d)
        _enrich_with_poi(
            item,
            poi_candidates,
            city=city,
            emotion_label=emotion.primary_emotion,
            fallback_index=i,
        )
        items.append(item)
    return RecommendationOutput(items=items, schema_version="v1")


def _enrich_with_poi(
    item: RecommendationItemOutput,
    poi_candidates: list[POICandidate] | None,
    city: str | None = None,
    emotion_label: str | None = None,
    fallback_index: int = 0,
) -> None:
    """Replace __POI_AWARE__ markers with real place data from candidates."""
    import structlog
    logger = structlog.get_logger(__name__)

    if item.location_name != "__POI_AWARE__":
        return

    if poi_candidates:
        # Use the first available candidate
        poi = poi_candidates[0]
        item.location_name = poi.name
        item.place_name = poi.name
        item.place_area = poi.district or poi.city
        item.place_address = poi.address
        item.atmosphere_description = poi.atmosphere_summary
        item.latitude = poi.latitude
        item.longitude = poi.longitude
        item.distance_km = poi.distance_km
        item.place_id = poi.place_id
        item.map_search_query = f"{poi.name} {poi.city}"
        logger.info("fallback.poi_enriched", place=poi.name, source=poi.poi_source)
    else:
        # No POI candidates — use city fallback
        from app.core.poi_categories import CITY_FALLBACK_PLACES
        fallback_places = CITY_FALLBACK_PLACES.get(
            city or "上海",
            CITY_FALLBACK_PLACES.get("default", []),
        )
        if fallback_places:
            fb = _select_city_fallback(
                fallback_places,
                emotion_label=emotion_label,
                fallback_index=fallback_index,
            )
            item.location_name = fb["name"]
            item.place_name = fb["name"]
            item.latitude = fb.get("latitude")
            item.longitude = fb.get("longitude")
            item.map_search_query = fb["name"]
            logger.info("fallback.city_fallback", place=fb["name"])


def _select_city_fallback(
    fallback_places: list[dict],
    *,
    emotion_label: str | None,
    fallback_index: int = 0,
) -> dict:
    """Pick a city fallback place that roughly matches the emotional need."""
    if not fallback_places:
        return {}

    preferences = _EMOTION_FALLBACK_PREFERENCES.get(emotion_label or "")
    if not preferences:
        return fallback_places[fallback_index % len(fallback_places)]

    scored: list[tuple[int, int, dict]] = []
    for i, place in enumerate(fallback_places):
        attrs = place.get("atmosphere_attrs") or {}
        score = 0
        for key, preferred_values in preferences.items():
            value = attrs.get(key)
            if value in preferred_values:
                score += len(preferred_values) - preferred_values.index(value)
        scored.append((score, i, place))

    scored.sort(key=lambda row: (-row[0], row[1]))
    return scored[fallback_index % len(scored)][2]


# ---------------------------------------------------------------------------
# Rule-based motivation fallback
# ---------------------------------------------------------------------------

_RULE_BASED_MOTIVATION: dict[str, str] = {
    "fatigue": "累了就休息，不急。如果想出门，哪怕走五分钟也好。",
    "stress": "压力大的时候，出去透透气也许有用。不急，随你心情。",
    "boredom": "无聊的时候，随便走走也可能有惊喜。试试看？",
    "sadness": "心情不好没关系，给自己一点时间。想出门的话，附近走走就好。",
    "excitement": "趁着好心情，出去走走吧。不急，先想想最想去哪。",
    "loneliness": "一个人也没关系。出去走走，也许会遇到温暖的瞬间。",
    "restlessness": "坐不住就出去走走吧。不用想太多，走起来就好。",
}


def rule_based_motivation(emotion: EmotionAnalysisOutput) -> MotivationMessageOutput:
    """Rule-based motivation message fallback."""
    msg = _RULE_BASED_MOTIVATION.get(
        emotion.primary_emotion,
        "想出门就出去走走，不想出门也完全没关系。",
    )
    return MotivationMessageOutput(message=msg, schema_version="v1")


# ---------------------------------------------------------------------------
# Fallback Manager
# ---------------------------------------------------------------------------

class FallbackManager:
    """Manages degradation when AI outputs fail validation.

    Provides rule-based fallbacks for each pipeline step.
    """

    def get_emotion_fallback(self, user_text: str) -> EmotionAnalysisOutput:
        """Generate rule-based emotion analysis as fallback."""
        return rule_based_emotion(user_text)

    def get_scenario_fallback(
        self, emotion: EmotionAnalysisOutput
    ) -> ScenarioOutput:
        """Generate rule-based scenario as fallback."""
        return rule_based_scenario(emotion)

    def get_recommendation_fallback(
        self,
        emotion: EmotionAnalysisOutput,
        poi_candidates: list[POICandidate] | None = None,
        city: str | None = None,
    ) -> RecommendationOutput:
        """Generate rule-based recommendations as fallback.

        D5: Passes poi_candidates and city to rule_based_recommendation
        for real place enrichment.
        """
        return rule_based_recommendation(
            emotion,
            poi_candidates=poi_candidates,
            city=city,
        )

    def get_motivation_fallback(
        self, emotion: EmotionAnalysisOutput
    ) -> MotivationMessageOutput:
        """Generate rule-based motivation as fallback."""
        return rule_based_motivation(emotion)

    def get_minimal_response(self) -> dict[str, Any]:
        """Return the absolute minimum safe response for total failure."""
        emotion = EmotionAnalysisOutput(
            primary_emotion="restlessness",
            intensity=5,
            confidence=0.0,
            raw_labels_matched=["restlessness"],
            schema_version="v1",
        )
        scenario = ScenarioOutput(
            scenario_type="rest",
            strategy="系统默认：建议安静休息",
            time_context="afternoon",
            confidence=0.0,
            matched_rules=["fallback:default"],
            schema_version="v1",
        )
        recommendation = rule_based_recommendation(emotion, city="上海")
        motivation = rule_based_motivation(emotion)

        return {
            "emotion_analysis": emotion.model_dump(),
            "scenario_reasoning": scenario.model_dump(),
            "recommendation": recommendation.model_dump(),
            "motivation_message": motivation.message,
        }

    # ---------------------------------------------------------------------------
    # 6B-Core: Deterministic Archetype Fallback
    # ---------------------------------------------------------------------------

    _ARCHETYPE_FALLBACK: dict[str, dict[str, str]] = {
        "quiet_cafe": {
            "title": "去一家安静的咖啡馆",
            "description": "找一个安静的角落，坐下来，什么都不用想",
            "reason": "安静的环境适合恢复精力",
            "location_name": "__POI_AWARE__",
            "activity_type": "cafe",
            "estimated_time": "30-60分钟",
            "motivation_message": "不急，先找个舒服的地方坐下来",
        },
        "slow_walk": {
            "title": "出去走走",
            "description": "找一条安静的路，慢慢走，不用赶时间",
            "reason": "轻度活动有助于缓解疲劳",
            "location_name": "__POI_AWARE__",
            "activity_type": "stroll",
            "estimated_time": "15-30分钟",
            "motivation_message": "出去透透气，哪怕只是十分钟也好",
        },
        "cozy_rest": {
            "title": "好好休息一下",
            "description": "找个舒适的地方，让自己放松下来",
            "reason": "休息是恢复的最好方式",
            "location_name": "__POI_AWARE__",
            "activity_type": "rest",
            "estimated_time": "30-60分钟",
            "motivation_message": "累了就休息，不急",
        },
        "social_hub": {
            "title": "去一个有人气的地方",
            "description": "咖啡厅或书吧，感受周围的人气",
            "reason": "在人群中也能缓解孤独感",
            "location_name": "__POI_AWARE__",
            "activity_type": "social",
            "estimated_time": "1-2小时",
            "motivation_message": "出去走走，世界比你想的更温暖",
        },
        "active_outdoor": {
            "title": "出门探索",
            "description": "趁着好心情，去一个值得去的地方",
            "reason": "好心情值得被好好利用",
            "location_name": "__POI_AWARE__",
            "activity_type": "outdoor",
            "estimated_time": "1-2小时",
            "motivation_message": "心情好的时候，出门走走最棒了",
        },
        "cultural_exploration": {
            "title": "去看看展览或书店",
            "description": "找一个有趣的文化空间，慢慢逛",
            "reason": "文化活动可以带来新的视角",
            "location_name": "__POI_AWARE__",
            "activity_type": "culture",
            "estimated_time": "1-2小时",
            "motivation_message": "也许会有意想不到的收获",
        },
    }

    def get_archetype_fallback(
        self,
        archetype_id: str,
        archetype_name: str | None = None,
        poi_candidates: list[POICandidate] | None = None,
        city: str | None = None,
    ) -> RecommendationOutput:
        """Generate deterministic recommendation from archetype (6B-Core fallback).

        D5: When poi_candidates are provided, fills in real place data.
        """
        template = self._ARCHETYPE_FALLBACK.get(
            archetype_id, self._ARCHETYPE_FALLBACK["quiet_cafe"]
        )

        item = RecommendationItemOutput(
            title=template["title"],
            description=template["description"],
            reason=template["reason"],
            location_name=template["location_name"],
            activity_type=template["activity_type"],
            estimated_time=template["estimated_time"],
            motivation_message=template["motivation_message"],
        )
        _enrich_with_poi(
            item,
            poi_candidates,
            city=city,
            emotion_label=archetype_id,
        )

        return RecommendationOutput(items=[item], schema_version="6b-core-v1")
