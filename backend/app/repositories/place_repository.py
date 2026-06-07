"""Repository for Place CRUD and geo queries."""

from __future__ import annotations

import math
from typing import Sequence

from sqlalchemy import func, select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.discovery.place import Place, PlaceEmotion


# Earth's radius in km for Haversine
_EARTH_RADIUS_KM = 6371.0


def _haversine_sql(lat: float, lng: float) -> func:
    """Build SQL Haversine distance expression (in km) from a fixed point."""
    lat_rad = math.radians(lat)
    lng_rad = math.radians(lng)
    return func.acos(
        func.cos(lat_rad)
        * func.cos(func.radians(Place.latitude))
        * func.cos(func.radians(Place.longitude) - lng_rad)
        + func.sin(lat_rad)
        * func.sin(func.radians(Place.latitude))
    ) * _EARTH_RADIUS_KM


class PlaceRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def find_by_id(self, place_id: int) -> Place | None:
        result = await self.db.execute(
            select(Place).where(Place.id == place_id)
        )
        return result.scalar_one_or_none()

    async def find_by_city(
        self, city_id: int, limit: int = 50, offset: int = 0
    ) -> Sequence[Place]:
        result = await self.db.execute(
            select(Place)
            .where(Place.city_id == city_id)
            .order_by(Place.name)
            .limit(limit)
            .offset(offset)
        )
        return result.scalars().all()

    async def find_nearby(
        self,
        lat: float,
        lng: float,
        radius_km: float = 5.0,
        city_id: int | None = None,
        limit: int = 20,
    ) -> Sequence[tuple[Place, float]]:
        """Find places within radius_km, returning (place, distance_km) tuples."""
        distance_expr = _haversine_sql(lat, lng)
        conditions = [distance_expr <= radius_km]
        if city_id is not None:
            conditions.append(Place.city_id == city_id)

        result = await self.db.execute(
            select(Place, distance_expr.label("distance_km"))
            .where(and_(*conditions))
            .order_by(distance_expr.asc())
            .limit(limit)
        )
        return result.all()

    async def find_by_emotion(
        self,
        emotion_label: str,
        city_id: int | None = None,
        limit: int = 20,
    ) -> Sequence[Place]:
        query = (
            select(Place)
            .join(PlaceEmotion)
            .where(PlaceEmotion.emotion_label == emotion_label)
            .distinct()
        )
        if city_id is not None:
            query = query.where(Place.city_id == city_id)
        query = query.limit(limit)

        result = await self.db.execute(query)
        return result.scalars().all()

    async def upsert_from_poi(
        self, poi_data: dict, city_id: int
    ) -> Place:
        """Insert or update a place from POI API data.

        Matches on poi_source + poi_source_id for dedup.
        """
        poi_source = poi_data.get("poi_source", "amap")
        poi_source_id = poi_data.get("poi_source_id")

        existing = None
        if poi_source_id:
            result = await self.db.execute(
                select(Place).where(
                    and_(
                        Place.poi_source == poi_source,
                        Place.poi_source_id == poi_source_id,
                    )
                )
            )
            existing = result.scalar_one_or_none()

        if existing:
            existing.name = poi_data.get("name", existing.name)
            existing.address = poi_data.get("address", existing.address)
            existing.latitude = poi_data.get("latitude", existing.latitude)
            existing.longitude = poi_data.get("longitude", existing.longitude)
            existing.place_type = poi_data.get("place_type", existing.place_type)
            existing.tags = poi_data.get("tags", existing.tags)
            existing.city_id = city_id
            await self.db.flush()
            return existing

        place = Place(
            name=poi_data["name"],
            address=poi_data.get("address"),
            city=poi_data.get("city", ""),
            district=poi_data.get("district"),
            latitude=poi_data["latitude"],
            longitude=poi_data["longitude"],
            place_type=poi_data.get("place_type", "unknown"),
            avg_stay_minutes=poi_data.get("avg_stay_minutes"),
            tags=poi_data.get("tags"),
            source=poi_data.get("source", "amap"),
            city_id=city_id,
            poi_source=poi_source,
            poi_source_id=poi_source_id,
            geofence_radius=poi_data.get("geofence_radius"),
        )
        self.db.add(place)
        await self.db.flush()
        return place

    async def find_by_scene(
        self,
        scene_id: str,
        lat: float | None = None,
        lng: float | None = None,
        radius_km: float = 5.0,
        limit: int = 10,
    ) -> Sequence[Place]:
        """Find places associated with a scene, optionally near a location."""
        from app.models.discovery.place_scene import PlaceScene

        query = (
            select(Place)
            .join(PlaceScene, Place.id == PlaceScene.place_id)
            .where(PlaceScene.scene_id == scene_id)
            .distinct()
        )

        if lat is not None and lng is not None:
            distance_expr = _haversine_sql(lat, lng)
            query = query.where(distance_expr <= radius_km)
            query = query.order_by(distance_expr.asc())
        else:
            query = query.order_by(Place.name)

        query = query.limit(limit)
        result = await self.db.execute(query)
        return result.scalars().all()

    async def find_by_affordance(
        self,
        affordance_type: str,
        lat: float | None = None,
        lng: float | None = None,
        radius_km: float = 5.0,
        limit: int = 10,
    ) -> Sequence[Place]:
        """Find places that support a specific behavior affordance."""
        from app.models.discovery.behavior_affordance import BehaviorAffordance

        query = (
            select(Place)
            .join(BehaviorAffordance, Place.id == BehaviorAffordance.place_id)
            .where(BehaviorAffordance.affordance_type == affordance_type)
            .distinct()
        )

        if lat is not None and lng is not None:
            distance_expr = _haversine_sql(lat, lng)
            query = query.where(distance_expr <= radius_km)
            query = query.order_by(distance_expr.asc())
        else:
            query = query.order_by(Place.name)

        query = query.limit(limit)
        result = await self.db.execute(query)
        return result.scalars().all()
