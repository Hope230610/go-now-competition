"""Safety level enum — tracks cross-session crisis protection state."""

import enum


class SafetyLevel(str, enum.Enum):
    """Safety protection level for a device/user.

    State machine:
        NONE → ELEVATED (after 1 crisis)
        ELEVATED → LOCKED (after 2+ crises in 24h)
        ELEVATED → NONE (after 7 days with no crisis)
        LOCKED → NONE (after 7 days with no crisis)
    """

    NONE = "none"
    ELEVATED = "elevated"
    LOCKED = "locked"
