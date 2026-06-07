"""Emotion → Need → Recovery Sequence mapping.

Each emotion maps to a recovery need, a route style, and an ordered
list of stop types that form an emotional recovery arc.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RecoveryProfile:
    """Defines the recovery arc for an emotion state."""

    need: str
    route_style: str
    sequence: tuple[str, ...]


# ---------------------------------------------------------------------------
# Primary mapping — emotion tag → RecoveryProfile
# ---------------------------------------------------------------------------

RECOVERY_PROFILES: dict[str, RecoveryProfile] = {
    # Fatigue / low energy
    "fatigue": RecoveryProfile(
        need="recover",
        route_style="low_pressure",
        sequence=("rest", "light_activity", "restorative_environment"),
    ),
    "tired": RecoveryProfile(
        need="recover",
        route_style="low_pressure",
        sequence=("rest", "light_activity", "restorative_environment"),
    ),
    "exhausted": RecoveryProfile(
        need="deep_rest",
        route_style="ultra_low_pressure",
        sequence=("rest", "restorative_environment"),
    ),

    # Stress / pressure
    "stress": RecoveryProfile(
        need="release",
        route_style="gentle_release",
        sequence=("release", "soothe", "pleasure"),
    ),
    "pressure": RecoveryProfile(
        need="release",
        route_style="gentle_release",
        sequence=("release", "soothe", "pleasure"),
    ),
    "anxiety": RecoveryProfile(
        need="calm",
        route_style="calming",
        sequence=("soothe", "rest", "restorative_environment"),
    ),
    "overwhelmed": RecoveryProfile(
        need="decompress",
        route_style="calming",
        sequence=("soothe", "rest", "restorative_environment"),
    ),

    # Boredom / restlessness
    "boredom": RecoveryProfile(
        need="stimulate",
        route_style="explorative",
        sequence=("explore", "interact", "immerse"),
    ),
    "restless": RecoveryProfile(
        need="stimulate",
        route_style="explorative",
        sequence=("explore", "interact", "immerse"),
    ),
    "bored": RecoveryProfile(
        need="stimulate",
        route_style="explorative",
        sequence=("explore", "interact", "immerse"),
    ),

    # Low mood / sadness
    "low_mood": RecoveryProfile(
        need="uplift",
        route_style="gentle_comfort",
        sequence=("comfort", "light_activity", "pleasure"),
    ),
    "sadness": RecoveryProfile(
        need="comfort",
        route_style="gentle_comfort",
        sequence=("comfort", "light_activity", "pleasure"),
    ),
    "lonely": RecoveryProfile(
        need="connect",
        route_style="social_light",
        sequence=("comfort", "interact", "pleasure"),
    ),

    # Positive energy — already feeling good
    "happy": RecoveryProfile(
        need="enjoy",
        route_style="celebratory",
        sequence=("explore", "pleasure", "enjoy"),
    ),
    "excited": RecoveryProfile(
        need="channel",
        route_style="active",
        sequence=("explore", "interact", "enjoy"),
    ),
    "peaceful": RecoveryProfile(
        need="savor",
        route_style="slow_enjoyment",
        sequence=("rest", "restorative_environment", "enjoy"),
    ),
}

# Fallback for unknown emotions
FALLBACK_PROFILE = RecoveryProfile(
    need="explore",
    route_style="balanced",
    sequence=("relax", "walk", "enjoy"),
)


def get_recovery_profile(emotion: str) -> RecoveryProfile:
    """Look up recovery profile by emotion tag.

    Returns the fallback profile if the emotion is not mapped.
    """
    return RECOVERY_PROFILES.get(emotion.lower(), FALLBACK_PROFILE)
