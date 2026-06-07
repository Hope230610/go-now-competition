"""RecoveryRouteGenerator — LLM-enhanced route planning with rule-based fallback.

Pipeline (V1 - legacy):
  User text → Intent Parser (LLM) → ParsedIntent
  → Emotion → RecoveryGoal → Recovery Sequence → Candidates
  → Route Planner (LLM) → 3 Route Candidates
  → Recovery-first scoring (8-dim) → Narrative assembly → Response

Pipeline (V2 - new):
  User text → Intent Parser (LLM) → ParsedIntent
  → EmotionRouteGraph → scene_types + poi_tags
  → POIUniverse.search_unified → UnifiedPOI candidates
  → ConstraintSolver → feasibility
  → RouteOptimizer → scored Top 3 routes
  → Response

Falls back to V1 pipeline on any V2 failure.
"""

from __future__ import annotations

import time

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.emotion.recovery_sequence import get_recovery_curve
from app.schemas.route import (
    ConstraintSet,
    EliminatedPOI,
    EmotionNeedResult,
    ParsedIntent,
    RoutePlan,
    RoutePlanResponse,
    RoutePlanRequest,
)
from app.services.route_agent.intent_parser import IntentParser
from app.services.route_agent.route_planner import LLMRoutePlanner
from app.services.route_planner.candidate_retriever import CandidateRetriever
from app.services.route_planner.amap_reality_path import AmapRealityPath
from app.services.route_planner.constraint_extractor import extract_constraints
from app.services.route_planner.emotion_need_mapper import map_emotion_to_need
from app.services.route_planner.execution_guard import RouteExecutionGuard
from app.services.route_planner.explainability import enrich_routes
from app.services.route_planner.fast_path import RouteFastPath
from app.services.route_planner.recovery_goal import (
    RecoveryGoal,
    get_goal_description,
    get_goal_label,
    resolve_goal_from_emotion,
    resolve_goal_from_need,
)
from app.services.route_planner.recovery_narratives import (
    get_route_intro,
    get_step_description,
)
from app.services.route_planner.route_builder import RouteBuilder
from app.services.route_planner.route_scorer import (
    RECOVERY_FIRST_WEIGHTS,
    RouteScorer,
)
from app.services.route_planner.stop_scene_mapping import (
    DEFAULT_DWELL_MINUTES,
    get_scene_ids_for_stop,
)

logger = structlog.get_logger(__name__)


