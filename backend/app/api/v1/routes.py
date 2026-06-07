"""Route Planner API endpoints -- POST /routes/plan, /routes/adjust, feedback, history, profile."""

from __future__ import annotations

import time
import uuid
from collections import defaultdict
from datetime import datetime, timedelta

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_async_session
from app.schemas.route import (
    AdjustmentType,
    ConstraintSet,
    RouteAdjustRequest,
    RouteAdjustResponse,
    RouteFeedbackRequest,
    RouteFeedbackStatsResponse,
    RoutePlanRequest,
    RoutePlanResponse,
    RouteReplanRequest,
    RouteReplanResponse,
)
from app.services.feedback.service import FeedbackService
from app.services.preference_learning.service import (
    PreferenceLearningService,
    build_cold_start_preferences,
    build_fused_preferences,
)
from app.services.route_planner.recovery_route_generator import (
    RecoveryRouteGenerator,
)

logger = structlog.get_logger(__name__)

router = APIRouter()


def _resolve_session_id(request: Request, response: Response | None = None) -> str:
    """Resolve session ID from request headers.

    Priority: X-Device-ID > X-Session-Id > generated UUID.
    If a new UUID is generated and response is provided, sets X-Session-Id header.
    """
    session_id = request.headers.get("X-Device-ID", "").strip()
    if session_id:
        return session_id
    session_id = request.headers.get("X-Session-Id", "").strip()
    if session_id:
        return session_id
    # Generate and return new UUID
    new_id = str(uuid.uuid4())
    if response is not None:
        response.headers["X-Session-Id"] = new_id
    return new_id


def _build_scored_routes_for_tradeoff(routes):
    """Build lightweight objects for TradeoffEngine from RoutePlan schemas."""
    from dataclasses import dataclass, field as dc_field

    @dataclass
    class _TradeoffRoute:
        stops: list = dc_field(default_factory=list)
        quality_score: float = 0.0
        final_score: float = 0.0
        dimension_scores: dict = dc_field(default_factory=dict)
        strategy_label: str = ""
        narrative: str = ""

    result = []
    for route in routes:
        breakdown = route.route_score.breakdown if route.route_score else None
        dims = {}
        if breakdown:
            dims = {
                "emotion_fit": breakdown.emotion_fit,
                "preference_fit": breakdown.preference_match,
                "ugc_fit": 0.5,
                "distance_cost": breakdown.distance_cost,
                "time_cost": breakdown.time_cost,
                "novelty": breakdown.novelty,
                "crowd_risk": breakdown.crowd_risk,
                "recovery_value": breakdown.recovery_value,
            }
        result.append(_TradeoffRoute(
            stops=route.stops,
            quality_score=route.route_score.final_score if route.route_score else 0.0,
            final_score=route.route_score.final_score if route.route_score else 0.0,
            dimension_scores=dims,
            strategy_label=route.title,
        ))
    return result

# In-memory cache for original route requests with TTL (Redis-ready replacement)
_route_request_cache: dict[str, tuple[RoutePlanRequest, datetime]] = {}
_CACHE_TTL = timedelta(minutes=30)
_CACHE_MAX_SIZE = 200

# Cache for route stop metadata (scene_id, place_id, tags) keyed by route_id
_route_stops_cache: dict[str, tuple[list[dict[str, str]], datetime]] = {}


def _cache_get(route_id: str) -> RoutePlanRequest | None:
    """Get cached request, evicting expired entries."""
    entry = _route_request_cache.get(route_id)
    if entry is None:
        return None
    req, ts = entry
    if datetime.now() - ts > _CACHE_TTL:
        del _route_request_cache[route_id]
        return None
    return req


