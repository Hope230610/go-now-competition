"""SceneProfile — quantified emotion dimensions for scene types.

Each scene type has 8 normalized emotion dimensions that describe
its emotional properties. Used by the recovery route engine to score
how well a scene supports a given RecoveryGoal, and to derive place
emotion tags for recommendation display.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.services.route_planner.recovery_goal import (
    RecoveryGoal,
    get_goal_scene_affinity,
)


@dataclass(frozen=True)
class SceneProfile:
    """Emotion dimension scores for a scene type. All values 0.0-1.0."""

    quiet_score: float
    recovery_score: float
    social_score: float
    novelty_score: float
    energy_score: float
    nature_score: float = 0.5
    foodie_score: float = 0.5
    creative_score: float = 0.5


# ---------------------------------------------------------------------------
# Default profile for unknown scenes
# ---------------------------------------------------------------------------

DEFAULT_PROFILE = SceneProfile(
    quiet_score=0.5,
    recovery_score=0.5,
    social_score=0.5,
    novelty_score=0.5,
    energy_score=0.5,
)


# ---------------------------------------------------------------------------
# Scene profile registry — 12 core scene types
# ---------------------------------------------------------------------------

SCENE_PROFILES: dict[str, SceneProfile] = {
    "quiet_cafe": SceneProfile(
        quiet_score=0.90, recovery_score=0.80, social_score=0.20,
        novelty_score=0.30, energy_score=0.15,
        nature_score=0.10, foodie_score=0.40, creative_score=0.30,
    ),
    "park_bench": SceneProfile(
        quiet_score=0.85, recovery_score=0.85, social_score=0.15,
        novelty_score=0.20, energy_score=0.10,
        nature_score=0.90, foodie_score=0.05, creative_score=0.10,
    ),
    "bookstore": SceneProfile(
        quiet_score=0.80, recovery_score=0.70, social_score=0.20,
        novelty_score=0.50, energy_score=0.20,
        nature_score=0.10, foodie_score=0.10, creative_score=0.60,
    ),
    "river_walk": SceneProfile(
        quiet_score=0.70, recovery_score=0.75, social_score=0.25,
        novelty_score=0.40, energy_score=0.45,
        nature_score=0.80, foodie_score=0.10, creative_score=0.20,
    ),
    "viewpoint": SceneProfile(
        quiet_score=0.65, recovery_score=0.60, social_score=0.30,
        novelty_score=0.70, energy_score=0.35,
        nature_score=0.75, foodie_score=0.10, creative_score=0.20,
    ),
    "art_space": SceneProfile(
        quiet_score=0.50, recovery_score=0.40, social_score=0.50,
        novelty_score=0.85, energy_score=0.55,
        nature_score=0.10, foodie_score=0.20, creative_score=0.90,
    ),
    "indie_shop": SceneProfile(
        quiet_score=0.45, recovery_score=0.35, social_score=0.45,
        novelty_score=0.80, energy_score=0.50,
        nature_score=0.10, foodie_score=0.20, creative_score=0.70,
    ),
    "market": SceneProfile(
        quiet_score=0.15, recovery_score=0.20, social_score=0.80,
        novelty_score=0.85, energy_score=0.75,
        nature_score=0.10, foodie_score=0.85, creative_score=0.30,
    ),
    "nature_trail": SceneProfile(
        quiet_score=0.80, recovery_score=0.85, social_score=0.10,
        novelty_score=0.55, energy_score=0.50,
        nature_score=0.95, foodie_score=0.05, creative_score=0.10,
    ),
    "spa": SceneProfile(
        quiet_score=0.95, recovery_score=0.90, social_score=0.10,
        novelty_score=0.20, energy_score=0.05,
        nature_score=0.20, foodie_score=0.10, creative_score=0.10,
    ),
    "community_space": SceneProfile(
        quiet_score=0.35, recovery_score=0.40, social_score=0.85,
        novelty_score=0.50, energy_score=0.55,
        nature_score=0.15, foodie_score=0.30, creative_score=0.40,
    ),
    "open_square": SceneProfile(
        quiet_score=0.25, recovery_score=0.30, social_score=0.65,
        novelty_score=0.55, energy_score=0.70,
        nature_score=0.30, foodie_score=0.30, creative_score=0.20,
    ),
}


def get_scene_profile(scene_id: str) -> SceneProfile:
    """Look up SceneProfile by scene type ID.

    Returns DEFAULT_PROFILE (all 0.5) for unknown scene types.
    """
    return SCENE_PROFILES.get(scene_id, DEFAULT_PROFILE)


def to_emotion_profile(profile: SceneProfile) -> dict[str, float]:
    """Convert SceneProfile to emotion tag weights dict.

    Maps the 8 SceneProfile dimensions to PlaceEmotionTag names.
    Romantic is derived from quiet and inverse social.
    """
    romantic = round(0.5 * profile.quiet_score + 0.5 * (1.0 - profile.social_score), 3)
    return {
        "quiet": profile.quiet_score,
        "social": profile.social_score,
        "recovery": profile.recovery_score,
        "exploration": profile.novelty_score,
        "romantic": romantic,
        "creative": profile.creative_score,
        "nature": profile.nature_score,
        "foodie": profile.foodie_score,
    }


# ---------------------------------------------------------------------------
# Goal-specific dimension weights for affinity scoring
# ---------------------------------------------------------------------------

# Each goal emphasizes different dimensions of a scene profile.
# Weights sum to 1.0. Negative weights invert the dimension (e.g., low energy
# is good for RESTORE_ENERGY).
_GOAL_DIMENSION_WEIGHTS: dict[RecoveryGoal, dict[str, tuple[float, bool]]] = {
    RecoveryGoal.RESTORE_ENERGY: {
        # (weight, invert) — invert=True means low value is better
        "quiet_score": (0.25, False),
        "recovery_score": (0.25, False),
        "energy_score": (0.15, True),   # low energy is good
        "social_score": (0.08, True),   # low social is good
        "novelty_score": (0.07, False),
        "nature_score": (0.15, False),
        "foodie_score": (0.05, False),
    },
    RecoveryGoal.REDUCE_STIMULATION: {
        "quiet_score": (0.30, False),
        "recovery_score": (0.20, False),
        "energy_score": (0.15, True),
        "social_score": (0.10, True),
        "novelty_score": (0.05, False),
        "nature_score": (0.15, False),
        "foodie_score": (0.05, False),
    },
    RecoveryGoal.LIGHT_SOCIAL: {
        "social_score": (0.30, False),
        "quiet_score": (0.10, False),
        "recovery_score": (0.10, False),
        "novelty_score": (0.15, False),
        "energy_score": (0.10, False),
        "foodie_score": (0.15, False),
        "nature_score": (0.10, False),
    },
    RecoveryGoal.RELEASE_PRESSURE: {
        "energy_score": (0.20, False),  # some energy release is good
        "quiet_score": (0.15, False),
        "recovery_score": (0.20, False),
        "social_score": (0.08, True),
        "novelty_score": (0.15, False),
        "nature_score": (0.15, False),
        "foodie_score": (0.07, False),
    },
    RecoveryGoal.SEEK_NOVELTY: {
        "novelty_score": (0.30, False),
        "energy_score": (0.20, False),
        "social_score": (0.15, False),
        "quiet_score": (0.05, False),
        "recovery_score": (0.05, False),
        "foodie_score": (0.15, False),
        "nature_score": (0.10, False),
    },
}


def score_scene_goal_affinity(profile: SceneProfile, goal: RecoveryGoal) -> float:
    """Compute affinity score between a SceneProfile and a RecoveryGoal."""
    weights = _GOAL_DIMENSION_WEIGHTS.get(goal)
    if not weights:
        return 0.5

    dimensions = {
        "quiet_score": profile.quiet_score,
        "recovery_score": profile.recovery_score,
        "social_score": profile.social_score,
        "novelty_score": profile.novelty_score,
        "energy_score": profile.energy_score,
        "nature_score": profile.nature_score,
        "foodie_score": profile.foodie_score,
        "creative_score": profile.creative_score,
    }

    total = 0.0
    for dim_name, (weight, invert) in weights.items():
        value = dimensions.get(dim_name, 0.5)
        if invert:
            value = 1.0 - value
        total += value * weight

    return round(min(1.0, max(0.0, total)), 3)