class RecoveryRouteGenerator:
    """Generate recovery-framed routes with LLM-enhanced decision making.

    Uses LLM Intent Parser and Route Planner Agent when available,
    falling back to rule-based ConstraintExtractor and greedy RouteBuilder
    on any failure. Integrates PreferenceProfile for history_affinity scoring.
    """

    def __init__(self, db: AsyncSession):
        self.db = db
        self._builder = RouteBuilder(db)
        self._retriever = CandidateRetriever(db)
        self._intent_parser = IntentParser()
        self._llm_planner = LLMRoutePlanner(db)

    async def generate_v2(
        self,
        request: RoutePlanRequest,
        preference_profile: dict[str, float] | None = None,
        departure_predictor: "DeparturePredictor | None" = None,
        prediction_context: "PredictionContext | None" = None,
        quality_weight: float = 0.6,
        departure_weight: float = 0.4,
    ) -> RoutePlanResponse | None:
        """Try the new V2 pipeline. Returns None on failure (caller falls back to V1).

        V2 Pipeline:
          Intent → EmotionRouteGraph → POIUniverse → ConstraintSolver → RouteOptimizer
        """
        guard = RouteExecutionGuard()
        fast_path = RouteFastPath(self.db)
        local_response = await fast_path.generate(
            request,
            preference_profile,
            degraded_reasons=guard.degraded_reasons,
            dependency_status=guard.dependency_status,
        )

        can_use_amap = guard.can_use_amap()
        if can_use_amap and self._has_reality_store_input(request):
            reality_response = await guard.run(
                "amap_reality_first",
                lambda: AmapRealityPath(self.db).generate(request),
                timeout_seconds=4.0,
                fallback=None,
            )
            if reality_response and reality_response.routes:
                reality_response.generation_time_ms = guard.elapsed_ms()
                reality_response.dependency_status = {
                    **reality_response.dependency_status,
                    **guard.dependency_status,
                }
                if guard.degraded_reasons:
                    merged_reasons = list(reality_response.degraded_reasons)
                    for reason in guard.degraded_reasons:
                        if reason not in merged_reasons:
                            merged_reasons.append(reason)
                    reality_response.degraded_reasons = merged_reasons
                    reality_response.degraded = True
                return reality_response

        can_use_ai = guard.can_use_ai()
        if local_response and (not can_use_ai or not can_use_amap):
            local_response.generation_time_ms = guard.elapsed_ms()
            local_response.degraded_reasons = list(guard.degraded_reasons)
            local_response.dependency_status = dict(guard.dependency_status)
            return local_response

        try:
            from app.domain.emotion_graph.graph import get_emotion_route_graph
            from app.services.poi_universe.universe import POIUniverse
            from app.services.route_optimizer.optimizer import RouteOptimizer
            from app.services.route_solver.solver import ConstraintSolver

            start = time.monotonic()

            # Step 1: Intent parsing
            parsed_intent, used_llm = await guard.run(
                "gemini_intent",
                lambda: self._intent_parser.parse(request.user_text),
                timeout_seconds=3.0,
                fallback=(None, False),
            )
            if request.constraints:
                constraints = request.constraints
            elif parsed_intent:
                constraints = parsed_intent.to_constraint_set()
            else:
                constraints = extract_constraints(request.user_text)
            constraints.time_budget_minutes = request.time_budget_minutes

            # Step 2: EmotionRouteGraph query
            graph = get_emotion_route_graph()
            graph_result = graph.query_graph(request.emotion)
            recovery_goal = graph_result.primary_goal

            logger.info(
                "v2.graph_query",
                emotion=request.emotion,
                goal=recovery_goal.value,
                scenes=len(graph_result.scene_nodes),
                confidence=graph_result.confidence,
            )

            # Step 3: POI Universe retrieval
            universe = POIUniverse(self.db)
            scene_ids = [n.scene_type for n in graph_result.scene_nodes[:5]]
            unified_pois = await guard.run(
                "amap_poi",
                lambda: universe.search_unified(
                    scene_ids=scene_ids,
                    lat=request.user_lat,
                    lng=request.user_lng,
                    radius_m=int(constraints.max_walking_distance_meters * 1.5),
                    limit=30,
                ),
                timeout_seconds=2.0,
                fallback=[],
            )

            if not unified_pois:
                logger.warning("v2.no_pois_found")
                return local_response

            # Build candidate pool by scene_id
            pool: dict[str, list] = {}
            for poi in unified_pois:
                pool.setdefault(poi.scene_id, []).append(poi)

            # Enrich with Emotion Space Map profiles
            pool = await self._retriever.enrich_with_emotion_profiles(pool)

            # Step 4-5: RouteOptimizer (includes ConstraintSolver internally)
            optimizer = RouteOptimizer()
            recovery_sequence = None
            recovery_curve = get_recovery_curve(request.emotion)
            if recovery_curve:
                recovery_sequence = tuple(
                    p.phase.value for p in recovery_curve.phases
                )

            scored_routes, diversity_warning, eliminated_pois = await optimizer.optimize(
                candidate_pool=pool,
                graph_result=graph_result,
                constraints=constraints,
                recovery_goal=recovery_goal,
                preference_profile=preference_profile,
                recovery_sequence=recovery_sequence,
                departure_predictor=departure_predictor,
                prediction_context=prediction_context,
                quality_weight=quality_weight,
                departure_weight=departure_weight,
            )

            if not scored_routes:
                logger.warning("v2.no_routes_generated")
                return local_response

            # Convert ScoredRoute → RoutePlan
            route_plans = self._convert_scored_routes(scored_routes, constraints)

            # Enrich legs with real Amap travel times (async)
            route_plans = await guard.run(
                "amap_route",
                lambda: self._enrich_with_amap_times(route_plans),
                timeout_seconds=2.0,
                fallback=route_plans,
            )
            route_plans = enrich_routes(
                route_plans,
                constraints,
                source="enhanced",
                degraded=bool(guard.degraded_reasons),
            )

            # Generate timeline
            from app.services.route_planner.timeline_generator import RouteTimelineGenerator
            from datetime import datetime as dt

            departure = request.departure_time or dt.now()
            timeline = None
            if route_plans:
                timeline = RouteTimelineGenerator.generate(
                    departure_time=departure,
                    stops=route_plans[0].stops,
                    legs=route_plans[0].legs,
                )

            elapsed = int((time.monotonic() - start) * 1000)

            logger.info(
                "v2.pipeline.completed",
                emotion=request.emotion,
                goal=recovery_goal.value,
                route_count=len(route_plans),
                elapsed_ms=elapsed,
            )

            return RoutePlanResponse(
                routes=route_plans,
                emotion_context=map_emotion_to_need(request.emotion),
                constraints_applied=constraints,
                generation_time_ms=max(elapsed, guard.elapsed_ms()),
                recovery_goal=recovery_goal.value,
                recovery_goal_label=get_goal_label(recovery_goal),
                recovery_goal_description=get_goal_description(recovery_goal),
                recovery_narrative=self._build_route_narrative(
                    route_plans[0] if route_plans else None, recovery_goal,
                ),
                timeline=timeline,
                departure_time=departure.strftime("%H:%M"),
                eliminated_pois=eliminated_pois,
                source="enhanced",
                degraded=bool(guard.degraded_reasons),
                degraded_reasons=list(guard.degraded_reasons),
                dependency_status=dict(guard.dependency_status),
            )

        except Exception as e:
            logger.warning("v2.pipeline.failed", error=str(e), exc_info=True)
            if local_response:
                local_response.generation_time_ms = guard.elapsed_ms()
                if "v2_pipeline:error" not in local_response.degraded_reasons:
                    local_response.degraded_reasons.append("v2_pipeline:error")
                local_response.dependency_status.update(guard.dependency_status)
            return local_response

    @staticmethod
    def _has_reality_store_input(request: RoutePlanRequest) -> bool:
        if request.poi_names:
            return True
        text = request.user_text or ""
        return any(token in text for token in ('"', "'", "「", "『", "《", "\n", "->", "→"))

    async def generate(
        self,
        request: RoutePlanRequest,
        preference_profile: dict[str, float] | None = None,
    ) -> RoutePlanResponse:
        """Generate recovery routes from a route plan request.

        Pipeline:
          1. Intent Parsing (LLM → fallback to keyword extraction)
          2. Emotion → Need → Recovery Sequence
          3. Recovery Curve Domain Model
          4. Candidate Retrieval
          5. Route Building (LLM → fallback to greedy)
          6. Scoring (8-dimension, recovery-first)
          7. Narrative Assembly

        Args:
            request: Route plan request with emotion, location, constraints.
            preference_profile: Optional place_type → weight mapping for
                history_affinity scoring.

        Returns:
            RoutePlanResponse with recovery_goal, recovery_narrative,
            recovery-first scored routes, and LLM reasoning when available.
        """
        start = time.monotonic()

        # Step 1: Intent Parsing (LLM with fallback)
        parsed_intent, used_llm_intent = await self._intent_parser.parse(
            request.user_text
        )

        if request.constraints:
            constraints = request.constraints
        else:
            constraints = parsed_intent.to_constraint_set()

        # Step 2: Map emotion → need → recovery sequence
        need_result = map_emotion_to_need(request.emotion)

        # Step 3: Resolve RecoveryGoal + Recovery Curve Domain Model
        recovery_goal = resolve_goal_from_emotion(request.emotion)
        recovery_curve = get_recovery_curve(request.emotion)

        logger.info(
            "route_agent.recovery_sequence",
            emotion=request.emotion,
            curve_name=recovery_curve.name,
            phases=[p.phase.value for p in recovery_curve.phases],
            intent_source="llm" if used_llm_intent else "rules",
            mood=parsed_intent.mood,
            goal=parsed_intent.primary_goal,
        )

        # Step 4: Retrieve candidates (with constraint filters)
        candidates = await self._retriever.retrieve_candidates(
            stop_types=need_result.recovery_sequence,
            user_lat=request.user_lat,
            user_lng=request.user_lng,
            constraints=constraints,
            departure_time=request.departure_time,
            weather=request.weather,
        )

        # Step 5: Build routes (LLM → fallback to greedy)
        llm_routes, used_llm_planner = await self._llm_planner.plan(
            intent=parsed_intent,
            candidates=candidates,
            recovery_curve=recovery_curve,
            preference_profile=preference_profile,
            user_lat=request.user_lat,
            user_lng=request.user_lng,
        )

        if llm_routes and used_llm_planner:
            # Convert LLM routes to RoutePlan objects
            # Build place_id -> (lat, lng) lookup from candidate pool
            place_coords: dict[int, tuple[float, float]] = {}
            for stop_type, places in candidates.items():
                for p in places:
                    place_coords[p.place_id] = (p.latitude, p.longitude)

            routes = self._convert_llm_routes(
                llm_routes, need_result, constraints,
                request.user_lat, request.user_lng,
                place_coords,
            )
            planner_source = "llm"
        else:
            # Fallback: use existing greedy RouteBuilder
            routes = await self._builder.build_routes(
                need_result=need_result,
                candidates=candidates,
                constraints=constraints,
                user_lat=request.user_lat,
                user_lng=request.user_lng,
            )
            planner_source = "rules"

        if not routes:
            elapsed = int((time.monotonic() - start) * 1000)
            return RoutePlanResponse(
                routes=[],
                emotion_context=need_result,
                constraints_applied=constraints,
                generation_time_ms=elapsed,
                fallback_message="当前区域暂无足够地点生成恢复路径，试试换个时间或扩大范围",
                recovery_goal=recovery_goal.value,
                recovery_goal_label=get_goal_label(recovery_goal),
                recovery_goal_description=get_goal_description(recovery_goal),
                recovery_narrative=[],
            )

        # Step 6: Score with recovery-first weights (8-dimension)
        scorer = RouteScorer(weights=RECOVERY_FIRST_WEIGHTS)
        scored_routes = scorer.score_routes(
            routes=routes,
            need_result=need_result,
            constraints=constraints,
            preference_profile=preference_profile,
        )

        # Step 7: Attach recovery narratives to each route
        for route in scored_routes:
            route.recovery_narrative = self._build_narrative(
                route, recovery_goal, need_result
            )

        # Step 8: Generate executable timeline
        from app.services.route_planner.timeline_generator import (
            RouteTimelineGenerator,
        )
        from datetime import datetime as dt

        departure = request.departure_time or dt.now()
        top_route = scored_routes[0] if scored_routes else None
        timeline = None
        if top_route:
            timeline = RouteTimelineGenerator.generate(
                departure_time=departure,
                stops=top_route.stops,
                legs=top_route.legs,
            )

        elapsed = int((time.monotonic() - start) * 1000)
        logger.info(
            "recovery_route.completed",
            emotion=request.emotion,
            recovery_goal=recovery_goal.value,
            route_count=len(scored_routes),
            intent_source="llm" if used_llm_intent else "rules",
            planner_source=planner_source,
            has_preferences=preference_profile is not None,
            elapsed_ms=elapsed,
        )

        return RoutePlanResponse(
            routes=scored_routes,
            emotion_context=need_result,
            constraints_applied=constraints,
            generation_time_ms=elapsed,
            recovery_goal=recovery_goal.value,
            recovery_goal_label=get_goal_label(recovery_goal),
            recovery_goal_description=get_goal_description(recovery_goal),
            recovery_narrative=self._build_route_narrative(
                scored_routes[0] if scored_routes else None,
                recovery_goal,
            ),
            timeline=timeline,
            departure_time=departure.strftime("%H:%M"),
        )

    def _convert_llm_routes(
        self,
        llm_routes,
        need_result: EmotionNeedResult,
        constraints: ConstraintSet,
        user_lat: float,
        user_lng: float,
        place_coords: dict[int, tuple[float, float]] | None = None,
    ) -> list[RoutePlan]:
        """Convert LLMRouteCandidate objects to RoutePlan objects.

        Preserves LLM reasoning as stop_reason and computes distance/time.
        """
        import math
        import uuid

        routes = []
        pace_speed = {"slow": 60, "normal": 80, "fast": 100}
        walk_speed = pace_speed.get(constraints.pace.value, 80)

        for llm_route in llm_routes:
            stops = []
            total_distance = 0
            total_time = 0

            for i, llm_stop in enumerate(llm_route.stop_sequence):
                # Look up real coordinates from candidate pool
                coords = (place_coords or {}).get(llm_stop.place_id)
                if coords:
                    stop_lat, stop_lng = coords
                else:
                    stop_lat, stop_lng = user_lat, user_lng

                # Compute distance from previous stop (or user for first stop)
                if i == 0:
                    dist = self._haversine(
                        user_lat, user_lng, stop_lat, stop_lng,
                    )
                else:
                    prev_stop = stops[-1]
                    dist = self._haversine(
                        prev_stop.latitude, prev_stop.longitude,
                        stop_lat, stop_lng,
                    )

                # Arrival time
                walk_minutes = int(dist / walk_speed) if walk_speed > 0 and i > 0 else 0
                arrival = total_time + walk_minutes
                dwell = llm_stop.estimated_dwell_minutes

                from app.schemas.route import RouteStop
                stop = RouteStop(
                    place_id=llm_stop.place_id,
                    place_name=llm_stop.place_name,
                    stop_type=llm_stop.stop_type,
                    scene_id=llm_stop.scene_id or llm_stop.stop_type,
                    latitude=stop_lat,
                    longitude=stop_lng,
                    address=None,
                    estimated_arrival_minutes=arrival,
                    estimated_dwell_minutes=dwell,
                    stop_reason=llm_stop.reasoning,
                    crowd_risk=0.3,
                )
                stops.append(stop)
                total_time = arrival + dwell
                total_distance += dist

            if len(stops) < 2:
                continue

            from app.schemas.route import (
                RouteLeg, RouteScore, RouteScoreBreakdown, RouteExplanation,
            )

            legs = []
            for i in range(len(stops) - 1):
                leg_dist = self._haversine(
                    stops[i].latitude, stops[i].longitude,
                    stops[i + 1].latitude, stops[i + 1].longitude,
                )
                walk_min = int(leg_dist / walk_speed) if walk_speed > 0 else 0
                legs.append(RouteLeg(
                    from_place_id=stops[i].place_id,
                    to_place_id=stops[i + 1].place_id,
                    distance_meters=leg_dist,
                    estimated_walk_minutes=walk_min,
                ))

            placeholder_score = RouteScore(
                final_score=0.0,
                breakdown=RouteScoreBreakdown(
                    emotion_fit=0.0, distance_cost=0.0, time_cost=0.0,
                    crowd_risk=0.0, preference_match=0.0, novelty=0.0,
                    recovery_value=0.0, history_affinity=0.5,
                ),
                explanation=RouteExplanation(
                    overall_summary=llm_route.reasoning,
                    dimension_explanations={},
                ),
            )

            style_titles = {
                "recovery_focused": "恢复优先路线",
                "preference_aligned": "偏好匹配路线",
                "exploratory": "探索发现路线",
            }
            title = style_titles.get(llm_route.strategy, "AI 推荐路线")

            routes.append(RoutePlan(
                route_id=f"route_{uuid.uuid4().hex[:8]}",
                title=title,
                stops=stops,
                legs=legs,
                total_distance_meters=total_distance,
                estimated_total_minutes=total_time,
                route_score=placeholder_score,
                risk_notes=[],
            ))

        return routes

    @staticmethod
    def _haversine(lat1, lng1, lat2, lng2):
        import math
        R = 6_371_000
        dlat = math.radians(lat2 - lat1)
        dlng = math.radians(lng2 - lng1)
        a = (math.sin(dlat / 2) ** 2 +
             math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
             math.sin(dlng / 2) ** 2)
        return int(R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)))

    async def _enrich_with_amap_times(
        self, route_plans: list[RoutePlan],
    ) -> list[RoutePlan]:
        """Enrich route legs with real Amap travel times."""
        try:
            from app.services.amap_route_client import AmapRouteClient

            client = AmapRouteClient()
            for plan in route_plans:
                for i, leg in enumerate(plan.legs):
                    from_stop = plan.stops[i]
                    to_stop = plan.stops[i + 1]
                    mode = AmapRouteClient.select_transport_mode(leg.distance_meters)
                    result = await client.get_route(
                        from_stop.longitude, from_stop.latitude,
                        to_stop.longitude, to_stop.latitude,
                        mode=mode,
                    )
                    leg.distance_meters = result.distance_m
                    leg.estimated_walk_minutes = max(1, result.duration_s // 60)
                    if not result.estimated:
                        logger.debug(
                            "amap.enriched_leg",
                            from_=from_stop.place_name,
                            to=to_stop.place_name,
                            mode=mode,
                            duration_s=result.duration_s,
                        )

                # Recalculate total distance/time
                plan.total_distance_meters = sum(l.distance_meters for l in plan.legs)
                total_travel_min = sum(l.estimated_walk_minutes for l in plan.legs)
                total_dwell_min = sum(s.estimated_dwell_minutes for s in plan.stops)
                plan.estimated_total_minutes = total_travel_min + total_dwell_min
        except Exception as e:
            logger.debug("amap.enrich_failed", error=str(e))
        return route_plans

    def _build_narrative(
        self,
        route: RoutePlan,
        recovery_goal: RecoveryGoal,
        need_result: EmotionNeedResult,
    ) -> list[dict]:
        """Build per-step recovery narrative for a route."""
        narrative = []
        for i, stop in enumerate(route.stops):
            description = get_step_description(recovery_goal, stop.stop_type)
            narrative.append({
                "step_number": i + 1,
                "scene_type": stop.stop_type,
                "place_name": stop.place_name,
                "duration_minutes": stop.estimated_dwell_minutes,
                "description": description,
            })
        return narrative

    def _build_route_narrative(
        self,
        route: RoutePlan | None,
        recovery_goal: RecoveryGoal,
    ) -> list[dict]:
        """Build the top-level route narrative for the response."""
        if route is None:
            return []
        return self._build_narrative(route, recovery_goal, None)  # type: ignore[arg-type]

    def _convert_scored_routes(
        self,
        scored_routes: list,
        constraints: ConstraintSet,
    ) -> list[RoutePlan]:
        """Convert optimizer ScoredRoute objects to RoutePlan response objects."""
        import math
        import uuid

        from app.schemas.route import (
            RouteLeg, RouteScore, RouteScoreBreakdown, RouteExplanation, RouteStop,
        )

        plans: list[RoutePlan] = []

        for sr in scored_routes:
            stops = []
            legs = []
            total_distance = 0
            total_time = 0

            for i, poi in enumerate(sr.stops):
                # Compute walk distance from previous
                walk_m = 0
                walk_min = 0
                if i > 0:
                    prev = sr.stops[i - 1]
                    walk_m = int(self._haversine(prev.lat, prev.lng, poi.lat, poi.lng))
                    walk_min = int(walk_m / 80)
                    total_distance += walk_m

                arrival = total_time + walk_min
                dwell = 30  # Default dwell

                stop = RouteStop(
                    place_id=poi.id,
                    place_name=poi.name,
                    stop_type=poi.scene_id,
                    scene_id=poi.scene_id,
                    latitude=poi.lat,
                    longitude=poi.lng,
                    address=poi.address,
                    estimated_arrival_minutes=arrival,
                    estimated_dwell_minutes=dwell,
                    stop_reason="",
                    crowd_risk=poi.ugc_features.wait_risk if poi.ugc_features else 0.3,
                )
                stops.append(stop)
                total_time = arrival + dwell

                if i > 0:
                    legs.append(RouteLeg(
                        from_place_id=sr.stops[i - 1].id,
                        to_place_id=poi.id,
                        distance_meters=walk_m,
                        estimated_walk_minutes=walk_min,
                    ))

            if len(stops) < 2:
                continue

            breakdown = RouteScoreBreakdown(
                emotion_fit=sr.dimension_scores.get("emotion_fit", 0.5),
                distance_cost=sr.dimension_scores.get("distance_cost", 0.5),
                time_cost=sr.dimension_scores.get("time_cost", 0.5),
                crowd_risk=sr.dimension_scores.get("crowd_risk", 0.5),
                preference_match=sr.dimension_scores.get("preference_fit", 0.5),
                novelty=sr.dimension_scores.get("novelty", 0.5),
                recovery_value=sr.dimension_scores.get("recovery_value", 0.5),
                history_affinity=0.5,
            )

            score = RouteScore(
                final_score=sr.final_score,
                breakdown=breakdown,
                explanation=RouteExplanation(
                    overall_summary=sr.strategy_label,
                    dimension_explanations=sr.dimension_scores,
                ),
            )

            plans.append(RoutePlan(
                route_id=f"route_{uuid.uuid4().hex[:8]}",
                title=sr.strategy_label or "推荐路线",
                stops=stops,
                legs=legs,
                total_distance_meters=total_distance,
                estimated_total_minutes=total_time,
                route_score=score,
                risk_notes=[],
                recovery_narrative=[
                    {"step_number": j + 1, "scene_type": s.stop_type,
                     "place_name": s.place_name, "duration_minutes": s.estimated_dwell_minutes,
                     "description": ""}
                    for j, s in enumerate(stops)
                ],
            ))

        return plans
