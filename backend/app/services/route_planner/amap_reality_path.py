"""Amap reality-first route generation from user-provided store names."""

from __future__ import annotations

import hashlib
import re
import time
from datetime import datetime

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.route import (
    ConstraintSet,
    EmotionNeedResult,
    EliminatedPOI,
    EliminatedReasonCategory,
    RouteExplanation,
    RouteLeg,
    RoutePlan,
    RoutePlanRequest,
    RoutePlanResponse,
    RouteScore,
    RouteScoreBreakdown,
    RouteStop,
)
from app.services.amap_route_client import AmapRouteClient, RouteResult
from app.services.poi_client import AmapClient
from app.services.route_planner.constraint_extractor import extract_constraints
from app.services.route_planner.emotion_need_mapper import map_emotion_to_need
from app.services.route_planner.explainability import enrich_routes
from app.services.route_planner.recovery_goal import (
    get_goal_description,
    get_goal_label,
    resolve_goal_from_emotion,
)
from app.services.route_planner.timeline_generator import RouteTimelineGenerator

logger = structlog.get_logger(__name__)


class AmapRealityPath:
    """Build a route from real Amap POIs resolved by store/place name."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self._poi_client = AmapClient()
        self._route_client = AmapRouteClient()

    async def generate(
        self,
        request: RoutePlanRequest,
    ) -> RoutePlanResponse | None:
        start = time.monotonic()
        names = self._resolve_requested_names(request)
        if len(names) < 2:
            return None

        constraints = self._resolve_constraints(request)
        resolved_pois = await self._resolve_amap_pois(names, request)
        if len(resolved_pois) < 2:
            logger.info(
                "route.amap_reality.not_enough_pois",
                requested=len(names),
                resolved=len(resolved_pois),
            )
            return None
        route_pois, eliminated_pois = self._apply_constraints(resolved_pois, constraints)

        need_result = map_emotion_to_need(request.emotion)
        recovery_goal = resolve_goal_from_emotion(request.emotion)

        route, route_results = await self._build_route(
            route_pois,
            request,
            constraints,
            need_result,
        )
        route_verified = all(not result.estimated for result in route_results)
        execution_level = (
            "amap_verified" if route_verified else "amap_poi_estimated_route"
        )
        source = (
            "amap_reality_first" if route_verified else "amap_poi_estimated_route"
        )

        route.reality_verified = route_verified
        route.execution_level = execution_level
        routes = enrich_routes(
            [route],
            constraints,
            source=source,
            degraded=not route_verified,
        )
        routes[0].reality_verified = route_verified
        routes[0].execution_level = execution_level

        departure = request.departure_time or datetime.now()
        timeline = RouteTimelineGenerator.generate(
            departure_time=departure,
            stops=routes[0].stops,
            legs=routes[0].legs,
        )

        return RoutePlanResponse(
            routes=routes,
            emotion_context=need_result,
            constraints_applied=constraints,
            generation_time_ms=int((time.monotonic() - start) * 1000),
            recovery_goal=recovery_goal.value,
            recovery_goal_label=get_goal_label(recovery_goal),
            recovery_goal_description=get_goal_description(recovery_goal),
            recovery_narrative=[],
            timeline=timeline,
            departure_time=departure.strftime("%H:%M"),
            eliminated_pois=eliminated_pois,
            source=source,
            degraded=not route_verified,
            degraded_reasons=[] if route_verified else ["amap_route:estimated"],
            dependency_status={
                "amap_poi": "ok",
                "amap_route": "ok" if route_verified else "estimated",
            },
            reality_verified=route_verified,
            execution_level=execution_level,
        )

    def _resolve_constraints(self, request: RoutePlanRequest) -> ConstraintSet:
        if request.constraints:
            constraints = request.constraints
        else:
            constraints = extract_constraints(request.user_text)
        constraints.time_budget_minutes = request.time_budget_minutes
        return constraints

    def _resolve_requested_names(self, request: RoutePlanRequest) -> list[str]:
        names = [name.strip() for name in request.poi_names if name.strip()]
        if not names and request.user_text:
            names = self._extract_names_from_text(request.user_text)
        deduped: list[str] = []
        seen: set[str] = set()
        for name in names:
            normalized = name.lower()
            if normalized not in seen:
                seen.add(normalized)
                deduped.append(name)
        return deduped[:6]

    @staticmethod
    def _extract_names_from_text(text: str) -> list[str]:
        quoted = re.findall(r"[\"'「『《](.{2,40}?)[\"'」』》]", text)
        if quoted:
            return [item.strip() for item in quoted if item.strip()]

        if "\n" in text:
            return [
                item.strip(" -\t")
                for item in text.splitlines()
                if 2 <= len(item.strip(" -\t")) <= 40
            ]

        separators = r"(?:->|→|，|,|；|;)"
        parts = [part.strip() for part in re.split(separators, text)]
        return [part for part in parts if 2 <= len(part) <= 40][:6]

    async def _resolve_amap_pois(
        self,
        names: list[str],
        request: RoutePlanRequest,
    ) -> list[dict]:
        resolved: list[dict] = []
        for name in names:
            pois = await self._poi_client.search_poi(
                city="",
                category=name,
                lat=request.user_lat,
                lng=request.user_lng,
                radius=10000,
                page_size=5,
            )
            if pois:
                poi = pois[0]
                poi["requested_name"] = name
                resolved.append(poi)
            else:
                logger.info("route.amap_reality.poi_not_found", name=name)
        return resolved

    def _apply_constraints(
        self,
        pois: list[dict],
        constraints: ConstraintSet,
    ) -> tuple[list[dict], list[EliminatedPOI]]:
        kept: list[dict] = []
        eliminated: list[EliminatedPOI] = []

        for poi in pois:
            wait_risk = float(poi.get("wait_risk") or poi.get("crowd_risk") or 0.0)
            price_level = poi.get("price_level")

            if constraints.queue_tolerance.value in {"none", "low"} and wait_risk >= 0.65:
                eliminated.append(self._to_eliminated_poi(
                    poi,
                    "High wait or crowd risk conflicts with queue tolerance.",
                    EliminatedReasonCategory.QUEUE_RISK,
                ))
                continue

            if constraints.budget_level == "low" and self._as_int(price_level) > 2:
                eliminated.append(self._to_eliminated_poi(
                    poi,
                    "Price level conflicts with low budget.",
                    EliminatedReasonCategory.BUDGET_EXCEED,
                ))
                continue

            kept.append(poi)

        if len(kept) < 2:
            return pois, []
        return kept, eliminated

    @staticmethod
    def _to_eliminated_poi(
        poi: dict,
        reason: str,
        category: EliminatedReasonCategory,
    ) -> EliminatedPOI:
        return EliminatedPOI(
            place_id=str(poi.get("poi_source_id") or poi.get("name") or ""),
            place_name=poi.get("name") or poi.get("requested_name") or "",
            reason=reason,
            reason_category=category,
        )

    @staticmethod
    def _as_int(value: object) -> int:
        try:
            return int(value) if value is not None else 0
        except (TypeError, ValueError):
            return 0

    async def _build_route(
        self,
        pois: list[dict],
        request: RoutePlanRequest,
        constraints: ConstraintSet,
        need_result: EmotionNeedResult,
    ) -> tuple[RoutePlan, list[RouteResult]]:
        stops: list[RouteStop] = []
        legs: list[RouteLeg] = []
        route_results: list[RouteResult] = []
        total_distance = 0
        total_travel_minutes = 0

        if pois:
            first = pois[0]
            origin = {
                "latitude": request.user_lat,
                "longitude": request.user_lng,
                "poi_source_id": "origin",
                "name": "Current location",
            }
            origin_mode = AmapRouteClient.select_transport_mode(
                self._haversine_distance(origin, first)
            )
            origin_result = await self._route_client.get_route(
                request.user_lng,
                request.user_lat,
                first["longitude"],
                first["latitude"],
                mode=origin_mode,
            )
            route_results.append(origin_result)
            origin_travel_minutes = max(1, origin_result.duration_s // 60)
            total_distance += origin_result.distance_m
            total_travel_minutes += origin_travel_minutes
            legs.append(RouteLeg(
                from_place_id=0,
                to_place_id=self._stable_place_id(first),
                distance_meters=origin_result.distance_m,
                estimated_walk_minutes=origin_travel_minutes,
            ))

        for index, poi in enumerate(pois):
            if index > 0:
                previous = pois[index - 1]
                mode = AmapRouteClient.select_transport_mode(
                    self._haversine_distance(previous, poi)
                )
                route_result = await self._route_client.get_route(
                    previous["longitude"],
                    previous["latitude"],
                    poi["longitude"],
                    poi["latitude"],
                    mode=mode,
                )
                route_results.append(route_result)
                travel_minutes = max(1, route_result.duration_s // 60)
                total_distance += route_result.distance_m
                total_travel_minutes += travel_minutes
                legs.append(RouteLeg(
                    from_place_id=self._stable_place_id(previous),
                    to_place_id=self._stable_place_id(poi),
                    distance_meters=route_result.distance_m,
                    estimated_walk_minutes=travel_minutes,
                ))

            arrival = total_travel_minutes + 30 * index
            stops.append(RouteStop(
                place_id=self._stable_place_id(poi),
                place_name=poi.get("name") or poi.get("requested_name") or "Amap POI",
                stop_type="real_store",
                scene_id="amap_real_store",
                latitude=poi["latitude"],
                longitude=poi["longitude"],
                address=poi.get("address"),
                estimated_arrival_minutes=arrival,
                estimated_dwell_minutes=30,
                stop_reason="Resolved from a user-provided real store name via Amap.",
                crowd_risk=0.5,
            ))

        total_time = total_travel_minutes + 30 * len(stops)
        distance_score = self._budget_score(
            total_distance,
            constraints.max_walking_distance_meters,
        )
        time_score = self._budget_score(total_time, constraints.time_budget_minutes)
        final_score = round((distance_score + time_score + 0.75) / 3, 3)

        route = RoutePlan(
            route_id=f"amap_{self._route_id_seed(pois)}",
            title="Amap reality-first route",
            stops=stops,
            legs=legs,
            total_distance_meters=total_distance,
            estimated_total_minutes=total_time,
            route_score=RouteScore(
                final_score=max(0.0, min(1.0, final_score)),
                breakdown=RouteScoreBreakdown(
                    emotion_fit=0.7,
                    distance_cost=distance_score,
                    time_cost=time_score,
                    crowd_risk=0.5,
                    preference_match=0.7,
                    novelty=0.5,
                    recovery_value=0.65,
                    history_affinity=0.5,
                ),
                explanation=RouteExplanation(
                    overall_summary=(
                        "Built from real Amap POIs matched to the submitted store names."
                    ),
                    dimension_explanations={
                        "source": "Amap POI search",
                        "sequence": "User-submitted store order",
                        "route_style": need_result.route_style,
                    },
                ),
            ),
            risk_notes=[],
        )
        return route, route_results

    @staticmethod
    def _stable_place_id(poi: dict) -> int:
        raw = str(poi.get("poi_source_id") or poi.get("name") or "")
        digest = hashlib.sha1(raw.encode("utf-8")).hexdigest()
        return int(digest[:12], 16) % 2_000_000_000

    @staticmethod
    def _route_id_seed(pois: list[dict]) -> str:
        raw = "|".join(str(poi.get("poi_source_id") or poi.get("name")) for poi in pois)
        return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:10]

    @staticmethod
    def _budget_score(actual: int, budget: int) -> float:
        if budget <= 0:
            return 0.5
        if actual <= budget:
            return 1.0
        return max(0.0, 1.0 - (actual - budget) / budget)

    @staticmethod
    def _haversine_distance(a: dict, b: dict) -> int:
        from app.services.route_planner.route_builder import _haversine_meters

        return _haversine_meters(
            a["latitude"],
            a["longitude"],
            b["latitude"],
            b["longitude"],
        )