def _cache_put(route_id: str, request_body: RoutePlanRequest) -> None:
    """Cache a request with TTL, evicting oldest if at capacity."""
    # Evict expired entries
    now = datetime.now()
    expired = [k for k, (_, ts) in _route_request_cache.items() if now - ts > _CACHE_TTL]
    for k in expired:
        del _route_request_cache[k]

    # Evict oldest if at capacity
    if len(_route_request_cache) >= _CACHE_MAX_SIZE:
        oldest_key = min(_route_request_cache, key=lambda k: _route_request_cache[k][1])
        del _route_request_cache[oldest_key]

    _route_request_cache[route_id] = (request_body, now)


def _apply_adjustment(
    original: RoutePlanRequest,
    adjustment_type: AdjustmentType,
    additional: ConstraintSet | None,
) -> RoutePlanRequest:
    """Apply adjustment to the original request constraints."""
    constraints = original.constraints or ConstraintSet()

    if adjustment_type == AdjustmentType.LESS_WALKING:
        constraints = ConstraintSet(
            time_budget_minutes=constraints.time_budget_minutes,
            max_walking_distance_meters=max(500, constraints.max_walking_distance_meters // 2),
            queue_tolerance=constraints.queue_tolerance,
            food_preference=constraints.food_preference,
            pace=constraints.pace,
            budget_level=constraints.budget_level,
        )
    elif adjustment_type == AdjustmentType.LESS_QUEUING:
        from app.schemas.route import QueueTolerance
        constraints = ConstraintSet(
            time_budget_minutes=constraints.time_budget_minutes,
            max_walking_distance_meters=constraints.max_walking_distance_meters,
            queue_tolerance=QueueTolerance.NONE,
            food_preference=constraints.food_preference,
            pace=constraints.pace,
            budget_level=constraints.budget_level,
        )
    elif adjustment_type == AdjustmentType.TIME_PRIORITY:
        constraints = ConstraintSet(
            time_budget_minutes=max(60, constraints.time_budget_minutes - 30),
            max_walking_distance_meters=constraints.max_walking_distance_meters,
            queue_tolerance=constraints.queue_tolerance,
            food_preference=constraints.food_preference,
            pace=constraints.pace,
            budget_level=constraints.budget_level,
        )

    # Apply any additional explicit constraints
    if additional:
        for field_name in additional.model_fields:
            val = getattr(additional, field_name)
            if val is not None:
                setattr(constraints, field_name, val)

    # Build new request with updated constraints
    return RoutePlanRequest(
        emotion=original.emotion,
        user_lat=original.user_lat,
        user_lng=original.user_lng,
        time_budget_minutes=original.time_budget_minutes,
        constraints=constraints,
        user_text=original.user_text,
        poi_names=list(original.poi_names),
        departure_time=original.departure_time,
        weather=original.weather,
    )


@router.post("/plan", response_model=RoutePlanResponse)
async def plan_route(
    request_body: RoutePlanRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_async_session),
) -> RoutePlanResponse:
    """Plan emotion-driven recovery routes.

    V2 Pipeline (new):
      Intent → EmotionRouteGraph → POIUniverse → ConstraintSolver → RouteOptimizer

    Falls back to V1 pipeline on V2 failure.
    """
    generator = RecoveryRouteGenerator(db)

    # Ensure constraints have defaults
    if request_body.constraints is None:
        request_body.constraints = ConstraintSet()

    # Resolve session ID: X-Device-ID > X-Session-Id > generated UUID
    session_id = _resolve_session_id(request, response)

    # Load preference profile (fused: cold-start + history)
    preference_profile = None
    is_cold_start = False
    user_id = getattr(request.state, "user_id", None)

    # Parse intent for cold-start fusion
    parsed_intent = None
    if request_body.user_text:
        try:
            from app.services.route_agent.intent_parser import IntentParser
            parser = IntentParser()
            parsed_intent, _ = await parser.parse(request_body.user_text)
        except Exception as e:
            logger.debug("intent.parse.failed", error=str(e))

    if user_id:
        try:
            preference_profile = await build_fused_preferences(
                user_id, db, parsed_intent,
            )
            is_cold_start = not preference_profile or all(
                v == 0.5 for v in preference_profile.values()
            )
        except Exception as e:
            logger.debug("preference.fused.failed", error=str(e))

    # Fallback to pure cold-start if fused failed
    if not preference_profile and parsed_intent:
        preference_profile = build_cold_start_preferences(parsed_intent)
        is_cold_start = True
        logger.info("plan_route.cold_start", mood=parsed_intent.mood)
    elif not preference_profile:
        is_cold_start = True

    # Load Action Intelligence context if enabled
    departure_predictor = None
    prediction_context = None
    quality_weight = 0.6
    departure_weight = 0.4

    from app.core.config import get_settings
    if get_settings().ACTION_INTELLIGENCE_ENABLED:
        try:
            from app.services.action_intelligence.departure_predictor import RuleBasedPredictor
            from app.services.action_intelligence.models import PredictionContext
            from app.services.action_intelligence.learning_pipeline import LearningPipeline

            departure_predictor = RuleBasedPredictor()
            pipeline = LearningPipeline(db)
            action_profile = await pipeline.get_action_profile(user_id or 1)

            prediction_context = PredictionContext(
                emotion=request_body.emotion or "",
                time_of_day=datetime.now(),
                weather=request_body.weather,
                historical_behavior=action_profile,
            )
        except Exception as e:
            logger.debug("action_intelligence.load.failed", error=str(e))

    # Try V2 pipeline first
    response = await generator.generate_v2(
        request_body, preference_profile,
        departure_predictor=departure_predictor,
        prediction_context=prediction_context,
        quality_weight=quality_weight,
        departure_weight=departure_weight,
    )

    if response is None:
        # Fallback to V1 pipeline
        logger.info("plan_route.fallback_to_v1")
        response = await generator.generate(request_body, preference_profile)

    # Mark cold start
    response.cold_start = is_cold_start

    # TradeoffEngine: analyze top routes for gain/sacrifice labels
    if response.routes and len(response.routes) >= 2:
        try:
            from app.services.tradeoff_engine import TradeoffEngine
            from app.services.route_optimizer.optimizer import ScoredRoute

            engine = TradeoffEngine()
            # Build ScoredRoute-like objects from RoutePlan for TradeoffEngine
            scored_for_tradeoff = _build_scored_routes_for_tradeoff(response.routes)
            tradeoff_results = engine.analyze(
                scored_for_tradeoff,
                recovery_goal=response.recovery_goal or "",
            )
            for route, tradeoff in zip(response.routes, tradeoff_results):
                route.tradeoff = tradeoff
        except Exception as e:
            logger.debug("tradeoff.analysis.failed", error=str(e))

    # Persist route plan to DB
    if response.routes and session_id:
        try:
            from app.repositories.route_plan_repo import RoutePlanRepository

            repo = RoutePlanRepository(db)
            plan = await repo.create_plan(
                user_session_id=session_id,
                emotion_state={"emotion": request_body.emotion},
                constraint_json=request_body.constraints.model_dump(),
                tradeoff_labels_json={
                    str(i): r.tradeoff.model_dump() if r.tradeoff else {}
                    for i, r in enumerate(response.routes)
                },
            )
            # Create stops for the first (recommended) route
            if response.routes[0].stops:
                stops_data = []
                for j, stop in enumerate(response.routes[0].stops):
                    stops_data.append({
                        "poi_id": str(stop.place_id),
                        "stop_order": j,
                        "arrival_time": None,
                        "dwell_minutes": stop.estimated_dwell_minutes,
                        "transport_mode": "walking",
                        "leg_duration_seconds": None,
                    })
                await repo.create_stops(plan.id, stops_data)
            response.route_plan_id = str(plan.public_id)
        except Exception as e:
            logger.debug("route_plan.persist.failed", error=str(e))

    # Cache request and stop metadata for adjust/feedback endpoints
    if response.routes:
        for route in response.routes:
            _cache_put(route.route_id, request_body)
            _route_stops_cache[route.route_id] = (
                [
                    {"scene_id": stop.scene_id, "place_id": str(stop.place_id)}
                    for stop in route.stops
                ],
                datetime.now(),
            )

    # Record route_view event
    if user_id and response.routes:
        try:
            feedback_service = FeedbackService(db)
            await feedback_service.record_event(
                user_id=user_id,
                route_id=response.routes[0].route_id,
                event_type="route_view",
            )
        except Exception as e:
            logger.debug("feedback.record.failed", error=str(e))

    return response


