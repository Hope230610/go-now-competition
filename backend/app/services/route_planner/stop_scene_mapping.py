"""Stop-type to scene-id mapping.

Each stop type in a recovery sequence maps to one or more scene_ids
that ScenePlaceMatcher can query for candidate POIs.
"""

from __future__ import annotations

from app.services.route_planner.scene_profile import (
    SceneProfile,
    get_scene_profile,
)


# ---------------------------------------------------------------------------
# stop_type → list of candidate scene_ids (ordered by relevance)
# ---------------------------------------------------------------------------

STOP_SCENE_MAP: dict[str, list[str]] = {
    # --- Recovery & rest ---
    "rest": [
        "quiet_recovery",
        "solo_rest",
        "cafe_ambient",
    ],
    "restorative_environment": [
        "nature_walk",
        "scenic_view",
        "park_relax",
    ],

    # --- Light activity ---
    "light_activity": [
        "gentle_walk",
        "urban_stroll",
        "park_relax",
    ],
    "walk": [
        "nature_walk",
        "urban_stroll",
        "scenic_view",
    ],

    # --- Release & soothing ---
    "release": [
        "outdoor_activity",
        "nature_walk",
        "urban_stroll",
    ],
    "soothe": [
        "cafe_ambient",
        "quiet_recovery",
        "spa_relax",
    ],

    # --- Pleasure & comfort ---
    "pleasure": [
        "food_experience",
        "dessert_shop",
        "entertainment_light",
    ],
    "comfort": [
        "cafe_ambient",
        "comfort_food",
        "quiet_recovery",
    ],

    # --- Exploration ---
    "explore": [
        "urban_explore",
        "discovery",
        "market_browse",
    ],
    "interact": [
        "market_browse",
        "social_activity",
        "entertainment_light",
    ],
    "immerse": [
        "cultural_venue",
        "exhibition",
        "entertainment_active",
    ],

    # --- Enjoyment ---
    "enjoy": [
        "food_experience",
        "entertainment_active",
        "scenic_view",
    ],

    # --- Fallback ---
    "relax": [
        "cafe_ambient",
        "park_relax",
        "quiet_recovery",
    ],
}


def get_scene_ids_for_stop(stop_type: str) -> list[str]:
    """Return candidate scene_ids for a given stop type.

    Falls back to ["cafe_ambient", "park_relax"] if the stop type is unknown.
    """
    return STOP_SCENE_MAP.get(stop_type, ["cafe_ambient", "park_relax"])


# ---------------------------------------------------------------------------
# Default dwell times per stop type (minutes)
# ---------------------------------------------------------------------------

DEFAULT_DWELL_MINUTES: dict[str, int] = {
    "rest": 30,
    "restorative_environment": 40,
    "light_activity": 35,
    "walk": 25,
    "release": 30,
    "soothe": 35,
    "pleasure": 40,
    "comfort": 30,
    "explore": 40,
    "interact": 45,
    "immerse": 50,
    "enjoy": 40,
    "relax": 30,
}


# ---------------------------------------------------------------------------
# Stop type Chinese labels for UI
# ---------------------------------------------------------------------------

STOP_TYPE_LABELS: dict[str, str] = {
    "rest": "慢下来",
    "restorative_environment": "恢复性环境",
    "light_activity": "轻度活动",
    "walk": "散步",
    "release": "释放",
    "soothe": "舒缓",
    "pleasure": "愉悦",
    "comfort": "舒适",
    "explore": "探索",
    "interact": "互动",
    "immerse": "沉浸",
    "enjoy": "享受",
    "relax": "放松",
}


def get_scene_profiles_for_stop(stop_type: str) -> dict[str, SceneProfile]:
    """Return SceneProfile for each scene_id mapped to a stop type.

    Returns a dict of scene_id → SceneProfile for all scenes in the
    STOP_SCENE_MAP entry for the given stop_type.
    """
    scene_ids = get_scene_ids_for_stop(stop_type)
    return {sid: get_scene_profile(sid) for sid in scene_ids}
