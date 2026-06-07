from __future__ import annotations

import logging
import math
import os
import time
from dataclasses import dataclass

import httpx

logger = logging.getLogger(__name__)

WALKING_SPEED_MPS = 1.39  # 5 km/h
_CACHE_TTL = 3600
_DEFAULT_CITY = "北京"
_MODE_MAP = {
    "walking": "/v3/direction/walking",
    "driving": "/v3/direction/driving",
    "transit": "/v3/direction/transit/integrated",
}


@dataclass
class RouteResult:
    distance_m: int
    duration_s: int
    estimated: bool = False
    mode: str = "walking"


class AmapRouteClient:
    def __init__(self, api_key: str | None = None, city: str = _DEFAULT_CITY):
        self._api_key = api_key or os.environ.get("AMAP_API_KEY", "")
        self._city = city
        self._cache: dict[str, tuple[RouteResult, float]] = {}

    def _cache_key(
        self, origin_lng: float, origin_lat: float,
        dest_lng: float, dest_lat: float, mode: str,
    ) -> str:
        return f"{origin_lng},{origin_lat}-{dest_lng},{dest_lat}-{mode}"

    def _get_cached(self, key: str) -> RouteResult | None:
        entry = self._cache.get(key)
        if entry is None:
            return None
        result, expiry = entry
        if time.time() < expiry:
            return result
        del self._cache[key]
        return None

    def _set_cache(self, key: str, result: RouteResult) -> None:
        self._cache[key] = (result, time.time() + _CACHE_TTL)

    async def get_route(
        self,
        origin_lng: float,
        origin_lat: float,
        dest_lng: float,
        dest_lat: float,
        mode: str = "walking",
    ) -> RouteResult:
        if not self._api_key:
            return self._haversine_fallback(
                origin_lng, origin_lat, dest_lng, dest_lat, mode,
            )

        key = self._cache_key(origin_lng, origin_lat, dest_lng, dest_lat, mode)
        cached = self._get_cached(key)
        if cached is not None:
            return cached

        try:
            result = await self._fetch_route(
                origin_lng, origin_lat, dest_lng, dest_lat, mode,
            )
            self._set_cache(key, result)
            return result
        except Exception:
            logger.warning(
                "amap_route_client.fetch_failed, falling back to haversine",
                exc_info=True,
            )
            return self._haversine_fallback(
                origin_lng, origin_lat, dest_lng, dest_lat, mode,
            )

    async def get_walking_route(
        self, origin_lng: float, origin_lat: float,
        dest_lng: float, dest_lat: float,
    ) -> RouteResult:
        return await self.get_route(origin_lng, origin_lat, dest_lng, dest_lat, "walking")

    async def get_driving_route(
        self, origin_lng: float, origin_lat: float,
        dest_lng: float, dest_lat: float,
    ) -> RouteResult:
        return await self.get_route(origin_lng, origin_lat, dest_lng, dest_lat, "driving")

    async def get_transit_route(
        self, origin_lng: float, origin_lat: float,
        dest_lng: float, dest_lat: float,
    ) -> RouteResult:
        return await self.get_route(origin_lng, origin_lat, dest_lng, dest_lat, "transit")

    @staticmethod
    def select_transport_mode(distance_m: float) -> str:
        if distance_m <= 5000:
            return "walking"
        return "driving"

    async def _fetch_route(
        self,
        origin_lng: float,
        origin_lat: float,
        dest_lng: float,
        dest_lat: float,
        mode: str,
    ) -> RouteResult:
        path = _MODE_MAP.get(mode, _MODE_MAP["walking"])
        origin = f"{origin_lng},{origin_lat}"
        destination = f"{dest_lng},{dest_lat}"

        params: dict[str, str | int] = {
            "key": self._api_key,
            "origin": origin,
            "destination": destination,
        }
        if mode == "transit":
            params["city"] = self._city

        url = f"https://restapi.amap.com{path}"

        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()

        if data.get("status") != "1":
            raise ValueError(f"Amap API error: {data.get('info', 'unknown')}")

        return self._parse_response(data, mode)

    @staticmethod
    def _parse_response(data: dict, mode: str) -> RouteResult:
        route = data.get("route", {})

        if mode == "walking":
            paths = route.get("paths", [])
            if not paths:
                raise ValueError("No walking path found")
            path = paths[0]
            distance = int(path.get("distance", 0))
            duration = int(path.get("duration", 0))

        elif mode == "driving":
            paths = route.get("paths", [])
            if not paths:
                raise ValueError("No driving path found")
            path = paths[0]
            distance = int(path.get("distance", 0))
            duration = int(path.get("duration", 0))

        else:
            transits = route.get("transits", [])
            if not transits:
                raise ValueError("No transit route found")
            transit = transits[0]
            distance = int(transit.get("distance", 0))
            duration = int(transit.get("duration", 0))

        return RouteResult(
            distance_m=distance,
            duration_s=duration,
            estimated=False,
            mode=mode,
        )

    @staticmethod
    def _haversine_fallback(
        origin_lng: float, origin_lat: float,
        dest_lng: float, dest_lat: float,
        mode: str,
    ) -> RouteResult:
        R = 6_371_000
        lat1, lat2 = math.radians(origin_lat), math.radians(dest_lat)
        dlat = math.radians(dest_lat - origin_lat)
        dlng = math.radians(dest_lng - origin_lng)
        a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlng / 2) ** 2
        distance = int(R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)))
        duration = int(distance / WALKING_SPEED_MPS)

        return RouteResult(
            distance_m=distance,
            duration_s=duration,
            estimated=True,
            mode=mode,
        )