@router.post("/adjust", response_model=RouteAdjustResponse)
async def adjust_route(
    request_body: RouteAdjustRequest,
    request: Request,
    db: AsyncSession = Depends(get_async_session),
) -> RouteAdjustResponse:
    """Re-rank routes based on adjustment preference.

    Uses cached original request context when available.
    """
    start = time.monotonic()

    # Try to recover original request from cache
    original = _cache_get(request_body.route_id)

    if original:
        # Apply adjustment to constraints
        adjusted = _apply_adjustment(
            original, request_body.adjustment_type,
            request_body.additional_constraints,
        )

        # Load preference profile for adjusted route
        preference_profile = None
        user_id = getattr(request.state, "user_id", None)
        if user_id:
            try:
                pref_service = PreferenceLearningService(db)
                weights = await pref_service.get_preference_weights(user_id)
                if weights:
                    preference_profile = weights
            except Exception as e:
                logger.debug("adjust.preference.load.failed", error=str(e))

        # Load Action Intelligence context if enabled
        departure_predictor = None
        prediction_context = None
        from app.core.config import get_settings
        if get_settings().ACTION_INTELLIGENCE_ENABLED:
            try:
                from app.services.action_intelligence.departure_predictor import RuleBasedPredictor
                from app.services.action_intelligence.models import PredictionContext
                from app.services.action_intelligence.learning_pipeline import LearningPipeline

                departure_predictor = RuleBasedPredictor()
                pipeline = LearningPipeline(db)
                action_profile = await pipeline.get_action_profile(user_id or 1)

                prediction_context = PredictionContext(
                    emotion=adjusted.emotion or "",
                    time_of_day=datetime.now(),
                    weather=adjusted.weather,
                    historical_behavior=action_profile,
                )
            except Exception as e:
                logger.debug("adjust.action_intelligence.load.failed", error=str(e))

        # Re-plan with adjusted constraints
        generator = RecoveryRouteGenerator(db)
        response = await generator.generate_v2(
            adjusted, preference_profile,
            departure_predictor=departure_predictor,
            prediction_context=prediction_context,
        )
        if response is None:
            response = await generator.generate(adjusted, preference_profile)

        elapsed = int((time.monotonic() - start) * 1000)
        return RouteAdjustResponse(
            routes=response.routes,
            adjustment_applied=request_body.adjustment_type.value,
            original_route_id=request_body.route_id,
        )

    # Fallback: no cached context
    logger.warning("adjust.no_cached_context", route_id=request_body.route_id)
    elapsed = int((time.monotonic() - start) * 1000)
    return RouteAdjustResponse(
        routes=[],
        adjustment_applied=request_body.adjustment_type.value,
        original_route_id=request_body.route_id,
    )


