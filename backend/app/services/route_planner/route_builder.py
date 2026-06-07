"""RouteBuilder — composes routes from candidate POIs.

Pipeline:
  Emotion → Need → Recovery Sequence → Candidate POIs → Route Composition

Each route = ordered stops selected from candidate pools, respecting
distance/time budgets and avoiding duplicate POIs.
"""

from __future__ import annotations

import math
import uuid
from dataclasses import dataclass, field

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.route import (
    ConstraintSet,
    EmotionNeedResult,
    RouteLeg,
    RoutePlan,
    RouteStop,
)
from app.schemas.place_scene import PlaceMatchResult
from app.services.route_planner.stop_scene_mapping import (
    DEFAULT_DWELL_MINUTES,
    get_scene_ids_for_stop,
)

logger = structlog.get_logger(__name__)

# Speed assumptions per pace
WALK_SPEED_MPM: dict[str, float] = {
    "slow": 60,    # meters per minute
    "normal": 80,
    "fast": 100,
}

# Minimum routes to produce
MIN_ROUTES = 2
MAX_ROUTES = 3
CANDIDATES_PER_STOP = 5


@dataclass
class StopCandidate:
    """A candidate POI for a specific stop position."""

    stop_index: int
    stop_type: str
    scene_id: str
    place: PlaceMatchResult


@dataclass
class CandidatePool:
    """All candidates organized by stop position."""

    stop_types: list[str]
    candidates_by_stop: list[list[StopCandidate]]


def _haversine_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> int:
    """Compute haversine distance in meters."""
    R = 6_371_000
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = (math.sin(dlat / 2) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         math.sin(dlng / 2) ** 2)
    return int(R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)))


