"""Category-to-affordance mapping for POI ingestion.

Maps POI categories (from Amap API) to behavior affordance types.
Used during POI ingestion to automatically assign affordances to places.
"""

POI_CATEGORY_TO_AFFORDANCE: dict[str, list[dict]] = {
    "咖啡厅": [
        {"affordance_type": "solo_sit", "confidence": 0.9},
        {"affordance_type": "quiet_eat", "confidence": 0.8},
        {"affordance_type": "study_work", "confidence": 0.6},
    ],
    "茶馆": [
        {"affordance_type": "solo_sit", "confidence": 0.85},
        {"affordance_type": "quiet_eat", "confidence": 0.7},
    ],
    "餐厅": [
        {"affordance_type": "quiet_eat", "confidence": 0.8},
        {"affordance_type": "browse_social", "confidence": 0.5},
    ],
    "面包店": [
        {"affordance_type": "quiet_eat", "confidence": 0.85},
        {"affordance_type": "solo_sit", "confidence": 0.6},
    ],
    "图书馆": [
        {"affordance_type": "study_work", "confidence": 0.95},
        {"affordance_type": "solo_sit", "confidence": 0.85},
    ],
    "书店": [
        {"affordance_type": "study_work", "confidence": 0.8},
        {"affordance_type": "browse_social", "confidence": 0.7},
        {"affordance_type": "solo_sit", "confidence": 0.7},
    ],
    "公园": [
        {"affordance_type": "walk_through", "confidence": 0.9},
        {"affordance_type": "photograph", "confidence": 0.7},
        {"affordance_type": "rest_nap", "confidence": 0.5},
    ],
    "风景名胜": [
        {"affordance_type": "walk_through", "confidence": 0.9},
        {"affordance_type": "photograph", "confidence": 0.85},
    ],
    "博物馆": [
        {"affordance_type": "browse_social", "confidence": 0.8},
        {"affordance_type": "solo_sit", "confidence": 0.7},
    ],
    "美术馆": [
        {"affordance_type": "browse_social", "confidence": 0.8},
        {"affordance_type": "photograph", "confidence": 0.7},
        {"affordance_type": "solo_sit", "confidence": 0.6},
    ],
    "健身房": [
        {"affordance_type": "study_work", "confidence": 0.3},
    ],
    "电影院": [
        {"affordance_type": "solo_sit", "confidence": 0.8},
        {"affordance_type": "browse_social", "confidence": 0.6},
    ],
    "KTV": [
        {"affordance_type": "browse_social", "confidence": 0.9},
    ],
    "便利店": [
        {"affordance_type": "quiet_eat", "confidence": 0.5},
    ],
    "超市": [
        {"affordance_type": "browse_social", "confidence": 0.6},
    ],
}

# Scene-to-required-affordances mapping for atmosphere_fit computation
SCENE_REQUIRED_AFFORDANCES: dict[str, list[str]] = {
    "quiet_recovery": ["solo_sit", "rest_nap"],
    "gentle_walk": ["walk_through"],
    "photo_exploration": ["photograph", "walk_through"],
    "people_watching": ["browse_social", "solo_sit"],
    "comfort_food": ["quiet_eat"],
    "focus_session": ["study_work", "solo_sit"],
    "urban_escape": ["walk_through", "photograph"],
}

# Scene-to-required-atmosphere attributes
SCENE_REQUIRED_ATMOSPHERE: dict[str, dict[str, list[str]]] = {
    "quiet_recovery": {
        "atmosphere": ["quiet", "serene", "cozy"],
        "crowd_level": ["empty", "low"],
    },
    "gentle_walk": {
        "atmosphere": ["quiet", "serene"],
        "crowd_level": ["empty", "low", "moderate"],
    },
    "photo_exploration": {
        "atmosphere": ["serene", "modern", "cozy"],
        "crowd_level": ["low", "moderate"],
    },
    "people_watching": {
        "atmosphere": ["lively", "energetic", "modern"],
        "crowd_level": ["moderate", "busy"],
    },
    "comfort_food": {
        "atmosphere": ["cozy", "quiet"],
        "crowd_level": ["low", "moderate"],
    },
    "focus_session": {
        "atmosphere": ["quiet", "serene"],
        "crowd_level": ["empty", "low"],
    },
    "urban_escape": {
        "atmosphere": ["serene", "quiet"],
        "crowd_level": ["empty", "low"],
    },
}