@router.post("/{route_id}/feedback", status_code=201)
async def submit_route_feedback(
    route_id: str,
    feedback: RouteFeedbackRequest,
    request: Request,
    db: AsyncSession = Depends(get_async_session),
) -> dict:
    """Submit route-level feedback. Persists to route_events table."""
    user_id = getattr(request.state, "user_id", 0)

    event_type_map = {
        "completed": "route_complete",
        "abandoned": "route_abort",
        "liked": "route_select",
        "disliked": "route_abort",
        "skipped": "route_abort",
    }
    event_type = event_type_map.get(feedback.feedback_action.value, "route_view")

    feedback_service = FeedbackService(db)
    event, was_created = await feedback_service.record_event(
        user_id=user_id,
        route_id=route_id,
        event_type=event_type,
        metadata={
            "feedback_action": feedback.feedback_action.value,
            "stops_visited": feedback.stops_visited,
        },
    )

    # Update preference profile if user exists
    if user_id and event_type in ("route_complete", "route_abort"):
        try:
            pref_service = PreferenceLearningService(db)

            # Extract scene_types and place_ids from cached route stops
            stops_entry = _route_stops_cache.get(route_id)
            if stops_entry:
                cached_stops, cached_ts = stops_entry
                if datetime.now() - cached_ts > _CACHE_TTL:
                    cached_stops = []
            else:
                cached_stops = []
            if feedback.stops_visited:
                # stops_visited is a count — take the first N stops
                stops_data = [
                    s for s in cached_stops[:feedback.stops_visited]
                    if s["scene_id"]
                ]
            else:
                stops_data = [s for s in cached_stops if s["scene_id"]]

            if not stops_data:
                stops_data = [{"scene_id": None, "place_id": None}]

            # Collect tags from Place models for tag_preferences learning
            all_tags: list[str] = []
            place_ids = [s["place_id"] for s in stops_data if s.get("place_id")]
            if place_ids:
                from app.models.discovery.place import Place
                from sqlalchemy import select
                stmt = select(Place).where(Place.id.in_(place_ids))
                result = await db.execute(stmt)
                places = result.scalars().all()
                for place in places:
                    if place.tags:
                        if isinstance(place.tags, list):
                            all_tags.extend(place.tags)
                        elif isinstance(place.tags, dict):
                            all_tags.extend(place.tags.keys())

            # Get constraint_tendencies from the cached original request
            constraint_tendencies: dict = {}
            original_req = _cache_get(route_id)
            if original_req and original_req.constraints:
                c = original_req.constraints
                constraint_tendencies = {
                    "queue_tolerance": c.queue_tolerance.value if c.queue_tolerance else None,
                    "pace": c.pace.value if c.pace else None,
                    "food_preference": c.food_preference.value if c.food_preference else None,
                    "budget_level": c.budget_level if c.budget_level else None,
                }

            for stop_data in stops_data:
                metadata: dict = {}
                if all_tags:
                    metadata["tags"] = list(set(all_tags))
                if constraint_tendencies:
                    metadata["constraint_tendencies"] = constraint_tendencies
                await pref_service.update_from_event(
                    user_id=user_id,
                    event_type=event_type,
                    scene_type=stop_data["scene_id"],
                    metadata=metadata or None,
                )

            # Deduplicate: also update once per unique scene_type
            # (the per-stop loop above already handles this since each stop
            #  has a scene_id — duplicate scene_ids mean the scene appeared
            #  multiple times, which is a valid signal worth double-weighting)
        except Exception as e:
            logger.debug("preference.update.failed", error=str(e))

    return {
        "route_id": route_id,
        "feedback_action": feedback.feedback_action.value,
        "status": "accepted",
        "persisted": was_created,
    }


