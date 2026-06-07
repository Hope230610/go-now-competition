"""Local route FastPath for competition delivery.

This path uses only local data and existing rule-based route components.
It is intentionally small: build candidates from seed/place-scene data,
compose routes with RouteBuilder, score them, and return a schema-valid
RoutePlanResponse without Gemini or Amap.
"""

from __future__ import annotations

import time
from datetime import datetime

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.place_scene import PlaceMatchResult
from app.schemas.route import ConstraintSet, RoutePlanResponse, RoutePlanRequest
from app.services.route_planner.candidate_retriever import CandidateRetriever
from app.services.route_planner.constraint_extractor import extract_constraints
from app.services.route_planner.emotion_need_mapper import map_emotion_to_need
from app.services.route_planner.explainability import enrich_routes
from app.services.route_planner.recovery_goal import (
    get_goal_description,
    get_goal_label,
    resolve_goal_from_emotion,
)
from app.services.route_planner.route_builder import RouteBuilder
from app.services.route_planner.route_scorer import RECOVERY_FIRST_WEIGHTS, RouteScorer
from app.services.route_planner.timeline_generator import RouteTimelineGenerator

logger = structlog.get_logger(__name__)


_STATIC_SEED_POIS = [
    {
        "place_id": 910001,
        "place_name": "街角咖啡店",
        "scene_id": "quiet_recovery",
        "latitude": 31.2397,
        "longitude": 121.4497,
        "address": "上海静安写字楼底商",
        "place_type": "cafe",
    },
    {
        "place_id": 910002,
        "place_name": "滨江步道",
        "scene_id": "gentle_walk",
        "latitude": 31.2222,
        "longitude": 121.4986,
        "address": "黄浦江沿岸",
        "place_type": "park",
    },
    {
        "place_id": 910003,
        "place_name": "城市书房",
        "scene_id": "quiet_recovery",
        "latitude": 31.1885,
        "longitude": 121.4366,
        "address": "上海图书馆分馆",
        "place_type": "bookstore",
    },
    {
        "place_id": 910004,
        "place_name": "甜品店",
        "scene_id": "comfort_food",
        "latitude": 31.2367,
        "longitude": 121.5018,
        "address": "上海浦东购物中心",
        "place_type": "food",
    },
    {
        "place_id": 910005,
        "place_name": "西岸美术馆",
        "scene_id": "photo_exploration",
        "latitude": 31.1620,
        "longitude": 121.4650,
        "address": "上海徐汇龙腾大道",
        "place_type": "culture",
    },
    {
        "place_id": 910006,
        "place_name": "陆家嘴滨江",
        "scene_id": "scenic_view",
        "latitude": 31.2350,
        "longitude": 121.5050,
        "address": "陆家嘴滨江大道",
        "place_type": "park",
    },
]


_STOP_FALLBACK_SCENES = {
    "rest": {"quiet_recovery", "cafe_ambient", "solo_rest"},
    "restorative_environment": {"nature_walk", "scenic_view", "park_relax"},
    "light_activity": {"gentle_walk", "urban_stroll", "park_relax"},
    "walk": {"gentle_walk", "nature_walk", "scenic_view"},
    "release": {"outdoor_activity", "nature_walk", "urban_stroll", "gentle_walk"},
    "soothe": {"cafe_ambient", "quiet_recovery", "spa_relax"},
    "pleasure": {"food_experience", "dessert_shop", "comfort_food"},
    "comfort": {"cafe_ambient", "comfort_food", "quiet_recovery"},
    "explore": {"urban_explore", "discovery", "market_browse", "photo_exploration"},
    "interact": {"market_browse", "social_activity", "people_watching"},
    "immerse": {"cultural_venue", "exhibition", "photo_exploration"},
    "enjoy": {"food_experience", "scenic_view", "comfort_food"},
    "relax": {"cafe_ambient", "park_relax", "quiet_recovery", "gentle_walk"},
}


