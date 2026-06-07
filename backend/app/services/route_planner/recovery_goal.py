"""RecoveryGoal — formal recovery goal enum and mapping.

Replaces loose string-based needs with typed, testable domain objects.
Each RecoveryGoal represents a distinct emotional recovery intent.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass


class RecoveryGoal(str, enum.Enum):
    """Formal recovery goals for emotional state transitions."""

    RESTORE_ENERGY = "restore_energy"
    REDUCE_STIMULATION = "reduce_stimulation"
    LIGHT_SOCIAL = "light_social"
    RELEASE_PRESSURE = "release_pressure"
    SEEK_NOVELTY = "seek_novelty"


# ---------------------------------------------------------------------------
# Display labels (Chinese)
# ---------------------------------------------------------------------------

GOAL_LABELS: dict[RecoveryGoal, str] = {
    RecoveryGoal.RESTORE_ENERGY: "恢复能量",
    RecoveryGoal.REDUCE_STIMULATION: "降低刺激",
    RecoveryGoal.LIGHT_SOCIAL: "轻度社交",
    RecoveryGoal.RELEASE_PRESSURE: "释放压力",
    RecoveryGoal.SEEK_NOVELTY: "寻找新鲜",
}

GOAL_DESCRIPTIONS: dict[RecoveryGoal, str] = {
    RecoveryGoal.RESTORE_ENERGY: "帮助你从疲惫状态恢复一点能量",
    RecoveryGoal.REDUCE_STIMULATION: "帮助你远离喧嚣，找到内心的平静",
    RecoveryGoal.LIGHT_SOCIAL: "在轻松的社交氛围中找到陪伴感",
    RecoveryGoal.RELEASE_PRESSURE: "帮助释放积压的压力，找回自在",
    RecoveryGoal.SEEK_NOVELTY: "发现新鲜事物，打破沉闷感",
}


def get_goal_label(goal: RecoveryGoal) -> str:
    """Return Chinese display label for a recovery goal."""
    return GOAL_LABELS.get(goal, "恢复")


def get_goal_description(goal: RecoveryGoal) -> str:
    """Return one-line recovery intent description."""
    return GOAL_DESCRIPTIONS.get(goal, "帮助你找到适合的状态")


# ---------------------------------------------------------------------------
# Emotion → RecoveryGoal mapping
# ---------------------------------------------------------------------------

_EMOTION_GOAL_MAP: dict[str, RecoveryGoal] = {
    # Fatigue / low energy
    "fatigue": RecoveryGoal.RESTORE_ENERGY,
    "tired": RecoveryGoal.RESTORE_ENERGY,
    "exhausted": RecoveryGoal.RESTORE_ENERGY,
    "drained": RecoveryGoal.RESTORE_ENERGY,
    # Low mood / sadness
    "sadness": RecoveryGoal.RESTORE_ENERGY,
    "low_mood": RecoveryGoal.RESTORE_ENERGY,
    "down": RecoveryGoal.RESTORE_ENERGY,
    # Stress / pressure
    "stress": RecoveryGoal.RELEASE_PRESSURE,
    "pressure": RecoveryGoal.RELEASE_PRESSURE,
    "tense": RecoveryGoal.RELEASE_PRESSURE,
    # Anxiety / overwhelm
    "anxiety": RecoveryGoal.REDUCE_STIMULATION,
    "overwhelmed": RecoveryGoal.REDUCE_STIMULATION,
    "overstimulated": RecoveryGoal.REDUCE_STIMULATION,
    # Boredom / restlessness
    "boredom": RecoveryGoal.SEEK_NOVELTY,
    "bored": RecoveryGoal.SEEK_NOVELTY,
    "restless": RecoveryGoal.SEEK_NOVELTY,
    # Loneliness
    "loneliness": RecoveryGoal.LIGHT_SOCIAL,
    "lonely": RecoveryGoal.LIGHT_SOCIAL,
    "isolated": RecoveryGoal.LIGHT_SOCIAL,
    # Positive emotions — map to enjoyment
    "happy": RecoveryGoal.SEEK_NOVELTY,
    "excited": RecoveryGoal.SEEK_NOVELTY,
    "peaceful": RecoveryGoal.RESTORE_ENERGY,
}

# Default fallback
_DEFAULT_GOAL = RecoveryGoal.RESTORE_ENERGY


def resolve_goal_from_emotion(emotion: str) -> RecoveryGoal:
    """Map an emotion tag to a RecoveryGoal.

    Returns RESTORE_ENERGY as fallback for unknown emotions.
    """
    return _EMOTION_GOAL_MAP.get(emotion.lower().strip(), _DEFAULT_GOAL)


# ---------------------------------------------------------------------------
# Need → RecoveryGoal resolution (backward compatibility)
# ---------------------------------------------------------------------------

_NEED_GOAL_MAP: dict[str, RecoveryGoal] = {
    "recover": RecoveryGoal.RESTORE_ENERGY,
    "deep_rest": RecoveryGoal.RESTORE_ENERGY,
    "comfort": RecoveryGoal.RESTORE_ENERGY,
    "uplift": RecoveryGoal.RESTORE_ENERGY,
    "release": RecoveryGoal.RELEASE_PRESSURE,
    "decompress": RecoveryGoal.REDUCE_STIMULATION,
    "calm": RecoveryGoal.REDUCE_STIMULATION,
    "stimulate": RecoveryGoal.SEEK_NOVELTY,
    "connect": RecoveryGoal.LIGHT_SOCIAL,
    "enjoy": RecoveryGoal.SEEK_NOVELTY,
    "channel": RecoveryGoal.SEEK_NOVELTY,
    "savor": RecoveryGoal.RESTORE_ENERGY,
    "explore": RecoveryGoal.SEEK_NOVELTY,
}


def resolve_goal_from_need(need: str) -> RecoveryGoal:
    """Resolve RecoveryGoal from an existing EmotionNeedResult.need field.

    Provides backward compatibility with the string-based need system.
    """
    return _NEED_GOAL_MAP.get(need.lower().strip(), _DEFAULT_GOAL)


# ---------------------------------------------------------------------------
# RecoveryGoal → scene-type affinity matrix
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class SceneAffinity:
    """Affinity score between a RecoveryGoal and a scene type."""

    scene_type: str
    score: float


# Goal → scene affinity (higher = better fit)
_GOAL_SCENE_AFFINITY: dict[RecoveryGoal, dict[str, float]] = {
    RecoveryGoal.RESTORE_ENERGY: {
        "quiet_cafe": 0.90,
        "park_bench": 0.85,
        "bookstore": 0.80,
        "river_walk": 0.75,
        "nature_trail": 0.75,
        "spa": 0.85,
        "viewpoint": 0.60,
        "community_space": 0.40,
        "art_space": 0.35,
        "indie_shop": 0.30,
        "market": 0.20,
        "open_square": 0.15,
    },
    RecoveryGoal.REDUCE_STIMULATION: {
        "nature_trail": 0.90,
        "park_bench": 0.85,
        "quiet_cafe": 0.80,
        "bookstore": 0.75,
        "spa": 0.80,
        "river_walk": 0.70,
        "viewpoint": 0.60,
        "community_space": 0.30,
        "art_space": 0.25,
        "indie_shop": 0.20,
        "market": 0.10,
        "open_square": 0.15,
    },
    RecoveryGoal.LIGHT_SOCIAL: {
        "quiet_cafe": 0.80,
        "community_space": 0.85,
        "market": 0.75,
        "art_space": 0.70,
        "bookstore": 0.60,
        "open_square": 0.65,
        "indie_shop": 0.55,
        "park_bench": 0.40,
        "river_walk": 0.35,
        "nature_trail": 0.25,
        "viewpoint": 0.40,
        "spa": 0.30,
    },
    RecoveryGoal.RELEASE_PRESSURE: {
        "nature_trail": 0.85,
        "river_walk": 0.80,
        "open_square": 0.75,
        "park_bench": 0.70,
        "viewpoint": 0.70,
        "quiet_cafe": 0.50,
        "spa": 0.65,
        "community_space": 0.40,
        "art_space": 0.35,
        "indie_shop": 0.30,
        "bookstore": 0.30,
        "market": 0.25,
    },
    RecoveryGoal.SEEK_NOVELTY: {
        "art_space": 0.90,
        "market": 0.85,
        "indie_shop": 0.80,
        "viewpoint": 0.75,
        "community_space": 0.70,
        "open_square": 0.60,
        "nature_trail": 0.55,
        "river_walk": 0.50,
        "bookstore": 0.50,
        "quiet_cafe": 0.35,
        "park_bench": 0.25,
        "spa": 0.30,
    },
}

_DEFAULT_AFFINITY = 0.3


def get_goal_scene_affinity(goal: RecoveryGoal, scene_type: str) -> float:
    """Return affinity score (0.0–1.0) between a RecoveryGoal and scene type.

    Returns 0.3 as default for unknown scene types.
    """
    goal_affinities = _GOAL_SCENE_AFFINITY.get(goal, {})
    return goal_affinities.get(scene_type, _DEFAULT_AFFINITY)