class RouteBuilder:
    """Compose route plans from emotion need and candidate POIs."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def build_routes(
        self,
        need_result: EmotionNeedResult,
        candidates: dict[str, list[PlaceMatchResult]],
        constraints: ConstraintSet,
        user_lat: float,
        user_lng: float,
    ) -> list[RoutePlan]:
        """Build route plans from pre-fetched candidates.

        Args:
            need_result: Emotion → Need → Sequence mapping.
            candidates: stop_type → list of candidate places.
            constraints: User constraints (time, distance, etc.).
            user_lat: User latitude.
            user_lng: User longitude.

        Returns:
            2–3 route plans with distinct characteristics.
        """
        sequence = need_result.recovery_sequence
        walk_speed = WALK_SPEED_MPM.get(constraints.pace.value, 80)

        # Build candidate pool per stop
        pool = self._build_pool(sequence, candidates)
        if not pool.candidates_by_stop or all(
            not cands for cands in pool.candidates_by_stop
        ):
            logger.warning("route_builder.empty_pool", emotion=need_result.emotion)
            return []

        # Generate route candidates using greedy selection with diversity
        routes: list[RoutePlan] = []
        used_combos: set[tuple[int, ...]] = set()

        for strategy_idx in range(MAX_ROUTES):
            route = self._compose_single_route(
                pool=pool,
                constraints=constraints,
                user_lat=user_lat,
                user_lng=user_lng,
                walk_speed=walk_speed,
                strategy_idx=strategy_idx,
                used_combos=used_combos,
                need_result=need_result,
            )
            if route and self._is_valid_route(route, constraints):
                routes.append(route)
                combo = tuple(s.place_id for s in route.stops)
                used_combos.add(combo)

        # Sort by a preliminary score (will be re-scored by RouteScorer)
        routes.sort(key=lambda r: len(r.stops), reverse=True)
        return routes[:MAX_ROUTES]

    def _build_pool(
        self,
        sequence: list[str],
        candidates: dict[str, list[PlaceMatchResult]],
    ) -> CandidatePool:
        """Build organized candidate pool from raw candidates."""
        stops = []
        cands_by_stop = []

        for i, stop_type in enumerate(sequence):
            cands = candidates.get(stop_type, [])
            if not cands:
                # Try fallback scenes
                fallback_keys = ["relax", "walk", "enjoy"]
                for fb in fallback_keys:
                    cands = candidates.get(fb, [])
                    if cands:
                        stop_type = fb
                        break

            if cands:
                stops.append(stop_type)
                cands_by_stop.append([
                    StopCandidate(stop_index=i, stop_type=stop_type, scene_id="", place=p)
                    for p in cands
                ])

        return CandidatePool(stop_types=stops, candidates_by_stop=cands_by_stop)

    def _compose_single_route(
        self,
        pool: CandidatePool,
        constraints: ConstraintSet,
        user_lat: float,
        user_lng: float,
        walk_speed: float,
        strategy_idx: int,
        used_combos: set[tuple[int, ...]],
        need_result: EmotionNeedResult,
    ) -> RoutePlan | None:
        """Compose a single route using greedy selection.

        strategy_idx controls diversity:
          0 = best overall score
          1 = best emotion fit
          2 = shortest distance
        """
        selected_stops: list[RouteStop] = []
        selected_place_ids: set[int] = set()
        total_distance = 0
        total_time = 0

        for stop_idx, cands in enumerate(pool.candidates_by_stop):
            # Filter out already-selected places
            available = [
                c for c in cands if c.place.place_id not in selected_place_ids
            ]
            if not available:
                continue

            # Sort by strategy
            if strategy_idx == 0:
                available.sort(key=lambda c: c.place.match_score, reverse=True)
            elif strategy_idx == 1:
                # Prefer higher affinity
                available.sort(
                    key=lambda c: c.place.score_breakdown.get("scene_affinity", 0),
                    reverse=True,
                )
            else:
                # Prefer closer (lower distance_decay = farther, so reverse)
                available.sort(
                    key=lambda c: c.place.score_breakdown.get("distance_decay", 0),
                    reverse=True,
                )

            # Pick best candidate that doesn't blow the budget
            picked = None
            for cand in available:
                dist = self._compute_leg_distance(
                    selected_stops, cand.place, user_lat, user_lng
                )
                dwell = DEFAULT_DWELL_MINUTES.get(cand.stop_type, 30)
                walk_time = int(dist / walk_speed) if walk_speed > 0 else 0
                leg_time = walk_time + dwell

                if total_time + leg_time > constraints.time_budget_minutes:
                    continue
                if total_distance + dist > constraints.max_walking_distance_meters:
                    continue

                picked = (cand, dist, dwell, walk_time)
                break

            if picked is None:
                # Budget exhausted — skip this stop
                continue

            cand, dist, dwell, walk_time = picked
            arrival = total_time + (int(dist / walk_speed) if walk_speed > 0 else 0)

            stop = RouteStop(
                place_id=cand.place.place_id,
                place_name=cand.place.place_name,
                stop_type=cand.stop_type,
                scene_id=cand.scene_id or pool.stop_types[stop_idx],
                latitude=cand.place.latitude,
                longitude=cand.place.longitude,
                address=cand.place.address,
                estimated_arrival_minutes=arrival,
                estimated_dwell_minutes=dwell,
                stop_reason=_generate_stop_reason(cand.stop_type, need_result),
                crowd_risk=_estimate_crowd_risk(cand.place),
            )
            selected_stops.append(stop)
            selected_place_ids.add(cand.place.place_id)
            total_distance += dist
            total_time = arrival + dwell

        if len(selected_stops) < 2:
            return None

        # Build legs
        legs = []
        for i in range(len(selected_stops) - 1):
            s1 = selected_stops[i]
            s2 = selected_stops[i + 1]
            dist = _haversine_meters(s1.latitude, s1.longitude, s2.latitude, s2.longitude)
            legs.append(RouteLeg(
                from_place_id=s1.place_id,
                to_place_id=s2.place_id,
                distance_meters=dist,
                estimated_walk_minutes=int(dist / walk_speed) if walk_speed > 0 else 0,
            ))

        # Generate route title
        title = _generate_route_title(need_result, strategy_idx)

        # Build a placeholder score (will be replaced by RouteScorer)
        from app.schemas.route import RouteScore, RouteScoreBreakdown, RouteExplanation
        placeholder_score = RouteScore(
            final_score=0.0,
            breakdown=RouteScoreBreakdown(
                emotion_fit=0.0, distance_cost=0.0, time_cost=0.0,
                crowd_risk=0.0, preference_match=0.0, novelty=0.0, recovery_value=0.0,
            ),
            explanation=RouteExplanation(
                overall_summary="",
                dimension_explanations={},
            ),
        )

        return RoutePlan(
            route_id=f"route_{uuid.uuid4().hex[:8]}",
            title=title,
            stops=selected_stops,
            legs=legs,
            total_distance_meters=total_distance,
            estimated_total_minutes=total_time,
            route_score=placeholder_score,
            risk_notes=[],
        )

    def _compute_leg_distance(
        self,
        current_stops: list[RouteStop],
        candidate: PlaceMatchResult,
        user_lat: float,
        user_lng: float,
    ) -> int:
        """Compute walking meters from last stop (or user) to candidate."""
        if current_stops:
            last = current_stops[-1]
            return _haversine_meters(
                last.latitude, last.longitude,
                candidate.latitude, candidate.longitude,
            )
        return _haversine_meters(
            user_lat, user_lng,
            candidate.latitude, candidate.longitude,
        )

    def _is_valid_route(self, route: RoutePlan, constraints: ConstraintSet) -> bool:
        """Check route meets minimum quality bar."""
        return (
            len(route.stops) >= 2
            and route.total_distance_meters <= constraints.max_walking_distance_meters
            and route.estimated_total_minutes <= constraints.time_budget_minutes
        )


def _generate_stop_reason(stop_type: str, need_result: EmotionNeedResult) -> str:
    """Generate a human-readable reason for why this stop fits."""
    reasons = {
        "rest": "在这里慢下来，给自己一段安静的时间",
        "restorative_environment": "自然环境帮助恢复精力",
        "light_activity": "轻度活动让身体慢慢苏醒",
        "walk": "散步是最好的放松方式之一",
        "release": "释放身体里积压的能量",
        "soothe": "舒缓紧张的情绪",
        "pleasure": "给自己一点小确幸",
        "comfort": "找到让自己安心的地方",
        "explore": "发现一些新鲜事物",
        "interact": "与周围的环境互动",
        "immerse": "沉浸在有趣的体验中",
        "enjoy": "享受当下",
        "relax": "放松身心",
    }
    base = reasons.get(stop_type, "适合你现在的状态")
    return base


def _estimate_crowd_risk(place: PlaceMatchResult) -> float:
    """Estimate crowd risk from place popularity. 0=empty, 1=packed."""
    # Use inverse of distance_decay as a proxy for popularity
    # Higher decay = farther = usually less crowded
    decay = place.score_breakdown.get("distance_decay", 0.5)
    # Popular central places have high decay (close = high value), so risk ≈ decay
    return round(min(1.0, max(0.0, decay * 0.8)), 2)


def _generate_route_title(need_result: EmotionNeedResult, strategy_idx: int) -> str:
    """Generate a route title from emotional arc and strategy."""
    style_titles = {
        "low_pressure": ["安静恢复路线", "慢节奏路线", "轻松路线"],
        "ultra_low_pressure": ["深度放松路线", "极简恢复路线", "静谧路线"],
        "gentle_release": ["释放压力路线", "舒缓心情路线", "减压路线"],
        "calming": ["平静路线", "安宁路线", "舒缓路线"],
        "explorative": ["探索发现路线", "新鲜体验路线", "趣味路线"],
        "gentle_comfort": ["温暖治愈路线", "舒适路线", "暖心路线"],
        "social_light": ["轻松社交路线", "温暖路线", "陪伴路线"],
        "celebratory": ["开心路线", "享受路线", "愉悦路线"],
        "active": ["活力路线", "探索路线", "能量路线"],
        "slow_enjoyment": ["慢享路线", "品味路线", "悠然路线"],
        "balanced": ["平衡路线", "舒适路线", "轻松路线"],
    }
    titles = style_titles.get(need_result.route_style, ["推荐路线", "精选路线", "为你定制"])
    idx = min(strategy_idx, len(titles) - 1)
    return titles[idx]
