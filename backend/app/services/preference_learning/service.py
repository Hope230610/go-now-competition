"""PreferenceLearningService — EMA-based preference profile updates."""

from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.route import UserPreferenceProfile
from app.schemas.route import ParsedIntent

logger = logging.getLogger(__name__)

_EMA_ALPHA = 0.85  # History weight

# Reward signals by event type
_EVENT_REWARDS: dict[str, float] = {
    "poi_arrive": 1.0,
    "route_complete": 1.2,
    "route_abort": -0.3,
    "route_select": 0.5,
    "route_view": 0.0,  # No preference signal from viewing
    "route_start": 0.3,
}

# Dwell-time adjustment thresholds
_DWELL_LONG_RATIO = 1.5   # Stayed 1.5x longer than expected → boost
_DWELL_SHORT_RATIO = 0.5  # Left in half the expected time → reduce
_DWELL_LONG_REWARD = 1.3
_DWELL_SHORT_REWARD = 0.6


def _get_expected_dwell(scene_type: str) -> int:
    """Get expected dwell time for a scene type in minutes.

    Uses DEFAULT_DWELL_MINUTES from stop_scene_mapping when available,
    falls back to 30 minutes.
    """
    try:
        from app.services.route_planner.stop_scene_mapping import DEFAULT_DWELL_MINUTES
        return DEFAULT_DWELL_MINUTES.get(scene_type, 30)
    except ImportError:
        return 30


def build_cold_start_preferences(intent: ParsedIntent) -> dict[str, float]:
    """Build temporary preference weights from ParsedIntent for cold-start users.

    Does NOT write to database. Returns a scene_preferences dict that can be
    passed directly to the route optimizer as preference_profile.
    """
    prefs: dict[str, float] = {}

    # Map mood to relevant scene preferences
    mood_scene_map = {
        "fatigue": {"quiet_cafe": 0.7, "park_bench": 0.6, "spa": 0.6},
        "stress": {"nature_trail": 0.7, "river_walk": 0.6, "spa": 0.6},
        "anxiety": {"quiet_cafe": 0.7, "bookstore": 0.6, "park_bench": 0.6},
        "boredom": {"art_space": 0.7, "indie_shop": 0.6, "market": 0.6},
        "loneliness": {"community_space": 0.7, "market": 0.6, "open_square": 0.6},
        "sadness": {"nature_trail": 0.7, "river_walk": 0.6, "quiet_cafe": 0.5},
        "frustration": {"nature_trail": 0.7, "open_square": 0.6, "river_walk": 0.5},
        "restlessness": {"nature_trail": 0.7, "art_space": 0.6, "indie_shop": 0.6},
    }
    mood_prefs = mood_scene_map.get(intent.mood, {})
    prefs.update(mood_prefs)

    # Food preference
    if intent.food_required:
        prefs["market"] = max(prefs.get("market", 0), 0.6)

    # Companion-based preferences
    if intent.companions in ("couple", "friends"):
        prefs["open_square"] = max(prefs.get("open_square", 0), 0.5)
    elif intent.companions == "solo":
        prefs["bookstore"] = max(prefs.get("bookstore", 0), 0.5)

    # Walking preference affects nature scenes
    if intent.walking_preference == "active":
        prefs["nature_trail"] = max(prefs.get("nature_trail", 0), 0.6)
        prefs["river_walk"] = max(prefs.get("river_walk", 0), 0.6)

    return prefs


async def build_fused_preferences(
    user_id: int,
    db: AsyncSession,
    parsed_intent: ParsedIntent | None = None,
) -> dict[str, float]:
    """Build fused preference weights combining cold-start and historical data.

    Uses weighted blend: w = α·cold_start + (1-α)·user_history
    where α = max(0.3, 1 - n/50), n = number of historical events.

    For new users (no history), returns cold-start preferences.
    For users with history, blends cold-start with learned preferences.
    """
    service = PreferenceLearningService(db)
    profile = await service.get_profile(user_id)

    # Get historical preferences
    history_prefs: dict[str, float] = {}
    event_count = 0
    if profile and profile.scene_preferences:
        history_prefs = dict(profile.scene_preferences)
        # Estimate event count from preference diversity
        event_count = len(history_prefs) * 3  # rough estimate

    # Build cold-start preferences
    cold_start_prefs: dict[str, float] = {}
    if parsed_intent:
        cold_start_prefs = build_cold_start_preferences(parsed_intent)
    else:
        # Use global averages as cold-start baseline
        cold_start_prefs = _default_scene_preferences()

    if not history_prefs:
        # No history: pure cold-start
        return cold_start_prefs

    # Compute fusion weight α
    alpha = max(0.3, 1.0 - event_count / 50.0)

    # Blend: merge all keys from both sources
    all_keys = set(cold_start_prefs.keys()) | set(history_prefs.keys())
    fused: dict[str, float] = {}
    for key in all_keys:
        cold_val = cold_start_prefs.get(key, 0.5)
        hist_val = history_prefs.get(key, 0.5)
        fused[key] = alpha * cold_val + (1 - alpha) * hist_val

    logger.info(
        "build_fused_preferences: user=%d alpha=%.2f cold_keys=%d hist_keys=%d fused_keys=%d",
        user_id, alpha, len(cold_start_prefs), len(history_prefs), len(fused),
    )
    return fused


