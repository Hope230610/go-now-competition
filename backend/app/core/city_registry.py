"""City registry — in-memory cache of active cities for fast lookup."""

from __future__ import annotations

import math

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.discovery.city import City

logger = structlog.get_logger(__name__)


class CityNotFoundError(Exception):
    """Raised when a city is not found in the registry."""


class CityRegistry:
    """In-memory registry of active cities.

    Load once at startup, then serve lookups without DB hits.
    """

    def __init__(self, cities: list[City]):
        self._by_id: dict[int, City] = {c.id: c for c in cities}
        self._by_name: dict[str, City] = {c.name: c for c in cities}
        self._active = [c for c in cities if c.is_active]

    @classmethod
    async def load(cls, db: AsyncSession) -> CityRegistry:
        """Load all active cities from DB."""
        result = await db.execute(
            select(City).where(City.is_active == True)
        )
        cities = list(result.scalars().all())
        logger.info("city_registry.loaded", count=len(cities))
        return cls(cities)

    def get_by_id(self, city_id: int) -> City:
        city = self._by_id.get(city_id)
        if not city:
            raise CityNotFoundError(f"City id={city_id} not found")
        return city

    def get_by_name(self, name: str) -> City:
        city = self._by_name.get(name)
        if not city:
            raise CityNotFoundError(f"City '{name}' not found")
        return city

    def get_nearest(self, lat: float, lng: float) -> City:
        """Find the nearest active city center to the given coordinates."""
        if not self._active:
            raise CityNotFoundError("No active cities")

        def haversine(c: City) -> float:
            lat1, lng1 = math.radians(lat), math.radians(lng)
            lat2, lng2 = math.radians(c.center_lat), math.radians(c.center_lng)
            dlat = lat2 - lat1
            dlng = lng2 - lng1
            a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlng / 2) ** 2
            return 2 * 6371.0 * math.asin(math.sqrt(a))

        return min(self._active, key=haversine)

    @property
    def all_active(self) -> list[City]:
        return list(self._active)


_global_registry: CityRegistry | None = None


def get_city_registry() -> CityRegistry | None:
    return _global_registry


def set_city_registry(registry: CityRegistry) -> None:
    """Set the global registry instance after async load."""
    global _global_registry
    _global_registry = registry
