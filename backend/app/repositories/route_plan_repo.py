"""RoutePlanRepository — CRUD for route plans and their stops."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.route import RoutePlan, RoutePlanStatus, RouteStop

logger = logging.getLogger(__name__)


class RoutePlanRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_plan(
        self,
        *,
        user_session_id: str,
        emotion_state: dict,
        constraint_json: dict,
        tradeoff_labels_json: dict | None = None,
    ) -> RoutePlan:
        plan = RoutePlan(
            user_session_id=user_session_id,
            emotion_state=emotion_state,
            constraint_json=constraint_json,
            tradeoff_labels_json=tradeoff_labels_json,
            status=RoutePlanStatus.ACTIVE.value,
        )
        self.db.add(plan)
        await self.db.flush()
        logger.info("Created route plan id=%s session=%s", plan.id, user_session_id)
        return plan

    async def create_stops(
        self,
        route_plan_id: int,
        stops: list[dict],
    ) -> list[RouteStop]:
        route_stops: list[RouteStop] = []
        for s in stops:
            stop = RouteStop(
                route_plan_id=route_plan_id,
                poi_id=s["poi_id"],
                stop_order=s["stop_order"],
                arrival_time=s.get("arrival_time"),
                dwell_minutes=s["dwell_minutes"],
                transport_mode=s.get("transport_mode"),
                leg_duration_seconds=s.get("leg_duration_seconds"),
            )
            self.db.add(stop)
            route_stops.append(stop)
        await self.db.flush()
        logger.info(
            "Created %d stops for route plan id=%s",
            len(route_stops),
            route_plan_id,
        )
        return route_stops

    async def get_plan(self, route_plan_id: int) -> RoutePlan | None:
        stmt = (
            select(RoutePlan)
            .where(RoutePlan.id == route_plan_id)
            .options(selectinload(RoutePlan.stops))
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_plan_by_public_id(self, public_id: str) -> RoutePlan | None:
        stmt = (
            select(RoutePlan)
            .where(RoutePlan.public_id == public_id)
            .options(selectinload(RoutePlan.stops))
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_history(
        self,
        user_session_id: str,
        limit: int = 20,
    ) -> list[RoutePlan]:
        stmt = (
            select(RoutePlan)
            .where(RoutePlan.user_session_id == user_session_id)
            .options(selectinload(RoutePlan.stops))
            .order_by(RoutePlan.created_at.desc())
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def update_status(
        self,
        route_plan_id: int,
        status: str,
    ) -> None:
        stmt = (
            update(RoutePlan)
            .where(RoutePlan.id == route_plan_id)
            .values(
                status=status,
                updated_at=datetime.now(timezone.utc),
            )
        )
        await self.db.execute(stmt)
        await self.db.flush()
        logger.info("Updated route plan id=%s status=%s", route_plan_id, status)

    async def update_stop_status(
        self,
        stop_id: int,
        is_completed: bool = False,
        skipped_reason: str | None = None,
    ) -> None:
        stmt = (
            update(RouteStop)
            .where(RouteStop.id == stop_id)
            .values(
                is_completed=is_completed,
                skipped_reason=skipped_reason,
            )
        )
        await self.db.execute(stmt)
        await self.db.flush()
        logger.info("Updated stop id=%s completed=%s", stop_id, is_completed)

    async def update_tradeoff_labels(
        self,
        route_plan_id: int,
        tradeoff_labels_json: dict,
    ) -> None:
        stmt = (
            update(RoutePlan)
            .where(RoutePlan.id == route_plan_id)
            .values(
                tradeoff_labels_json=tradeoff_labels_json,
                updated_at=datetime.now(timezone.utc),
            )
        )
        await self.db.execute(stmt)
        await self.db.flush()
        logger.info("Updated tradeoff labels for route plan id=%s", route_plan_id)
