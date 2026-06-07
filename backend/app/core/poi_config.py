"""POI API configuration — API keys, quota, and rate limits."""

from __future__ import annotations

from pydantic_settings import BaseSettings


class POIConfig(BaseSettings):
    """Configuration for POI API clients."""

    AMAP_API_KEY: str = ""
    AMAP_BASE_URL: str = "https://restapi.amap.com/v3/place"

    # Rate limiting
    AMAP_RATE_LIMIT_PER_MIN: int = 50
    AMAP_DAILY_QUOTA: int = 5000
    AMAP_QUOTA_WARNING_THRESHOLD: float = 0.8

    # Cache
    POI_CACHE_TTL_HOURS: int = 24

    # Search defaults
    DEFAULT_SEARCH_RADIUS: int = 3000  # meters
    DEFAULT_SEARCH_LIMIT: int = 20

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }


_poi_config: POIConfig | None = None


def get_poi_config() -> POIConfig:
    global _poi_config
    if _poi_config is None:
        _poi_config = POIConfig()
    return _poi_config
