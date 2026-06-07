"""Feature flag for Action Intelligence Engine."""

from functools import lru_cache

from app.core.config import get_settings


def is_action_intelligence_enabled() -> bool:
    """Check if Action Intelligence features are enabled."""
    return get_settings().ACTION_INTELLIGENCE_ENABLED