def _default_scene_preferences() -> dict[str, float]:
    """Default scene preferences for users with no intent or history."""
    return {
        "quiet_cafe": 0.5,
        "park_bench": 0.5,
        "nature_trail": 0.5,
        "river_walk": 0.5,
        "market": 0.5,
        "bookstore": 0.5,
        "art_space": 0.5,
        "spa": 0.5,
    }


class PreferenceLearningService:
    """Build and update user preference profiles from feedback events."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_profile(self, user_id: int) -> UserPreferenceProfile | None:
        """Get existing preference profile for a user."""
        stmt = select(UserPreferenceProfile).where(
            UserPreferenceProfile.user_id == user_id
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_or_create_profile(
        self, user_id: int
    ) -> UserPreferenceProfile:
        """Get or create an empty preference profile."""
        profile = await self.get_profile(user_id)
        if profile is not None:
            return profile

        profile = UserPreferenceProfile(
            user_id=user_id,
            scene_preferences={},
            tag_preferences={},
            constraint_tendencies={},
        )
        self.db.add(profile)
        await self.db.flush()
        await self.db.refresh(profile)
        return profile

    async def initialize_from_intent(
        self, user_id: int, intent: ParsedIntent
    ) -> UserPreferenceProfile:
        """Initialize preference profile from declared user intent.

        Used for cold-start: converts intent_parser output to initial preferences.
        """
        profile = await self.get_or_create_profile(user_id)

        if not profile.scene_preferences:
            # Initialize from food preference
            food_scene_map = {
                "foodie": {"food_experience": 0.7, "market": 0.6},
                "casual": {"cafe_ambient": 0.6, "comfort_food": 0.6},
                "none": {},
            }
            food_prefs = food_scene_map.get(intent.food_required, {})
            for scene, score in food_prefs.items():
                profile.scene_preferences[scene] = score

            # Initialize from queue tolerance
            profile.constraint_tendencies["queue_tolerance"] = intent.queue_tolerance

            # Initialize from walking preference
            profile.constraint_tendencies["walking_preference"] = intent.walking_preference

            await self.db.flush()
            logger.info(
                "PreferenceLearning: initialized profile for user %s from intent",
                user_id,
            )

        return profile

    async def update_from_event(
        self,
        user_id: int,
        event_type: str,
        scene_type: str | None = None,
        metadata: dict | None = None,
    ) -> None:
        """Update preference profile using EMA based on a feedback event.

        preference[scene] = α * current + (1-α) * reward

        When event_type is poi_arrive and metadata contains dwell_minutes,
        the reward is adjusted based on actual vs expected dwell time:
        - Long stay (>1.5x expected): reward boosted to 1.3
        - Short stay (<0.5x expected): reward reduced to 0.6
        """
        base_reward = _EVENT_REWARDS.get(event_type, 0.0)
        if base_reward == 0.0 or scene_type is None:
            return

        # Dwell-time adjustment for poi_arrive events
        reward = base_reward
        if event_type == "poi_arrive" and metadata and "dwell_minutes" in metadata:
            dwell_minutes = metadata["dwell_minutes"]
            expected = _get_expected_dwell(scene_type)
            if expected > 0:
                ratio = dwell_minutes / expected
                if ratio >= _DWELL_LONG_RATIO:
                    reward = _DWELL_LONG_REWARD
                    logger.info(
                        "Dwell boost: user=%s scene=%s dwell=%d expected=%d ratio=%.2f reward=%.1f",
                        user_id, scene_type, dwell_minutes, expected, ratio, reward,
                    )
                elif ratio <= _DWELL_SHORT_RATIO:
                    reward = _DWELL_SHORT_REWARD
                    logger.info(
                        "Dwell reduce: user=%s scene=%s dwell=%d expected=%d ratio=%.2f reward=%.1f",
                        user_id, scene_type, dwell_minutes, expected, ratio, reward,
                    )

        profile = await self.get_or_create_profile(user_id)
        current = profile.scene_preferences.get(scene_type, 0.5)

        new_value = _EMA_ALPHA * current + (1 - _EMA_ALPHA) * reward
        new_value = max(0.0, min(1.0, new_value))

        profile.scene_preferences[scene_type] = round(new_value, 4)

        # Update tag_preferences with EMA when tags are provided
        if metadata and "tags" in metadata:
            tags = metadata["tags"]
            for tag in tags:
                tag_current = profile.tag_preferences.get(tag, 0.5)
                tag_new = _EMA_ALPHA * tag_current + (1 - _EMA_ALPHA) * reward
                tag_new = max(0.0, min(1.0, tag_new))
                profile.tag_preferences[tag] = round(tag_new, 4)

        # Update constraint_tendencies with last-known values
        if metadata and "constraint_tendencies" in metadata:
            for key, value in metadata["constraint_tendencies"].items():
                if value is not None:
                    profile.constraint_tendencies[key] = value

        await self.db.flush()
        logger.info(
            "PreferenceLearning: user=%s scene=%s %.3f -> %.3f (event=%s, reward=%.1f)",
            user_id, scene_type, current, new_value, event_type, reward,
        )

    async def get_preference_weights(
        self, user_id: int
    ) -> dict[str, float]:
        """Get preference weights for route scoring.

        Returns scene_type -> float dict. Empty dict if no profile.
        """
        profile = await self.get_profile(user_id)
        if profile is None:
            return {}
        return dict(profile.scene_preferences)
