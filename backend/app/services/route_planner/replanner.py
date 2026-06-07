"""RouteReplanner — dynamic route replanning for in-progress routes.

Supports replanning from a checkpoint: preserves completed stops,
computes remaining time/distance budget, and generates new subsequent
stops using the RouteOptimizer.
"""

from __future__ import annotations

import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.route import RouteEvent
from app.schemas.route import (
    ConstraintSet,
    RoutePlan,
    RouteReplanRequest,
    RouteReplanResponse,
    RouteStop,
    RouteLeg,
    RouteScore,
    RouteScoreBreakdown,
    RouteExplanation,
)
from app.services.poi_universe.models import UnifiedPOI
from app.services.route_optimizer.optimizer import RouteOptimizer, ScoredRoute
from app.services.route_solver.solver import ConstraintSolver
from app.services.route_planner.recovery_goal import RecoveryGoal
from app.services.route_planner.timeline_generator import RouteTimelineGenerator
from app.domain.emotion_graph.graph import get_emotion_route_graph

logger = logging.getLogger(__name__)


@dataclass
class ReplanContext:
    """Context recovered from route_events for replanning."""

    original_route_id: str
    completed_stops: list[dict] = field(default_factory=list)
    skipped_stops: list[str] = field(default_factory=list)
    total_stops_planned: int = 0
    time_used_minutes: int = 0
    last_location_lat: float = 0.0
    last_location_lng: float = 0.0
    last_leave_time: datetime | None = None


