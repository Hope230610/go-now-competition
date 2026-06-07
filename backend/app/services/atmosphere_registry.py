"""Atmosphere Registry - in-memory cache for atmosphere data."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.discovery.atmosphere import Atmosphere
from app.models.discovery.emotion_space_edges import PlaceAtmosphereEdge


class AtmosphereRegistry:
    """In-memory cache for Atmosphere entities."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._atmospheres: dict[str, Atmosphere] = {}
        self._by_group: dict[str, list[Atmosphere]] = {}
        self._loaded = False

    async def _ensure_loaded(self) -> None:
        if not self._loaded:
            await self.load()

    async def load(self) -> None:
        result = await self._session.execute(select(Atmosphere))
        rows = result.scalars().all()
        self._atmospheres = {a.atmosphere_id: a for a in rows}
        self._by_group = {}
        for a in rows:
            self._by_group.setdefault(a.group, []).append(a)
        self._loaded = True

    def invalidate(self) -> None:
        self._atmospheres.clear()
        self._by_group.clear()
        self._loaded = False

    async def get_all(self) -> list[Atmosphere]:
        await self._ensure_loaded()
        return list(self._atmospheres.values())

    async def get_by_id(self, atmosphere_id: str) -> Atmosphere | None:
        await self._ensure_loaded()
        return self._atmospheres.get(atmosphere_id)

    async def get_by_group(self, group: str) -> list[Atmosphere]:
        await self._ensure_loaded()
        return list(self._by_group.get(group, []))

    async def get_for_place(
        self, place_id: int, primary_atmosphere_id: str | None,
    ) -> tuple[Atmosphere | None, list[dict]]:
        """Return (primary_atmosphere, secondary_list) for a place."""
        await self._ensure_loaded()
        primary = self._atmospheres.get(primary_atmosphere_id) if primary_atmosphere_id else None

        stmt = (
            select(PlaceAtmosphereEdge)
            .where(PlaceAtmosphereEdge.place_id == place_id)
            .order_by(PlaceAtmosphereEdge.weight.desc())
        )
        result = await self._session.execute(stmt)
        edges = result.scalars().all()

        secondary = []
        for edge in edges:
            if edge.atmosphere_id == primary_atmosphere_id:
                continue
            atm = self._atmospheres.get(edge.atmosphere_id)
            if atm:
                secondary.append({
                    "atmosphere_id": edge.atmosphere_id,
                    "group": atm.group,
                    "weight": edge.weight,
                })

        return primary, secondary
