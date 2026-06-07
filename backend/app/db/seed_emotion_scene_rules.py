"""Seed data for emotion-to-scene mapping rules.

Deterministic rules that map emotion tags + intensity ranges
to scene candidates with base confidence scores.
"""

DEFAULT_EMOTION_SCENE_RULES = [
    # 疲劳 (fatigue) → quiet_recovery (primary), comfort_food (secondary)
    {
        "emotion_tag": "疲劳",
        "intensity_min": 5.0,
        "intensity_max": 10.0,
        "scene_id": "quiet_recovery",
        "base_confidence": 0.85,
        "weight": 1.0,
    },
    {
        "emotion_tag": "疲劳",
        "intensity_min": 3.0,
        "intensity_max": 7.0,
        "scene_id": "comfort_food",
        "base_confidence": 0.45,
        "weight": 0.8,
    },
    {
        "emotion_tag": "疲劳",
        "intensity_min": 1.0,
        "intensity_max": 5.0,
        "scene_id": "gentle_walk",
        "base_confidence": 0.40,
        "weight": 0.7,
    },

    # 压力 (stress) → quiet_recovery (primary), urban_escape (secondary)
    {
        "emotion_tag": "压力",
        "intensity_min": 5.0,
        "intensity_max": 10.0,
        "scene_id": "quiet_recovery",
        "base_confidence": 0.80,
        "weight": 1.0,
    },
    {
        "emotion_tag": "压力",
        "intensity_min": 3.0,
        "intensity_max": 8.0,
        "scene_id": "urban_escape",
        "base_confidence": 0.65,
        "weight": 0.9,
    },
    {
        "emotion_tag": "压力",
        "intensity_min": 1.0,
        "intensity_max": 5.0,
        "scene_id": "gentle_walk",
        "base_confidence": 0.50,
        "weight": 0.7,
    },

    # 无聊 (boredom) → gentle_walk (primary), photo_exploration (secondary)
    {
        "emotion_tag": "无聊",
        "intensity_min": 3.0,
        "intensity_max": 10.0,
        "scene_id": "gentle_walk",
        "base_confidence": 0.75,
        "weight": 1.0,
    },
    {
        "emotion_tag": "无聊",
        "intensity_min": 4.0,
        "intensity_max": 10.0,
        "scene_id": "photo_exploration",
        "base_confidence": 0.65,
        "weight": 0.9,
    },
    {
        "emotion_tag": "无聊",
        "intensity_min": 2.0,
        "intensity_max": 6.0,
        "scene_id": "people_watching",
        "base_confidence": 0.45,
        "weight": 0.7,
    },

    # 孤独 (loneliness) → people_watching (primary), comfort_food (secondary)
    {
        "emotion_tag": "孤独",
        "intensity_min": 3.0,
        "intensity_max": 10.0,
        "scene_id": "people_watching",
        "base_confidence": 0.70,
        "weight": 1.0,
    },
    {
        "emotion_tag": "孤独",
        "intensity_min": 5.0,
        "intensity_max": 10.0,
        "scene_id": "comfort_food",
        "base_confidence": 0.55,
        "weight": 0.8,
    },

    # 低落 (down) → comfort_food (primary), quiet_recovery (secondary)
    {
        "emotion_tag": "低落",
        "intensity_min": 3.0,
        "intensity_max": 10.0,
        "scene_id": "comfort_food",
        "base_confidence": 0.70,
        "weight": 1.0,
    },
    {
        "emotion_tag": "低落",
        "intensity_min": 5.0,
        "intensity_max": 10.0,
        "scene_id": "quiet_recovery",
        "base_confidence": 0.60,
        "weight": 0.8,
    },

    # 焦虑 (anxiety) → quiet_recovery (primary), focus_session (secondary)
    {
        "emotion_tag": "焦虑",
        "intensity_min": 4.0,
        "intensity_max": 10.0,
        "scene_id": "quiet_recovery",
        "base_confidence": 0.75,
        "weight": 1.0,
    },
    {
        "emotion_tag": "焦虑",
        "intensity_min": 2.0,
        "intensity_max": 7.0,
        "scene_id": "focus_session",
        "base_confidence": 0.50,
        "weight": 0.7,
    },

    # 好奇心 (curiosity) → photo_exploration (primary), gentle_walk (secondary)
    {
        "emotion_tag": "好奇心",
        "intensity_min": 2.0,
        "intensity_max": 10.0,
        "scene_id": "photo_exploration",
        "base_confidence": 0.80,
        "weight": 1.0,
    },
    {
        "emotion_tag": "好奇心",
        "intensity_min": 1.0,
        "intensity_max": 6.0,
        "scene_id": "gentle_walk",
        "base_confidence": 0.55,
        "weight": 0.8,
    },

    # 想要活动 (want_activity) → gentle_walk (primary), urban_escape (secondary)
    {
        "emotion_tag": "想要活动",
        "intensity_min": 2.0,
        "intensity_max": 10.0,
        "scene_id": "gentle_walk",
        "base_confidence": 0.75,
        "weight": 1.0,
    },
    {
        "emotion_tag": "想要活动",
        "intensity_min": 4.0,
        "intensity_max": 10.0,
        "scene_id": "urban_escape",
        "base_confidence": 0.60,
        "weight": 0.8,
    },

    # 想要专注 (want_focus) → focus_session (primary)
    {
        "emotion_tag": "想要专注",
        "intensity_min": 2.0,
        "intensity_max": 10.0,
        "scene_id": "focus_session",
        "base_confidence": 0.85,
        "weight": 1.0,
    },

    # 想要逃离 (want_escape) → urban_escape (primary), quiet_recovery (secondary)
    {
        "emotion_tag": "想要逃离",
        "intensity_min": 3.0,
        "intensity_max": 10.0,
        "scene_id": "urban_escape",
        "base_confidence": 0.80,
        "weight": 1.0,
    },
    {
        "emotion_tag": "想要逃离",
        "intensity_min": 5.0,
        "intensity_max": 10.0,
        "scene_id": "quiet_recovery",
        "base_confidence": 0.50,
        "weight": 0.7,
    },

    # 需要安慰 (need_comfort) → comfort_food (primary), quiet_recovery (secondary)
    {
        "emotion_tag": "需要安慰",
        "intensity_min": 3.0,
        "intensity_max": 10.0,
        "scene_id": "comfort_food",
        "base_confidence": 0.80,
        "weight": 1.0,
    },
    {
        "emotion_tag": "需要安慰",
        "intensity_min": 4.0,
        "intensity_max": 10.0,
        "scene_id": "quiet_recovery",
        "base_confidence": 0.55,
        "weight": 0.7,
    },

    # 想要社交感 (want_social) → people_watching (primary)
    {
        "emotion_tag": "想要社交感",
        "intensity_min": 2.0,
        "intensity_max": 10.0,
        "scene_id": "people_watching",
        "base_confidence": 0.75,
        "weight": 1.0,
    },

    # 疲惫 (exhausted) → quiet_recovery (primary)
    {
        "emotion_tag": "疲惫",
        "intensity_min": 5.0,
        "intensity_max": 10.0,
        "scene_id": "quiet_recovery",
        "base_confidence": 0.90,
        "weight": 1.0,
    },
    {
        "emotion_tag": "疲惫",
        "intensity_min": 3.0,
        "intensity_max": 7.0,
        "scene_id": "comfort_food",
        "base_confidence": 0.40,
        "weight": 0.7,
    },
]
