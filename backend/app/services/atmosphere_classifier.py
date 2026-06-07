"""Atmosphere Classifier - rule-based atmosphere assignment for places."""

from __future__ import annotations


class AtmosphereClassifier:
    """Rule-based atmosphere classification for POIs. Pure computation, no DB."""

    CATEGORY_TO_ATMOSPHERE: dict[str, str] = {
        "咖啡": "safety_quiet",
        "茶室": "safety_quiet",
        "茶馆": "safety_quiet",
        "书店": "safety_quiet",
        "图书馆": "safety_quiet",
        "面包": "safety_quiet",
        "公园": "release_nature",
        "绿地": "release_nature",
        "湖": "release_nature",
        "河": "release_nature",
        "滨江": "release_nature",
        "风景名胜": "release_nature",
        "博物馆": "exploration_cultural",
        "美术馆": "exploration_cultural",
        "展览": "exploration_cultural",
        "画廊": "exploration_cultural",
        "餐厅": "connection_dining",
        "火锅": "connection_dining",
        "烧烤": "connection_dining",
        "美食": "connection_dining",
        "商场": "exploration_urban",
        "步行街": "exploration_urban",
        "购物": "exploration_urban",
        "健身": "release_active",
        "运动": "release_active",
        "游泳": "release_active",
        "电影": "observation_passive",
        "剧院": "observation_passive",
        "剧场": "observation_passive",
        "社区": "connection_social",
        "广场": "connection_social",
        "书院": "observation_passive",
    }

    CONTEXTUAL_RULES: list[tuple] = [
        ("quiet", "low", None, "safety", 0.8),
        ("quiet", "medium", None, "safety", 0.6),
        ("serene", "low", None, "safety", 0.9),
        ("lively", "high", None, "connection", 0.7),
        ("lively", "medium", None, "exploration", 0.6),
        ("noisy", "high", None, "release", 0.5),
        (None, None, "outdoor", "release", 0.6),
        (None, None, "nature", "release", 0.7),
    ]

    PROHIBITED_TERMS: frozenset[str] = frozenset({
        "introvert", "extrovert", "depressed", "anxiety disorder",
        "bipolar", "adhd", "autism", "personality disorder",
        "mentally ill", "crazy", "insane", "psychotic",
        "内向", "外向", "抑郁症", "焦虑症", "躁郁",
        "自闭", "精神病", "人格障碍", "心理变态",
    })

    @classmethod
    def classify_from_category(cls, poi_category: str | None) -> str | None:
        if not poi_category:
            return None
        for keyword, atmosphere_id in cls.CATEGORY_TO_ATMOSPHERE.items():
            if keyword in poi_category:
                return atmosphere_id
        return None

    @classmethod
    def classify_from_context(cls, contextual_attrs: dict | None) -> tuple[str | None, float]:
        if not contextual_attrs:
            return None, 0.0
        noise = contextual_attrs.get("noise_level")
        crowd = contextual_attrs.get("crowd_level")
        setting = contextual_attrs.get("setting")
        for rn, rc, rs, group, conf in cls.CONTEXTUAL_RULES:
            if rn and rn != noise:
                continue
            if rc and rc != crowd:
                continue
            if rs and rs != setting:
                continue
            return group, conf
        return None, 0.0

    @classmethod
    def classify(cls, poi_category: str | None, contextual_attrs: dict | None) -> tuple[str | None, float]:
        atm = cls.classify_from_category(poi_category)
        if atm:
            return atm, 1.0
        group, conf = cls.classify_from_context(contextual_attrs)
        if group:
            return group, conf
        return None, 0.0

    @classmethod
    def validate_description(cls, text: str) -> bool:
        lower = text.lower()
        for term in cls.PROHIBITED_TERMS:
            if term in lower:
                return False
        return True