class RouteFastPath:
    """Generate a local, executable route without external dependencies."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self._retriever = CandidateRetriever(db)
        self._builder = RouteBuilder(db)

    async def generate(
        self,
        request: RoutePlanRequest,
        preference_profile: dict[str, float] | None = None,
        degraded_reasons: list[str] | None = None,
        dependency_status: dict[str, str] | None = None,
    ) -> RoutePlanResponse | None:
        start = time.monotonic()
        constraints = self._resolve_constraints(request)
        need_result = map_emotion_to_need(request.emotion)
        recovery_goal = resolve_goal_from_emotion(request.emotion)

        candidates = await self._retrieve_local_candidates(request, constraints, need_result.recovery_sequence)
        if not any(candidates.values()):
            candidates = self._static_candidates(
                need_result.recovery_sequence,
                request.user_lat,
                request.user_lng,
            )

        routes = await self._builder.build_routes(
            need_result=need_result,
            candidates=candidates,
            constraints=constraints,
            user_lat=request.user_lat,
            user_lng=request.user_lng,
        )
        if not routes:
            candidates = self._static_candidates(
                need_result.recovery_sequence,
                request.user_lat,
                request.user_lng,
            )
            routes = await self._builder.build_routes(
                need_result=need_result,
                candidates=candidates,
                constraints=constraints,
                user_lat=request.user_lat,
                user_lng=request.user_lng,
            )

        if not routes:
            logger.warning("route.fast_path.no_routes", emotion=request.emotion)
            return None

        scorer = RouteScorer(weights=RECOVERY_FIRST_WEIGHTS)
        scored = scorer.score_routes(
            routes=routes,
            need_result=need_result,
            constraints=constraints,
            preference_profile=preference_profile,
        )
        scored = enrich_routes(
            scored,
            constraints,
            source="local_fast_path",
            degraded=True,
        )

        departure = request.departure_time or datetime.now()
        timeline = RouteTimelineGenerator.generate(
            departure_time=departure,
            stops=scored[0].stops,
            legs=scored[0].legs,
        )
        elapsed = int((time.monotonic() - start) * 1000)

        return RoutePlanResponse(
            routes=scored,
            emotion_context=need_result,
            constraints_applied=constraints,
            generation_time_ms=elapsed,
            recovery_goal=recovery_goal.value,
            recovery_goal_label=get_goal_label(recovery_goal),
            recovery_goal_description=get_goal_description(recovery_goal),
            recovery_narrative=scored[0].recovery_narrative if scored else [],
            timeline=timeline,
            departure_time=departure.strftime("%H:%M"),
            source="local_fast_path",
            degraded=True,
            degraded_reasons=degraded_reasons or ["local_fast_path"],
            dependency_status=dependency_status or {},
        )

    def _resolve_constraints(self, request: RoutePlanRequest) -> ConstraintSet:
        if request.constraints:
            return request.constraints
        constraints = extract_constraints(request.user_text)
        constraints.time_budget_minutes = request.time_budget_minutes
        return constraints

    async def _retrieve_local_candidates(
        self,
        request: RoutePlanRequest,
        constraints: ConstraintSet,
        stop_types: list[str],
    ) -> dict[str, list[PlaceMatchResult]]:
        try:
            return await self._retriever.retrieve_candidates(
                stop_types=stop_types,
                user_lat=request.user_lat,
                user_lng=request.user_lng,
                constraints=constraints,
                departure_time=request.departure_time,
                weather=request.weather,
            )
        except Exception as exc:
            logger.info("route.fast_path.seed_query_failed", error=str(exc))
            return {}

    def _static_candidates(
        self,
        stop_types: list[str],
        user_lat: float,
        user_lng: float,
    ) -> dict[str, list[PlaceMatchResult]]:
        candidates: dict[str, list[PlaceMatchResult]] = {}
        used_ids: set[int] = set()
        for stop_index, stop_type in enumerate(stop_types):
            scenes = _STOP_FALLBACK_SCENES.get(stop_type, set())
            matches = [
                self._to_match(seed, user_lat, user_lng, stop_index, seed_index)
                for seed_index, seed in enumerate(_STATIC_SEED_POIS)
                if seed["place_id"] not in used_ids
                and (seed["scene_id"] in scenes or not scenes)
            ]
            if not matches:
                matches = [
                    self._to_match(seed, user_lat, user_lng, stop_index, seed_index)
                    for seed_index, seed in enumerate(_STATIC_SEED_POIS)
                    if seed["place_id"] not in used_ids
                ][:2]
            if matches:
                candidates[stop_type] = matches[:5]
                used_ids.add(matches[0].place_id)
        return candidates

    @staticmethod
    def _to_match(
        seed: dict,
        user_lat: float,
        user_lng: float,
        stop_index: int,
        seed_index: int,
    ) -> PlaceMatchResult:
        # Place static fallback POIs close to the user so the route remains
        # executable for any demo coordinate, not only the seed data city.
        lat_offset = 0.0018 * (stop_index + 1)
        lng_direction = -1 if (stop_index + seed_index) % 2 else 1
        lng_offset = lng_direction * 0.0014 * (stop_index + 1)
        return PlaceMatchResult(
            place_id=seed["place_id"],
            public_id=str(seed["place_id"]),
            place_name=seed["place_name"],
            scene_id=seed["scene_id"],
            match_score=0.75,
            score_breakdown={
                "scene_affinity": 0.75,
                "distance_decay": 0.75,
                "preference_adjustment": 1.0,
                "price_level": 2,
                "weather_suitability": 0.8,
            },
            latitude=user_lat + lat_offset,
            longitude=user_lng + lng_offset,
            address=seed["address"],
            place_type=seed["place_type"],
        )
