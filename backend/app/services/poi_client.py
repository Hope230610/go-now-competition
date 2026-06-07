"""Amap (高德) POI client — fetches places from 高德 Web Service API.

Implements rate limiting, caching, and graceful degradation.
"""

from __future__ import annotations

import asyncio
import time
from collections import defaultdict

import httpx
import structlog

from app.core.poi_config import get_poi_config

logger = structlog.get_logger(__name__)


class POIRateLimitError(Exception):
    """Raised when daily API quota is exhausted."""


class AmapClient:
    """Client for 高德 Web Service POI search API."""

    def __init__(self, api_key: str | None = None):
        cfg = get_poi_config()
        self._api_key = api_key or cfg.AMAP_API_KEY
        self._base_url = cfg.AMAP_BASE_URL
        self._rate_limit = cfg.AMAP_RATE_LIMIT_PER_MIN
        self._daily_quota = cfg.AMAP_DAILY_QUOTA
        self._warning_threshold = cfg.AMAP_QUOTA_WARNING_THRESHOLD

        # Rate limiting state
        self._request_timestamps: list[float] = []
        self._daily_count: int = 0
        self._daily_reset_date: str = ""

        # Simple in-memory cache: key -> (data, expiry)
        self._cache: dict[str, tuple[list[dict], float]] = {}
        self._cache_ttl = cfg.POI_CACHE_TTL_HOURS * 3600

    def _cache_key(self, city: str, category: str, lat: float, lng: float, radius: int) -> str:
        return f"{city}:{category}:{lat:.4f}:{lng:.4f}:{radius}"

    def _check_cache(self, key: str) -> list[dict] | None:
        if key in self._cache:
            data, expiry = self._cache[key]
            if time.time() < expiry:
                logger.debug("poi_client.cache_hit", key=key)
                return data
            del self._cache[key]
        return None

    def _set_cache(self, key: str, data: list[dict]) -> None:
        self._cache[key] = (data, time.time() + self._cache_ttl)

    def _check_rate_limit(self) -> None:
        now = time.time()
        # Remove timestamps older than 1 minute
        self._request_timestamps = [t for t in self._request_timestamps if now - t < 60]

        if len(self._request_timestamps) >= self._rate_limit:
            raise POIRateLimitError(
                f"Rate limit exceeded: {self._rate_limit} req/min"
            )

        # Daily quota check
        today = time.strftime("%Y-%m-%d")
        if today != self._daily_reset_date:
            self._daily_count = 0
            self._daily_reset_date = today

        if self._daily_count >= self._daily_quota:
            raise POIRateLimitError(
                f"Daily quota exhausted: {self._daily_quota}"
            )

        if self._daily_count >= self._daily_quota * self._warning_threshold:
            remaining = self._daily_quota - self._daily_count
            logger.warning(
                "poi_client.quota_warning",
                daily_count=self._daily_count,
                remaining=remaining,
            )

    def _record_request(self) -> None:
        self._request_timestamps.append(time.time())
        self._daily_count += 1

    async def search_poi(
        self,
        city: str,
        category: str,
        lat: float,
        lng: float,
        radius: int = 3000,
        page: int = 1,
        page_size: int = 20,
    ) -> list[dict]:
        """Search POIs by category and location.

        Returns list of normalized POI dicts with:
        name, address, lat, lng, category, distance, poi_source_id
        """
        key = self._cache_key(city, category, lat, lng, radius)
        cached = self._check_cache(key)
        if cached is not None:
            return cached

        try:
            self._check_rate_limit()
        except POIRateLimitError:
            logger.warning("poi_client.rate_limited", city=city, category=category)
            return []

        params = {
            "key": self._api_key,
            "location": f"{lng},{lat}",
            "keywords": category,
            "city": city,
            "radius": radius,
            "page": page,
            "offset": page_size,
            "output": "JSON",
            "extensions": "all",
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    f"{self._base_url}/around", params=params
                )
                resp.raise_for_status()
                data = resp.json()

            self._record_request()

            if data.get("status") != "1":
                logger.error("poi_client.api_error", info=data.get("info"))
                return []

            pois = data.get("pois", [])
            results = []
            for poi in pois:
                loc = poi.get("location", "")
                if not loc or "," not in loc:
                    continue
                lng_str, lat_str = loc.split(",")

                biz_data = self._extract_biz_ext(poi)

                result = {
                    "name": poi.get("name", ""),
                    "address": poi.get("address", ""),
                    "latitude": float(lat_str),
                    "longitude": float(lng_str),
                    "place_type": category,
                    "poi_source": "amap",
                    "poi_source_id": poi.get("id", ""),
                    "city": city,
                    "district": poi.get("adname", ""),
                    "tags": self._extract_tags(poi),
                }

                # Merge biz_ext data (rating, price_level, photos)
                if biz_data.get("rating") is not None:
                    result["rating"] = biz_data["rating"]
                if biz_data.get("price_level") is not None:
                    result["price_level"] = biz_data["price_level"]
                if biz_data.get("photo_urls"):
                    result["photo_urls"] = biz_data["photo_urls"]

                results.append(result)

            self._set_cache(key, results)
            return results

        except httpx.HTTPError as e:
            logger.error("poi_client.http_error", error=str(e))
            return []

    def _extract_tags(self, poi: dict) -> list[str]:
        """Extract useful tags from POI data."""
        tags = []
        typecode = poi.get("type", "")
        if typecode:
            tags.append(typecode)
        biz_ext = poi.get("biz_ext", {})
        if isinstance(biz_ext, dict):
            rating = biz_ext.get("rating")
            if rating:
                tags.append(f"rating:{rating}")
            cost = biz_ext.get("cost")
            if cost:
                tags.append(f"cost:{cost}")
        return tags

    def _extract_biz_ext(self, poi: dict) -> dict:
        """Extract business extension data (rating, cost, photos).

        With extensions=all, biz_ext contains rating, cost, tag, photos.
        """
        biz_ext = poi.get("biz_ext", {})
        if not isinstance(biz_ext, dict):
            return {}

        result = {}

        # Rating: string "4.5" → float 4.5
        rating_str = biz_ext.get("rating")
        if rating_str:
            try:
                result["rating"] = float(rating_str)
            except (ValueError, TypeError):
                pass

        # Cost: string "88" → float 88.0, then normalize to price_level
        cost_str = biz_ext.get("cost")
        if cost_str:
            try:
                cost_val = float(cost_str)
                result["cost"] = cost_val
                from app.services.price_normalizer import normalize_price
                result["price_level"] = normalize_price(cost_val)
            except (ValueError, TypeError):
                pass

        # Photos from biz_ext (if available)
        photos = biz_ext.get("photos")
        if isinstance(photos, list) and photos:
            result["photo_urls"] = [
                p.get("url", "") for p in photos if isinstance(p, dict) and p.get("url")
            ]

        return result

    @property
    def daily_count(self) -> int:
        return self._daily_count

    @property
    def daily_remaining(self) -> int:
        return max(0, self._daily_quota - self._daily_count)
