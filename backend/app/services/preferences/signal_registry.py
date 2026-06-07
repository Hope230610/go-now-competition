"""Signal taxonomy — closed set of preference signal keys.

The taxonomy is the binding constraint on what the system may learn
from behavior events. Only signals defined here can be extracted,
persisted, and used in scoring/intervention.

Categories:
  A. Environment Preference — where the user likes to be
  B. Decision Style — how the user makes choices
  C. Recovery Pattern — what helps the user recover
  D. Behavioral Rhythm — when the user acts
"""

from __future__ import annotations

from enum import Enum


class SignalCategory(str, Enum):
    ENVIRONMENT_PREFERENCE = "environment_preference"
    DECISION_STYLE = "decision_style"
    RECOVERY_PATTERN = "recovery_pattern"
    BEHAVIORAL_RHYTHM = "behavioral_rhythm"


# A. Environment Preference
INDOOR_AFFINITY = "indoor_affinity"
OUTDOOR_AFFINITY = "outdoor_affinity"
QUIET_SPACE_AFFINITY = "quiet_space_affinity"
SOCIAL_SPACE_AFFINITY = "social_space_affinity"
NIGHT_SPACE_AFFINITY = "night_space_affinity"
NATURE_AFFINITY = "nature_affinity"

# B. Decision Style
EXPLORATION_TENDENCY = "exploration_tendency"
ROUTINE_DEPENDENCE = "routine_dependence"
NOVELTY_TOLERANCE = "novelty_tolerance"
CHOICE_OVERLOAD_SENSITIVITY = "choice_overload_sensitivity"
HESITATION_TENDENCY = "hesitation_tendency"

# C. Recovery Pattern
WALKING_RECOVERY = "walking_recovery"
COFFEE_RECOVERY = "coffee_recovery"
SOLITUDE_RECOVERY = "solitude_recovery"
AMBIENT_RECOVERY = "ambient_recovery"
MOVEMENT_RECOVERY = "movement_recovery"

# D. Behavioral Rhythm
LATE_NIGHT_ACTIVITY = "late_night_activity"
AFTER_WORK_RECOVERY = "after_work_recovery"
WEEKEND_ESCAPE_PATTERN = "weekend_escape_pattern"
SHORT_ESCAPE_PREFERENCE = "short_escape_preference"

# All signal keys
SIGNAL_KEYS: set[str] = {
    INDOOR_AFFINITY, OUTDOOR_AFFINITY, QUIET_SPACE_AFFINITY,
    SOCIAL_SPACE_AFFINITY, NIGHT_SPACE_AFFINITY, NATURE_AFFINITY,
    EXPLORATION_TENDENCY, ROUTINE_DEPENDENCE, NOVELTY_TOLERANCE,
    CHOICE_OVERLOAD_SENSITIVITY, HESITATION_TENDENCY,
    WALKING_RECOVERY, COFFEE_RECOVERY, SOLITUDE_RECOVERY,
    AMBIENT_RECOVERY, MOVEMENT_RECOVERY,
    LATE_NIGHT_ACTIVITY, AFTER_WORK_RECOVERY,
    WEEKEND_ESCAPE_PATTERN, SHORT_ESCAPE_PREFERENCE,
}

# Category membership
_CATEGORY_MAP: dict[str, SignalCategory] = {}
for _key in {INDOOR_AFFINITY, OUTDOOR_AFFINITY, QUIET_SPACE_AFFINITY,
             SOCIAL_SPACE_AFFINITY, NIGHT_SPACE_AFFINITY, NATURE_AFFINITY}:
    _CATEGORY_MAP[_key] = SignalCategory.ENVIRONMENT_PREFERENCE
for _key in {EXPLORATION_TENDENCY, ROUTINE_DEPENDENCE, NOVELTY_TOLERANCE,
             CHOICE_OVERLOAD_SENSITIVITY, HESITATION_TENDENCY}:
    _CATEGORY_MAP[_key] = SignalCategory.DECISION_STYLE
for _key in {WALKING_RECOVERY, COFFEE_RECOVERY, SOLITUDE_RECOVERY,
             AMBIENT_RECOVERY, MOVEMENT_RECOVERY}:
    _CATEGORY_MAP[_key] = SignalCategory.RECOVERY_PATTERN
for _key in {LATE_NIGHT_ACTIVITY, AFTER_WORK_RECOVERY,
             WEEKEND_ESCAPE_PATTERN, SHORT_ESCAPE_PREFERENCE}:
    _CATEGORY_MAP[_key] = SignalCategory.BEHAVIORAL_RHYTHM

# Default half-lives (days) by category
DEFAULT_HALF_LIFE: dict[SignalCategory, float] = {
    SignalCategory.ENVIRONMENT_PREFERENCE: 14.0,
    SignalCategory.RECOVERY_PATTERN: 14.0,
    SignalCategory.DECISION_STYLE: 30.0,
    SignalCategory.BEHAVIORAL_RHYTHM: 21.0,
}

# Rolling window defaults (days) by category
DEFAULT_WINDOW_DAYS: dict[SignalCategory, int] = {
    SignalCategory.ENVIRONMENT_PREFERENCE: 30,
    SignalCategory.RECOVERY_PATTERN: 7,
    SignalCategory.DECISION_STYLE: 30,
    SignalCategory.BEHAVIORAL_RHYTHM: 90,
}

# Minimum observation count before signal is usable
MIN_OBSERVATIONS = 3


def is_valid_signal_key(key: str) -> bool:
    """Check if a signal key belongs to the closed taxonomy."""
    return key in SIGNAL_KEYS


def get_category(key: str) -> SignalCategory:
    """Get the category for a signal key. Raises ValueError if unknown."""
    cat = _CATEGORY_MAP.get(key)
    if cat is None:
        raise ValueError(f"Unknown signal key: {key!r}")
    return cat


def get_half_life(key: str) -> float:
    """Get the default half-life in days for a signal key."""
    return DEFAULT_HALF_LIFE[get_category(key)]


def get_window_days(key: str) -> int:
    """Get the default rolling window in days for a signal key."""
    return DEFAULT_WINDOW_DAYS[get_category(key)]