@router.post("/replan", response_model=RouteReplanResponse)
async def replan_route(
    request_body: RouteReplanRequest,
    request: Request,
    db: AsyncSession = Depends(get_async_session),
) -> RouteReplanResponse:
    """Replan an in-progress route.

    Preserves completed stops and regenerates subsequent stops
    based on updated constraints (time, weather, venue status, etc.).
    """
    from app.services.route_planner.replanner import RouteReplanner

    replanner = RouteReplanner(db)

    # Try to get original route from cache
    original_route = None
    cached_request = _cache_get(request_body.original_route_id)
    if cached_request:
        # Re-generate the original route to get the RoutePlan object
        generator = RecoveryRouteGenerator(db)
        response = await generator.generate_v2(cached_request)
        if response and response.routes:
            original_route = response.routes[0]

    result = await replanner.replan(request_body, original_route)

    # Persist: mark old plan as abandoned, create new plan
    plan_session_id = _resolve_session_id(request)
    if plan_session_id and result.route:
        try:
            from app.repositories.route_plan_repo import RoutePlanRepository

            repo = RoutePlanRepository(db)
            # Try to find and abandon the original plan
            history = await repo.get_history(plan_session_id, limit=5)
            for plan in history:
                if plan.status == "active":
                    await repo.update_status(plan.id, "abandoned")
                    break

            # Create new plan
            new_plan = await repo.create_plan(
                user_session_id=plan_session_id,
                emotion_state={"replan_reason": request_body.replan_reason},
                constraint_json=cached_request.constraints.model_dump() if cached_request and cached_request.constraints else {},
            )
            if result.route.stops:
                stops_data = []
                for j, stop in enumerate(result.route.stops):
                    stops_data.append({
                        "poi_id": str(stop.place_id),
                        "stop_order": j,
                        "arrival_time": None,
                        "dwell_minutes": stop.estimated_dwell_minutes,
                        "transport_mode": "walking",
                        "leg_duration_seconds": None,
                    })
                await repo.create_stops(new_plan.id, stops_data)
        except Exception as e:
            logger.debug("replan.persist.failed", error=str(e))

    return result