class RouteReplanner:
    """Replan an in-progress route from a checkpoint."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self._optimizer = RouteOptimizer()
        self._solver = ConstraintSolver()

    async def replan(
        self,
        request: RouteReplanRequest,
        original_route: RoutePlan | None = None,
    ) -> RouteReplanResponse:
        """Replan a route based on completed stops and updated constraints.

        Args:
            request: Replan request with completed POIs and updated constraints.
            original_route: The original RoutePlan if available (from cache).

        Returns:
            RouteReplanResponse with replanned route.
        """
        start = time.monotonic()

        # Step 1: Recover context
        context = await self._recover_context(request, original_route)

        if not context.completed_stops and not original_route:
            return RouteReplanResponse(
                route=RoutePlan(
                    route_id=str(uuid.uuid4()),
                    title="重规划路线",
                    stops=[],
                    legs=[],
                    total_distance_meters=0,
                    estimated_total_minutes=0,
                    route_score=RouteScore(
                        final_score=0.0,
                        breakdown=RouteScoreBreakdown(
                            emotion_fit=0, distance_cost=0, time_cost=0,
                            crowd_risk=0, preference_match=0, novelty=0,
                            recovery_value=0,
                        ),
                        explanation=RouteExplanation(
                            overall_summary="无原始路线数据",
                            dimension_explanations={},
                        ),
                    ),
                ),
                replan_status="unchanged",
                completed_stops_count=0,
                new_stops_count=0,
            )

        # Step 2: Calculate remaining time budget
        original_time = (
            request.updated_constraints.time_budget_minutes
            if request.updated_constraints
            else 120
        )
        remaining_time = max(15, original_time - context.time_used_minutes)

        # Step 3: Build updated constraints for the remaining portion
        remaining_constraints = self._build_remaining_constraints(
            request, remaining_time,
        )

        adjustments_applied: list[str] = []
        if remaining_time < original_time * 0.8:
            adjustments_applied.append("time_compressed")

        # Step 4: Generate new stops from the last completed location
        new_stops = await self._generate_subsequent_stops(
            lat=context.last_location_lat,
            lng=context.last_location_lng,
            constraints=remaining_constraints,
            request=request,
        )

        # Step 5: Build the replanned route
        if new_stops:
            route = self._build_replanned_route(
                context, new_stops, remaining_constraints, adjustments_applied,
            )
            replan_status = "complete"
        elif context.completed_stops:
            # No new stops possible — return completed portion only
            route = self._build_completed_only_route(context)
            replan_status = "partial"
            adjustments_applied.append("no_new_stops_found")
        else:
            route = self._build_empty_route()
            replan_status = "unchanged"

        elapsed = int((time.monotonic() - start) * 1000)
        logger.info(
            "Replan complete: status=%s, completed=%d, new=%d, elapsed=%dms",
            replan_status, len(context.completed_stops),
            len(new_stops) if new_stops else 0, elapsed,
        )

        return RouteReplanResponse(
            route=route,
            replan_status=replan_status,
            adjustments_applied=adjustments_applied,
            completed_stops_count=len(context.completed_stops),
            new_stops_count=len(new_stops) if new_stops else 0,
            remaining_time_minutes=remaining_time,
        )

    async def _recover_context(
        self,
        request: RouteReplanRequest,
        original_route: RoutePlan | None,
    ) -> ReplanContext:
        """Recover route context from events and/or cached original route."""
        context = ReplanContext(
            original_route_id=request.original_route_id,
        )

        if original_route:
            context.total_stops_planned = len(original_route.stops)

            completed_set = set(request.completed_poi_ids)
            for stop in original_route.stops:
                if str(stop.place_id) in completed_set:
                    context.completed_stops.append({
                        "place_id": stop.place_id,
                        "place_name": stop.place_name,
                        "stop_type": stop.stop_type,
                        "scene_id": stop.scene_id,
                        "latitude": stop.latitude,
                        "longitude": stop.longitude,
                        "dwell_minutes": stop.estimated_dwell_minutes,
                        "arrival_minutes": stop.estimated_arrival_minutes,
                    })
                    context.last_location_lat = stop.latitude
                    context.last_location_lng = stop.longitude
                    context.time_used_minutes = (
                        stop.estimated_arrival_minutes + stop.estimated_dwell_minutes
                    )
                elif str(stop.place_id) not in completed_set:
                    context.skipped_stops.append(str(stop.place_id))

        # Also check route_events for additional context
        try:
            stmt = (
                select(RouteEvent)
                .where(RouteEvent.route_id == request.original_route_id)
                .where(RouteEvent.event_type.in_(["poi_arrive", "route_start"]))
                .order_by(RouteEvent.created_at)
            )
            result = await self.db.execute(stmt)
            events = result.scalars().all()

            if events and not context.completed_stops:
                # Reconstruct from events
                for event in events:
                    if event.event_type == "poi_arrive" and event.poi_id:
                        dwell = 0
                        if event.metadata_:
                            dwell = event.metadata_.get("dwell_minutes", 30)
                        context.completed_stops.append({
                            "place_id": event.poi_id,
                            "dwell_minutes": dwell,
                        })
                        context.time_used_minutes += dwell
        except Exception as e:
            logger.warning("Failed to recover context from events: %s", e)

        # Use current location if provided
        if request.user_lat and request.user_lng:
            context.last_location_lat = request.user_lat
            context.last_location_lng = request.user_lng

        return context

    def _build_remaining_constraints(
        self,
        request: RouteReplanRequest,
        remaining_time: int,
    ) -> ConstraintSet:
        """Build constraints for the remaining portion of the route."""
        if request.updated_constraints:
            base = request.updated_constraints
            return ConstraintSet(
                time_budget_minutes=remaining_time,
                max_walking_distance_meters=base.max_walking_distance_meters,
                queue_tolerance=base.queue_tolerance,
                food_preference=base.food_preference,
                pace=base.pace,
                budget_level=base.budget_level,
            )
        return ConstraintSet(time_budget_minutes=remaining_time)

    async def _generate_subsequent_stops(
        self,
        lat: float,
        lng: float,
        constraints: ConstraintSet,
        request: RouteReplanRequest,
    ) -> list[ScoredRoute] | None:
        """Generate new stops from the given location."""
        from app.services.route_planner.candidate_retriever import CandidateRetriever

        retriever = CandidateRetriever(self.db)

        # Use a simple stop sequence for remaining portion
        remaining_stop_types = ["soothe", "explore", "enjoy"]
        candidates = await retriever.retrieve_candidates(
            stop_types=remaining_stop_types,
            user_lat=lat,
            user_lng=lng,
            constraints=constraints,
            weather=request.weather,
        )

        if not candidates:
            return None

        # Convert to UnifiedPOI pool
        pool: dict[str, list[UnifiedPOI]] = {}
        for stop_type, matches in candidates.items():
            for m in matches:
                poi = UnifiedPOI(
                    id=str(m.place_id),
                    name=m.place_name,
                    lat=m.latitude,
                    lng=m.longitude,
                    source="seed",
                    scene_id=m.scene_id,
                    match_score=m.match_score,
                    address=m.address,
                    place_type=m.place_type,
                )
                pool.setdefault(stop_type, []).append(poi)

        # Enrich with emotion profiles
        pool = await retriever.enrich_with_emotion_profiles(pool)

        # Optimize
        graph = get_emotion_route_graph()
        graph_result = graph.query_graph(request.replan_reason or "neutral")

        scored_routes, _, _ = await self._optimizer.optimize(
            candidate_pool=pool,
            graph_result=graph_result,
            constraints=constraints,
            recovery_goal=graph_result.primary_goal,
        )

        return scored_routes if scored_routes else None

    def _build_replanned_route(
        self,
        context: ReplanContext,
        new_routes: list[ScoredRoute],
        constraints: ConstraintSet,
        adjustments: list[str],
    ) -> RoutePlan:
        """Build a complete RoutePlan from completed + new stops."""
        best = new_routes[0]
        route_id = str(uuid.uuid4())

        stops: list[RouteStop] = []
        legs: list[RouteLeg] = []
        total_distance = 0
        current_minute = 0

        # Add completed stops
        for i, cs in enumerate(context.completed_stops):
            stops.append(RouteStop(
                place_id=cs.get("place_id", 0),
                place_name=cs.get("place_name", f"已完成站点{i+1}"),
                stop_type=cs.get("stop_type", "completed"),
                scene_id=cs.get("scene_id", ""),
                latitude=cs.get("latitude", 0.0),
                longitude=cs.get("longitude", 0.0),
                estimated_arrival_minutes=cs.get("arrival_minutes", current_minute),
                estimated_dwell_minutes=cs.get("dwell_minutes", 30),
                stop_reason="已完成",
            ))
            current_minute += cs.get("dwell_minutes", 30)

        # Add new stops
        for j, poi in enumerate(best.stops):
            stops.append(RouteStop(
                place_id=int(poi.id) if poi.id.isdigit() else 0,
                place_name=poi.name,
                stop_type=poi.scene_id,
                scene_id=poi.scene_id,
                latitude=poi.lat,
                longitude=poi.lng,
                address=poi.address,
                estimated_arrival_minutes=current_minute,
                estimated_dwell_minutes=30,
                stop_reason="新规划站点",
            ))

            if j > 0 or context.completed_stops:
                prev = best.stops[j - 1] if j > 0 else None
                if prev:
                    from app.services.route_planner.route_builder import _haversine_meters
                    dist = int(_haversine_meters(prev.lat, prev.lng, poi.lat, poi.lng))
                    walk_min = max(1, dist // 80)
                    legs.append(RouteLeg(
                        from_place_id=int(prev.id) if prev.id.isdigit() else 0,
                        to_place_id=int(poi.id) if poi.id.isdigit() else 0,
                        distance_meters=dist,
                        estimated_walk_minutes=walk_min,
                    ))
                    total_distance += dist
                    current_minute += walk_min

            current_minute += 30

        return RoutePlan(
            route_id=route_id,
            title="重规划路线",
            stops=stops,
            legs=legs,
            total_distance_meters=total_distance,
            estimated_total_minutes=current_minute,
            route_score=RouteScore(
                final_score=best.final_score,
                breakdown=RouteScoreBreakdown(
                    emotion_fit=best.dimension_scores.get("emotion_fit", 0.5),
                    distance_cost=best.dimension_scores.get("distance_cost", 0.5),
                    time_cost=best.dimension_scores.get("time_cost", 0.5),
                    crowd_risk=0.3,
                    preference_match=best.dimension_scores.get("preference_fit", 0.5),
                    novelty=best.dimension_scores.get("novelty", 0.5),
                    recovery_value=best.dimension_scores.get("ugc_fit", 0.5),
                ),
                explanation=RouteExplanation(
                    overall_summary=f"基于已完成 {len(context.completed_stops)} 站重规划",
                    dimension_explanations={
                        "strategy": best.strategy_label,
                        "adjustments": ", ".join(adjustments) if adjustments else "无",
                    },
                ),
            ),
        )

    def _build_completed_only_route(self, context: ReplanContext) -> RoutePlan:
        """Build a route containing only completed stops."""
        stops = [
            RouteStop(
                place_id=cs.get("place_id", 0),
                place_name=cs.get("place_name", f"已完成站点{i+1}"),
                stop_type=cs.get("stop_type", "completed"),
                scene_id=cs.get("scene_id", ""),
                latitude=cs.get("latitude", 0.0),
                longitude=cs.get("longitude", 0.0),
                estimated_arrival_minutes=cs.get("arrival_minutes", 0),
                estimated_dwell_minutes=cs.get("dwell_minutes", 30),
                stop_reason="已完成",
            )
            for i, cs in enumerate(context.completed_stops)
        ]

        return RoutePlan(
            route_id=str(uuid.uuid4()),
            title="已完成路线",
            stops=stops,
            legs=[],
            total_distance_meters=0,
            estimated_total_minutes=context.time_used_minutes,
            route_score=RouteScore(
                final_score=0.0,
                breakdown=RouteScoreBreakdown(
                    emotion_fit=0, distance_cost=0, time_cost=0,
                    crowd_risk=0, preference_match=0, novelty=0,
                    recovery_value=0,
                ),
                explanation=RouteExplanation(
                    overall_summary="无法生成新站点，仅保留已完成站点",
                    dimension_explanations={},
                ),
            ),
        )

    def _build_empty_route(self) -> RoutePlan:
        """Build an empty route when no context is available."""
        return RoutePlan(
            route_id=str(uuid.uuid4()),
            title="重规划路线",
            stops=[],
            legs=[],
            total_distance_meters=0,
            estimated_total_minutes=0,
            route_score=RouteScore(
                final_score=0.0,
                breakdown=RouteScoreBreakdown(
                    emotion_fit=0, distance_cost=0, time_cost=0,
                    crowd_risk=0, preference_match=0, novelty=0,
                    recovery_value=0,
                ),
                explanation=RouteExplanation(
                    overall_summary="无可用数据",
                    dimension_explanations={},
                ),
            ),
        )
