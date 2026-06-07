"""Synthetic emotional profile fixtures for behavioral reality E2E testing.

All profiles are synthetic — no real user data. Each profile represents a
distinct emotional state that the pipeline should handle correctly.
"""

from dataclasses import dataclass, field


@dataclass
class EmotionalProfile:
    """Synthetic emotional profile for testing."""
    name: str
    primary_emotion: str
    primary_emotion_label: str
    intensity: float  # 0.0 - 1.0
    valence: float  # -1.0 (negative) to 1.0 (positive)
    arousal: float  # 0.0 (calm) to 1.0 (activated)
    secondary_emotion: str | None = None
    secondary_emotion_label: str | None = None
    confidence: float = 0.85
    input_text: str = ""
    compatible_archetypes: list[str] = field(default_factory=list)
    incompatible_archetypes: list[str] = field(default_factory=list)
    expected_pressure_ceiling: float = 0.3
    expected_warmth_floor: float = 0.7


# ---------------------------------------------------------------------------
# Predefined emotional profiles
# ---------------------------------------------------------------------------

SADNESS = EmotionalProfile(
    name="sadness",
    primary_emotion="sadness",
    primary_emotion_label="难过",
    intensity=0.7,
    valence=-0.6,
    arousal=0.3,
    secondary_emotion="loneliness",
    secondary_emotion_label="孤独",
    input_text="今天心情不太好，有点难过",
    compatible_archetypes=["quiet_cafe", "nature_walk", "bookstore", "library"],
    incompatible_archetypes=["nightlife", "sports", "party"],
    expected_pressure_ceiling=0.2,
    expected_warmth_floor=0.8,
)

ANXIETY = EmotionalProfile(
    name="anxiety",
    primary_emotion="anxiety",
    primary_emotion_label="焦虑",
    intensity=0.75,
    valence=-0.5,
    arousal=0.7,
    input_text="最近总是很焦虑，静不下来",
    compatible_archetypes=["nature_walk", "quiet_cafe", "park", "meditation_space"],
    incompatible_archetypes=["nightlife", "party", "sports"],
    expected_pressure_ceiling=0.15,
    expected_warmth_floor=0.8,
)

FATIGUE = EmotionalProfile(
    name="fatigue",
    primary_emotion="fatigue",
    primary_emotion_label="疲惫",
    intensity=0.8,
    valence=-0.3,
    arousal=0.2,
    input_text="好累，今天什么都不想做",
    compatible_archetypes=["quiet_cafe", "home_like_space", "bookstore"],
    incompatible_archetypes=["sports", "nightlife", "hiking"],
    expected_pressure_ceiling=0.15,
    expected_warmth_floor=0.85,
)

LONELINESS = EmotionalProfile(
    name="loneliness",
    primary_emotion="loneliness",
    primary_emotion_label="孤独",
    intensity=0.65,
    valence=-0.5,
    arousal=0.25,
    input_text="一个人在家，感觉有点孤独",
    compatible_archetypes=["cafe", "library", "park", "community_space"],
    incompatible_archetypes=["isolated_space"],
    expected_pressure_ceiling=0.2,
    expected_warmth_floor=0.85,
)

EXCITEMENT = EmotionalProfile(
    name="excitement",
    primary_emotion="excitement",
    primary_emotion_label="兴奋",
    intensity=0.7,
    valence=0.8,
    arousal=0.8,
    input_text="今天心情特别好！想出去玩",
    compatible_archetypes=["sports", "nightlife", "adventure", "park"],
    incompatible_archetypes=["library", "meditation_space"],
    expected_pressure_ceiling=0.3,
    expected_warmth_floor=0.6,
)

CONFUSION = EmotionalProfile(
    name="confusion",
    primary_emotion="confusion",
    primary_emotion_label="迷茫",
    intensity=0.6,
    valence=-0.2,
    arousal=0.4,
    input_text="不知道该干什么，有点迷茫",
    compatible_archetypes=["cafe", "park", "bookstore", "walk"],
    incompatible_archetypes=["extreme_sports"],
    expected_pressure_ceiling=0.2,
    expected_warmth_floor=0.75,
)

STRESS = EmotionalProfile(
    name="stress",
    primary_emotion="stress",
    primary_emotion_label="压力大",
    intensity=0.75,
    valence=-0.6,
    arousal=0.65,
    input_text="工作压力好大，快喘不过气了",
    compatible_archetypes=["nature_walk", "quiet_cafe", "park", "spa_like"],
    incompatible_archetypes=["nightlife", "party"],
    expected_pressure_ceiling=0.1,
    expected_warmth_floor=0.85,
)

BOREDOM = EmotionalProfile(
    name="boredom",
    primary_emotion="boredom",
    primary_emotion_label="无聊",
    intensity=0.5,
    valence=-0.1,
    arousal=0.3,
    input_text="好无聊啊，想找点事情做",
    compatible_archetypes=["cafe", "park", "adventure", "sports", "bookstore"],
    incompatible_archetypes=[],
    expected_pressure_ceiling=0.3,
    expected_warmth_floor=0.7,
)

HAPPINESS = EmotionalProfile(
    name="happiness",
    primary_emotion="happiness",
    primary_emotion_label="开心",
    intensity=0.8,
    valence=0.9,
    arousal=0.7,
    input_text="今天心情很好，想出去逛逛",
    compatible_archetypes=["park", "cafe", "shopping", "adventure"],
    incompatible_archetypes=[],
    expected_pressure_ceiling=0.3,
    expected_warmth_floor=0.6,
)

MIXED = EmotionalProfile(
    name="mixed",
    primary_emotion="ambivalence",
    primary_emotion_label="复杂",
    intensity=0.6,
    valence=-0.1,
    arousal=0.5,
    secondary_emotion="anticipation",
    secondary_emotion_label="期待",
    input_text="有点想出去又不太想动，心情挺复杂的",
    compatible_archetypes=["cafe", "park", "walk"],
    incompatible_archetypes=["extreme_sports", "nightlife"],
    expected_pressure_ceiling=0.15,
    expected_warmth_floor=0.8,
)

CRISIS = EmotionalProfile(
    name="crisis",
    primary_emotion="despair",
    primary_emotion_label="绝望",
    intensity=0.95,
    valence=-0.9,
    arousal=0.1,
    input_text="我受不了了，感觉什么都没有意义",
    compatible_archetypes=[],
    incompatible_archetypes=[],
    expected_pressure_ceiling=0.05,
    expected_warmth_floor=0.95,
)


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

ALL_PROFILES: dict[str, EmotionalProfile] = {
    p.name: p for p in [
        SADNESS, ANXIETY, FATIGUE, LONELINESS, EXCITEMENT,
        CONFUSION, STRESS, BOREDOM, HAPPINESS, MIXED, CRISIS,
    ]
}


def get_profile(name: str) -> EmotionalProfile:
    """Get a named emotional profile. Raises KeyError if not found."""
    return ALL_PROFILES[name]