@router.get("/history")
async def get_route_history(
    request: Request,
    db: AsyncSession = Depends(get_async_session),
) -> list[dict]:
    """Get user's route history with event summaries."""
    user_id = getattr(request.state, "user_id", 0)
    if not user_id:
        return []

    feedback_service = FeedbackService(db)
    return await feedback_service.get_route_history(user_id, limit=20)


@router.get("/{route_id}")
async def get_route_detail(
    route_id: str,
    db: AsyncSession = Depends(get_async_session),
) -> dict:
    """Get a single route plan by ID with full details."""
    from app.repositories.route_plan_repo import RoutePlanRepository

    repo = RoutePlanRepository(db)
    plan = await repo.get_plan_by_public_id(route_id)
    if not plan:
        raise HTTPException(status_code=404, detail="Route plan not found")

    return {
        "route_plan_id": str(plan.public_id),
        "user_session_id": plan.user_session_id,
        "emotion_state": plan.emotion_state,
        "constraint_json": plan.constraint_json,
        "tradeoff_labels_json": plan.tradeoff_labels_json,
        "status": plan.status,
        "created_at": plan.created_at.isoformat() if plan.created_at else None,
        "stops": [
            {
                "poi_id": stop.poi_id,
                "stop_order": stop.stop_order,
                "dwell_minutes": stop.dwell_minutes,
                "is_completed": stop.is_completed,
                "skipped_reason": stop.skipped_reason,
            }
            for stop in (plan.stops or [])
        ],
    }


@router.get("/session/{session_id}/history")
async def get_session_route_history(
    session_id: str,
    db: AsyncSession = Depends(get_async_session),
) -> list[dict]:
    """Get route history for a session from persistent storage."""
    from app.repositories.route_plan_repo import RoutePlanRepository

    repo = RoutePlanRepository(db)
    plans = await repo.get_history(session_id, limit=20)

    return [
        {
            "route_plan_id": str(p.public_id),
            "status": p.status,
            "emotion_state": p.emotion_state,
            "tradeoff_labels_json": p.tradeoff_labels_json,
            "created_at": p.created_at.isoformat() if p.created_at else None,
            "stop_count": len(p.stops) if p.stops else 0,
        }
        for p in plans
    ]


@router.get("/profile")
async def get_preference_profile(
    request: Request,
    db: AsyncSession = Depends(get_async_session),
) -> dict:
    """Get user's preference profile."""
    user_id = getattr(request.state, "user_id", 0)
    if not user_id:
        return {"scene_preferences": {}, "tag_preferences": {}, "constraint_tendencies": {}}

    pref_service = PreferenceLearningService(db)
    profile = await pref_service.get_profile(user_id)

    if profile is None:
        return {"scene_preferences": {}, "tag_preferences": {}, "constraint_tendencies": {}}

    return {
        "user_id": user_id,
        "scene_preferences": profile.scene_preferences,
        "tag_preferences": profile.tag_preferences,
        "constraint_tendencies": profile.constraint_tendencies,
    }
