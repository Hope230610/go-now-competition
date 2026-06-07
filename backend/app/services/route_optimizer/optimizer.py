"""Route Optimizer — generate → score → filter → narrate pipeline.

Replaces the greedy RouteBuilder with a combinatorial approach that
explores more route combinations and produces 3 differentiated results.
"""

from __future__ import annotations

import asyncio
import itertools
import logging
import math
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from app.domain.emotion_graph.graph import GraphQueryResult
from app.schemas.route import ConstraintSet, EliminatedPOI, EliminatedReasonCategory
from app.services.poi_universe.models import UnifiedPOI
from app.services.route_solver.solver import ConstraintSolver, ConstraintResult
from app.services.route_planner.recovery_goal import (
    RecoveryGoal,
    get_goal_scene_affinity,
)
from app.services.ugc.models import UGCFeatureVector

if TYPE_CHECKING:
    from app.domain.emotion.recovery_sequence import RecoverySequenceDomain
    from app.services.action_intelligence.departure_predictor import DeparturePredictor
    from app.services.action_intelligence.models import PredictionContext

logger = logging.getLogger(__name__)

# Monitoring counters for Amap road network API
_amap_success_count = 0
_amap_fallback_count = 0

# Scoring weights (8 dimensions — must match RouteScoreBreakdown schema)
_OPTIMIZER_WEIGHTS = {
    "emotion_fit": 0.20,
    "preference_fit": 0.15,
    "ugc_fit": 0.10,
    "distance_cost": 0.10,
    "time_cost": 0.08,
    "novelty": 0.07,
    "crowd_risk": 0.10,
    "recovery_value": 0.20,
}

# Three differentiated weight presets for route diversity
STRATEGY_WEIGHTS: dict[str, dict[str, float]] = {
    "恢复优先": {
        "emotion_fit": 0.40, "recovery_value": 0.20,
        "ugc_fit": 0.10, "preference_fit": 0.10,
        "distance_cost": 0.08, "time_cost": 0.05,
        "novelty": 0.04, "crowd_risk": 0.03,
    },
    "探索优先": {
        "novelty": 0.30, "emotion_fit": 0.15,
        "preference_fit": 0.15, "ugc_fit": 0.10,
        "distance_cost": 0.10, "time_cost": 0.08,
        "crowd_risk": 0.07, "recovery_value": 0.05,
    },
    "效率优先": {
        "time_cost": 0.30, "distance_cost": 0.25,
        "ugc_fit": 0.12, "crowd_risk": 0.10,
        "emotion_fit": 0.08, "preference_fit": 0.07,
        "novelty": 0.05, "recovery_value": 0.03,
    },
}

_MAX_CANDIDATES = 100
_TOP_K_FILTERED = 10
_TOP_K_FINAL = 3
_MAX_AMAP_CALLS = 10
_HAVERSINE_SPEED_MPS = 1.39  # 5 km/h walking speed for fallback


@dataclass
class RoadNetworkTime:
    """Road network time data for a route leg."""

    distance_m: int
    duration_s: int
    is_estimated: bool = True


async def _fetch_road_network_times(
    routes: list[list[UnifiedPOI]],
) -> dict[tuple[str, str], RoadNetworkTime]:
    """Fetch real road network times from Amap for unique stop pairs.

    Deduplicates stop pairs across all routes to limit API calls.
    Falls back to Haversine estimation on API failure.

    Args:
        routes: List of routes, each a list of UnifiedPOI stops.

    Returns:
        Dict mapping (stop_a_id, stop_b_id) -> RoadNetworkTime.
    """
    global _amap_success_count, _amap_fallback_count

    # Collect unique stop pairs
    unique_pairs: dict[tuple[str, str], tuple[UnifiedPOI, UnifiedPOI]] = {}
    for route in routes:
        for i in range(len(route) - 1):
            a, b = route[i], route[i + 1]
            pair_key = (a.id, b.id)
            if pair_key not in unique_pairs:
                unique_pairs[pair_key] = (a, b)

    if not unique_pairs:
        return {}

    # Limit to _MAX_AMAP_CALLS
    pairs_to_fetch = list(unique_pairs.items())[:_MAX_AMAP_CALLS]
    results: dict[tuple[str, str], RoadNetworkTime] = {}

    try:
        from app.services.amap_route_client import AmapRouteClient

        client = AmapRouteClient()
        semaphore = asyncio.Semaphore(5)  # Concurrency limit

        async def fetch_one(
            pair_key: tuple[str, str], a: UnifiedPOI, b: UnifiedPOI
        ) -> tuple[tuple[str, str], RoadNetworkTime]:
            global _amap_success_count, _amap_fallback_count
            async with semaphore:
                try:
                    mode = AmapRouteClient.select_transport_mode(
                        _haversine_dist_m(a.lat, a.lng, b.lat, b.lng)
                    )
                    result = await client.get_route(a.lng, a.lat, b.lng, b.lat, mode)
                    if result.estimated:
                        _amap_fallback_count += 1
                    else:
                        _amap_success_count += 1
                    return pair_key, RoadNetworkTime(
                        distance_m=result.distance_m,
                        duration_s=result.duration_s,
                        is_estimated=result.estimated,
                    )
                except Exception as e:
                    logger.warning("road_network.fetch_failed: %s → %s: %s", a.name, b.name, e)
                    _amap_fallback_count += 1
                    dist_m = int(_haversine_dist_m(a.lat, a.lng, b.lat, b.lng))
                    return pair_key, RoadNetworkTime(
                        distance_m=dist_m,
                        duration_s=int(dist_m / _HAVERSINE_SPEED_MPS),
                        is_estimated=True,
                    )

        tasks = [
            fetch_one(pair_key, a, b)
            for pair_key, (a, b) in pairs_to_fetch
        ]
        fetched = await asyncio.gather(*tasks)
        for pair_key, rnt in fetched:
            results[pair_key] = rnt

    except ImportError:
        logger.warning("road_network.amap_client_unavailable, using Haversine fallback")
        _amap_fallback_count += len(pairs_to_fetch)
        for pair_key, (a, b) in pairs_to_fetch:
            dist_m = int(_haversine_dist_m(a.lat, a.lng, b.lat, b.lng))
            results[pair_key] = RoadNetworkTime(
                distance_m=dist_m,
                duration_s=int(dist_m / _HAVERSINE_SPEED_MPS),
                is_estimated=True,
            )

    logger.info(
        "road_network.summary: amap_success=%d, amap_fallback=%d, total_pairs=%d",
        _amap_success_count, _amap_fallback_count, len(results),
    )
    return results


def _haversine_dist_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Haversine distance in meters."""
    R = 6371000.0
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = (math.sin(dlat / 2) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         math.sin(dlng / 2) ** 2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c


@dataclass
class ScoredRoute:
    """A candidate route with its computed scores."""

    stops: list[UnifiedPOI]
    quality_score: float = 0.0
    departure_probability: float = 0.5
    final_score: float = 0.0
    dimension_scores: dict[str, float] = field(default_factory=dict)
    constraint_result: ConstraintResult | None = None
    narrative: str = ""
    strategy_label: str = ""


class RouteOptimizer:
    """Generate and optimize route candidates."""

    def __init__(self) -> None:
        self._solver = ConstraintSolver()

    async def optimize(
        self,
        candidate_pool: dict[str, list[UnifiedPOI]],
        graph_result: GraphQueryResult,
        constraints: ConstraintSet,
        recovery_goal: RecoveryGoal,
        preference_profile: dict[str, float] | None = None,
        recovery_sequence: tuple[str, ...] | None = None,
        departure_predictor: "DeparturePredictor | None" = None,
        prediction_context: "PredictionContext | None" = None,
        quality_weight: float = 0.6,
        departure_weight: float = 0.4,
    ) -> tuple[list[ScoredRoute], bool, list[EliminatedPOI]]:
        """Run the full optimization pipeline.

        Returns (top_3_routes, diversity_warning, eliminated_pois).
        """
        try:
            return await self._optimize_inner(
                candidate_pool, graph_result, constraints, recovery_goal,
                preference_profile, recovery_sequence, departure_predictor,
                prediction_context, quality_weight, departure_weight,
            )
        except Exception as e:
            logger.exception("RouteOptimizer.optimize failed: %s", e)
            return [], False, []

    async def _optimize_inner(
        self,
        candidate_pool: dict[str, list[UnifiedPOI]],
        graph_result: GraphQueryResult,
        constraints: ConstraintSet,
        recovery_goal: RecoveryGoal,
        preference_profile: dict[str, float] | None = None,
        recovery_sequence: tuple[str, ...] | None = None,
        departure_predictor: "DeparturePredictor | None" = None,
        prediction_context: "PredictionContext | None" = None,
        quality_weight: float = 0.6,
        departure_weight: float = 0.4,
    ) -> tuple[list[ScoredRoute], bool, list[EliminatedPOI]]:
        """Inner optimization logic — exceptions caught by optimize()."""
        # Step 1: Generate candidate routes from pool
        candidates = self._generate_candidates(candidate_pool, recovery_sequence)
        logger.info("RouteOptimizer: generated %d candidate routes", len(candidates))

        if not candidates:
            return [], False, []

        # Step 2: Fetch real road network times from Amap
        road_times = await _fetch_road_network_times(candidates)

        # Step 3: Constraint evaluation with relaxation
        constraint_results = self._solver.evaluate_batch_with_relaxation(
            candidates, constraints, min_valid=3,
        )

        # Step 4: Score all candidates
        scored: list[ScoredRoute] = []
        for stops, cr in zip(candidates, constraint_results):
            route = ScoredRoute(stops=stops, constraint_result=cr)
            route.dimension_scores = self._compute_scores(
                stops, graph_result, recovery_goal, preference_profile, cr,
                road_times=road_times,
            )
            route.quality_score = self._weighted_score(route.dimension_scores)

            # Compute departure probability if predictor is available
            if departure_predictor and prediction_context:
                ctx = self._enrich_prediction_context(
                    prediction_context, stops, route
                )
                route.departure_probability = departure_predictor.predict(ctx)
            else:
                route.departure_probability = 0.5

            # FinalScore combines quality and departure probability
            route.final_score = (
                route.quality_score * quality_weight
                + route.departure_probability * departure_weight
            )
            scored.append(route)

        # Step 5: Sort and take Top K
        scored.sort(key=lambda r: r.final_score, reverse=True)
        top_10 = scored[:_TOP_K_FILTERED]

        # Step 6: Generate narratives for top routes
        for route in top_10:
            route.narrative = self._build_narrative(route, recovery_goal)

        # Step 7: Ensure diversity and select Top 3
        top_3, diversity_warning = self._select_diverse(top_10)

        # Step 8: Assign strategy labels
        self._assign_strategy_labels(top_3)

        # Step 9: Collect eliminated POIs with reasons
        eliminated = self._collect_eliminated(
            candidates, constraint_results, scored, top_3,
        )

        return top_3, diversity_warning, eliminated

    def _generate_candidates(
        self,
        pool: dict[str, list[UnifiedPOI]],
        recovery_sequence: tuple[str, ...] | None = None,
    ) -> list[list[UnifiedPOI]]:
        """Generate candidate routes from the POI pool.

        Takes the cartesian product of stop_type groups, truncated to _MAX_CANDIDATES.
        Each route has 3-5 stops.
        """
        stop_types = list(pool.keys())
        if not stop_types:
            return []

        # If we have a recovery sequence, use it to order stop types
        if recovery_sequence:
            ordered = [st for st in recovery_sequence if st in pool]
            # Add any pool stop types not in sequence
            for st in stop_types:
                if st not in ordered:
                    ordered.append(st)
            stop_types = ordered

        # Take top candidates per stop type (limit to 5 each for manageable cartesian)
        groups = []
        for st in stop_types:
            group = pool[st][:5]
            if group:
                groups.append(group)

        if len(groups) < 2:
            # Not enough stop types for a route
            if groups:
                return [[poi] for poi in groups[0]]
            return []

        # Generate combinations: pick 1 from each of first 3-5 groups
        num_stops = min(len(groups), 5)
        selected_groups = groups[:num_stops]

        candidates: list[list[UnifiedPOI]] = []
        for combo in itertools.product(*selected_groups):
            route = list(combo)
            if len(route) >= 3:
                candidates.append(route)
            if len(candidates) >= _MAX_CANDIDATES:
                break

        # Also add 2-stop combos if 3-stop combos are scarce
        if len(candidates) < 10 and len(groups) >= 2:
            for combo in itertools.product(groups[0], groups[1]):
                candidates.append(list(combo))
                if len(candidates) >= _MAX_CANDIDATES:
                    break

        return candidates[:_MAX_CANDIDATES]

    def _compute_scores(
        self,
        stops: list[UnifiedPOI],
        graph_result: GraphQueryResult,
        recovery_goal: RecoveryGoal,
        preference_profile: dict[str, float] | None,
        constraint_result: ConstraintResult,
        road_times: dict[tuple[str, str], RoadNetworkTime] | None = None,
    ) -> dict[str, float]:
        """Compute 8-dimension scores for a route."""
        scores: dict[str, float] = {}

        # emotion_fit: 60% emotion-match + 40% recovery-goal affinity
        emotion_match = self._score_emotion_match(stops, graph_result)
        goal_affinity = self._score_goal_affinity(stops, recovery_goal)
        scores["emotion_fit"] = emotion_match * 0.6 + goal_affinity * 0.4

        # Record per-POI emotion fit contributions for explainability
        emotion_details = []
        for stop in stops:
            detail = {"poi_name": stop.name, "scene_id": stop.scene_id}
            if stop.emotion_features:
                detail["has_emotion_profile"] = True
                detail["profile_confidence"] = stop.emotion_features.confidence
            else:
                detail["has_emotion_profile"] = False
            emotion_details.append(detail)
        scores["_emotion_fit_details"] = emotion_details

        # preference_fit: based on user preference profile
        scores["preference_fit"] = self._score_preference(stops, preference_profile)

        # ugc_fit: average UGC match to constraints
        scores["ugc_fit"] = self._score_ugc(stops)

        # distance_cost: normalized walking distance (real road network when available)
        scores["distance_cost"] = self._score_distance(stops, constraint_result, road_times)

        # time_cost: normalized time (real road network when available)
        scores["time_cost"] = self._score_time(stops, constraint_result, road_times)

        # novelty: variety of scene types
        scores["novelty"] = self._score_novelty(stops)

        # crowd_risk: lower crowd/wait risk = higher score
        scores["crowd_risk"] = self._score_crowd_risk(stops)

        # recovery_value: emotional recovery value of the route
        scores["recovery_value"] = self._score_recovery_value(stops)

        return scores

    def _score_emotion_match(
        self, stops: list[UnifiedPOI], graph: GraphQueryResult
    ) -> float:
        """Score how well stops match the emotion graph's scene requirements.

        Uses POI emotion_features (from Emotion Space Map) when available,
        weighted 0.7 * emotion_scores_match + 0.3 * scene_affinity.
        Falls back to pure scene_affinity when no emotion profiles exist.
        """
        if not stops or not graph.scene_nodes:
            return 0.5

        scene_affinity_map = {n.scene_type: n.affinity for n in graph.scene_nodes}
        total = 0.0

        for stop in stops:
            scene_affinity = scene_affinity_map.get(stop.scene_id, 0.3)

            if stop.emotion_features and stop.emotion_features.emotion_scores:
                # Use Emotion Space Map data: match against graph's required emotions
                emotion_scores = stop.emotion_features.emotion_scores
                profile_confidence = stop.emotion_features.confidence

                # Compute emotion match: how well do this POI's emotion scores
                # align with what the graph says we need
                goal_relevant_emotions = self._get_goal_relevant_emotions(graph)
                if goal_relevant_emotions:
                    emotion_match = sum(
                        emotion_scores.get(dim, 0.5) * weight
                        for dim, weight in goal_relevant_emotions.items()
                    ) / sum(goal_relevant_emotions.values())
                else:
                    emotion_match = 0.5

                # Blend: 70% emotion_map + 30% scene_affinity, scaled by confidence
                blended = (
                    emotion_match * 0.7 + scene_affinity * 0.3
                ) * profile_confidence + scene_affinity * (1 - profile_confidence)
                total += blended
            else:
                total += scene_affinity

        return min(1.0, total / len(stops))

    def _get_goal_relevant_emotions(
        self, graph: GraphQueryResult
    ) -> dict[str, float]:
        """Get emotion dimensions relevant to the current recovery goal."""
        from app.services.route_planner.recovery_goal import RecoveryGoal

        goal = graph.primary_goal
        # Map recovery goals to relevant emotion dimensions and weights
        goal_emotion_map: dict[str, dict[str, float]] = {
            RecoveryGoal.RESTORE_ENERGY.value: {
                "quiet": 0.3, "recovery": 0.4, "energy": -0.2, "nature": 0.3,
            },
            RecoveryGoal.REDUCE_STIMULATION.value: {
                "quiet": 0.4, "recovery": 0.3, "energy": -0.3, "nature": 0.2,
            },
            RecoveryGoal.LIGHT_SOCIAL.value: {
                "social": 0.3, "recovery": 0.2, "quiet": 0.2, "novelty": 0.2,
            },
            RecoveryGoal.RELEASE_PRESSURE.value: {
                "recovery": 0.3, "nature": 0.3, "quiet": 0.2, "energy": -0.1,
            },
            RecoveryGoal.SEEK_NOVELTY.value: {
                "novelty": 0.4, "creative": 0.3, "social": 0.2, "energy": 0.1,
            },
        }
        return goal_emotion_map.get(goal.value, {})

    def _score_goal_affinity(
        self, stops: list[UnifiedPOI], goal: RecoveryGoal
    ) -> float:
        """Score how well stops align with the recovery goal."""
        if not stops:
            return 0.5

        total = 0.0
        for stop in stops:
            affinity = get_goal_scene_affinity(goal, stop.scene_id)
            total += affinity

        return min(1.0, total / len(stops))

    def _score_preference(
        self, stops: list[UnifiedPOI], profile: dict[str, float] | None
    ) -> float:
        """Score preference match using user's preference profile."""
        if not profile or not stops:
            return 0.5

        total = 0.0
        for stop in stops:
            # Match stop's scene_id against preference profile
            pref = profile.get(stop.scene_id, 0.5)
            total += pref

        return min(1.0, total / len(stops))

    def _score_ugc(self, stops: list[UnifiedPOI]) -> float:
        """Score UGC quality of the route."""
        if not stops:
            return 0.5

        total = 0.0
        counted = 0
        for stop in stops:
            if stop.ugc_features:
                # Higher recovery_value and lower wait_risk = better
                score = (
                    stop.ugc_features.recovery_value * 0.5
                    + (1 - stop.ugc_features.wait_risk) * 0.3
                    + stop.ugc_features.quiet_score * 0.2
                )
                total += score
                counted += 1

        if counted == 0:
            return 0.5

        return min(1.0, total / counted)

    def _score_distance(
        self, stops: list[UnifiedPOI], cr: ConstraintResult,
        road_times: dict[tuple[str, str], RoadNetworkTime] | None = None,
    ) -> float:
        """Score distance cost (lower distance = higher score).

        Uses real road network distance when available, falls back to
        constraint solver's walk dimension score.
        """
        if road_times and len(stops) >= 2:
            total_dist_m = 0
            for i in range(len(stops) - 1):
                pair_key = (stops[i].id, stops[i + 1].id)
                rnt = road_times.get(pair_key)
                if rnt:
                    total_dist_m += rnt.distance_m
                else:
                    total_dist_m += _haversine_dist_m(
                        stops[i].lat, stops[i].lng,
                        stops[i + 1].lat, stops[i + 1].lng,
                    )
            max_walk_m = 5000  # normalize against 5km
            return max(0.0, 1.0 - total_dist_m / max_walk_m)
        walk_score = cr.dimension_scores.get("walk", 70.0)
        return walk_score / 100.0

    def _score_time(
        self, stops: list[UnifiedPOI], cr: ConstraintResult,
        road_times: dict[tuple[str, str], RoadNetworkTime] | None = None,
    ) -> float:
        """Score time cost (lower time = higher score).

        Uses real road network time when available, falls back to
        constraint solver's time dimension score.
        """
        if road_times and len(stops) >= 2:
            total_time_s = 0
            for i in range(len(stops) - 1):
                pair_key = (stops[i].id, stops[i + 1].id)
                rnt = road_times.get(pair_key)
                if rnt:
                    total_time_s += rnt.duration_s
                else:
                    dist_m = _haversine_dist_m(
                        stops[i].lat, stops[i].lng,
                        stops[i + 1].lat, stops[i + 1].lng,
                    )
                    total_time_s += int(dist_m / _HAVERSINE_SPEED_MPS)
            max_time_s = 7200  # normalize against 2 hours
            return max(0.0, 1.0 - total_time_s / max_time_s)
        time_score = cr.dimension_scores.get("time", 70.0)
        return time_score / 100.0

    def _score_novelty(self, stops: list[UnifiedPOI]) -> float:
        """Score novelty based on scene type diversity."""
        if not stops:
            return 0.5

        scene_types = set(stop.scene_id for stop in stops if stop.scene_id)
        diversity = len(scene_types) / len(stops)
        return min(1.0, diversity)

    def _score_crowd_risk(self, stops: list[UnifiedPOI]) -> float:
        """Score crowd comfort — lower crowd/wait risk = higher score.

        Uses UGC crowd_score and wait_risk when available.
        crowd_risk dimension is inverted: high value = low crowd = good.
        """
        if not stops:
            return 0.5

        total = 0.0
        counted = 0
        for stop in stops:
            if stop.ugc_features:
                # Invert crowd_score and wait_risk: lower is better
                comfort = (
                    (1 - stop.ugc_features.crowd_score) * 0.6
                    + (1 - stop.ugc_features.wait_risk) * 0.4
                )
                total += comfort
                counted += 1

        if counted == 0:
            return 0.5

        return min(1.0, total / counted)

    def _score_recovery_value(self, stops: list[UnifiedPOI]) -> float:
        """Score emotional recovery value of the route.

        Uses UGC recovery_value and EmotionProfile recovery_scores when available.
        """
        if not stops:
            return 0.5

        total = 0.0
        counted = 0
        for stop in stops:
            ugc_val = None
            emotion_val = None

            if stop.ugc_features:
                ugc_val = stop.ugc_features.recovery_value

            if stop.emotion_features and stop.emotion_features.recovery_scores:
                # Average recovery scores across all recovery dimensions
                rec_scores = stop.emotion_features.recovery_scores
                if rec_scores:
                    emotion_val = sum(rec_scores.values()) / len(rec_scores)

            # Blend UGC and emotion recovery when both available
            if ugc_val is not None and emotion_val is not None:
                total += ugc_val * 0.4 + emotion_val * 0.6
                counted += 1
            elif ugc_val is not None:
                total += ugc_val
                counted += 1
            elif emotion_val is not None:
                total += emotion_val
                counted += 1

        if counted == 0:
            return 0.5

        return min(1.0, total / counted)

    def _weighted_score(self, dimensions: dict[str, float], weights: dict[str, float] | None = None) -> float:
        """Compute weighted final score."""
        w = weights or _OPTIMIZER_WEIGHTS
        total = 0.0
        for dim, weight in w.items():
            total += dimensions.get(dim, 0.5) * weight
        return round(total, 4)

    def _build_narrative(
        self, route: ScoredRoute, goal: RecoveryGoal
    ) -> str:
        """Build recovery narrative for a route."""
        try:
            return get_route_narrative(goal, route.stops)
        except Exception:
            return ""

    def _enrich_prediction_context(
        self,
        base_context: "PredictionContext",
        stops: list[UnifiedPOI],
        route: ScoredRoute,
    ) -> "PredictionContext":
        """Enrich prediction context with route-specific data."""
        from app.services.action_intelligence.models import PredictionContext

        scene_types = [s.scene_id for s in stops if s.scene_id]
        return PredictionContext(
            emotion=base_context.emotion,
            goal=base_context.goal,
            scene=base_context.scene,
            route_features={
                "scene_types": scene_types,
                "stop_count": len(stops),
                "quality_score": route.quality_score,
            },
            user_preferences=base_context.user_preferences,
            historical_behavior=base_context.historical_behavior,
            time_of_day=base_context.time_of_day,
            weather=base_context.weather,
            stop_count=len(stops),
            emotion_scene_match=route.dimension_scores.get("emotion_fit", 0.5),
        )

    def _collect_eliminated(
        self,
        candidates: list[list[UnifiedPOI]],
        constraint_results: list[ConstraintResult],
        all_scored: list[ScoredRoute],
        selected: list[ScoredRoute],
    ) -> list[EliminatedPOI]:
        """Collect POIs from eliminated candidates with human-readable reasons.

        Sources:
        1. Constraint violations from invalid candidates
        2. Low-scored candidates not in top-3
        """
        selected_ids = set()
        for route in selected:
            for stop in route.stops:
                selected_ids.add(stop.id)

        seen: dict[str, EliminatedPOI] = {}

        _VIOLATION_CATEGORY = {
            "time_exceeded": EliminatedReasonCategory.TIME_EXCEED,
            "walk_exceeded": EliminatedReasonCategory.DISTANCE_EXCEED,
            "queue_risk_high": EliminatedReasonCategory.QUEUE_RISK,
            "budget_exceeded": EliminatedReasonCategory.BUDGET_EXCEED,
        }

        _VIOLATION_REASON = {
            "time_exceeded": "超出时间预算，无法在计划时间内完成",
            "walk_exceeded": "距离较远，步行超出舒适范围",
            "queue_risk_high": "排队风险较高，预计等待时间较长",
            "budget_exceeded": "消费水平偏高，可能超出预算",
        }

        # Source 1: Constraint violations
        for stops, cr in zip(candidates, constraint_results):
            if cr.is_valid or not cr.violations:
                continue
            for poi in stops:
                if poi.id in selected_ids or str(poi.id) in seen:
                    continue
                violation = cr.violations[0]  # Use primary violation
                category = _VIOLATION_CATEGORY.get(
                    violation, EliminatedReasonCategory.LOW_SCORE,
                )
                reason = _VIOLATION_REASON.get(
                    violation, "未满足出行条件约束",
                )
                seen[str(poi.id)] = EliminatedPOI(
                    place_id=str(poi.id),
                    place_name=poi.name,
                    reason=reason,
                    reason_category=category,
                )

        # Source 2: Low-scored candidates (ranked 4-10, not selected)
        for route in all_scored:
            if route in selected:
                continue
            for poi in route.stops:
                if poi.id in selected_ids or str(poi.id) in seen:
                    continue
                seen[str(poi.id)] = EliminatedPOI(
                    place_id=str(poi.id),
                    place_name=poi.name,
                    reason="综合评分未进入推荐名单，但仍有独特亮点",
                    reason_category=EliminatedReasonCategory.LOW_SCORE,
                )

        # Return top 5 by category priority
        priority = [
            EliminatedReasonCategory.TIME_EXCEED,
            EliminatedReasonCategory.DISTANCE_EXCEED,
            EliminatedReasonCategory.QUEUE_RISK,
            EliminatedReasonCategory.BUDGET_EXCEED,
            EliminatedReasonCategory.LOW_SCORE,
        ]
        result = sorted(
            seen.values(),
            key=lambda p: priority.index(p.reason_category)
            if p.reason_category in priority else 99,
        )
        return result[:5]

    def _select_diverse(
        self, routes: list[ScoredRoute]
    ) -> tuple[list[ScoredRoute], bool]:
        """Select Top 3 ensuring diversity: at least 2 different first stop types."""
        if len(routes) <= _TOP_K_FINAL:
            return routes, False

        selected: list[ScoredRoute] = []
        first_stop_types: set[str] = set()

        # First pass: pick best overall
        selected.append(routes[0])
        if routes[0].stops:
            first_stop_types.add(routes[0].stops[0].scene_id)

        # Second pass: pick best with different first stop type
        for route in routes[1:]:
            if route.stops and route.stops[0].scene_id not in first_stop_types:
                selected.append(route)
                first_stop_types.add(route.stops[0].scene_id)
                break

        # Third pass: fill remaining slot with best available
        for route in routes[1:]:
            if route not in selected:
                selected.append(route)
                break

        selected = selected[:_TOP_K_FINAL]

        # Check diversity
        first_types = set()
        for r in selected:
            if r.stops:
                first_types.add(r.stops[0].scene_id)

        diversity_warning = len(first_types) < 2 and len(selected) >= 2

        return selected, diversity_warning

    def _assign_strategy_labels(self, routes: list[ScoredRoute]) -> None:
        """Assign strategy labels and re-score with strategy-specific weights."""
        strategy_names = list(STRATEGY_WEIGHTS.keys())

        for i, route in enumerate(routes):
            strategy = strategy_names[min(i, len(strategy_names) - 1)]
            route.strategy_label = strategy

            # Re-score with strategy-specific weights for differentiation
            strategy_w = STRATEGY_WEIGHTS.get(strategy, _OPTIMIZER_WEIGHTS)
            route.quality_score = self._weighted_score(route.dimension_scores, strategy_w)
            route.final_score = (
                route.quality_score * 0.6 + route.departure_probability * 0.4
            )


def get_route_narrative(goal: RecoveryGoal, stops: list[UnifiedPOI]) -> str:
    """Get recovery narrative for a route using template system."""
    from app.services.route_planner.recovery_narratives import (
        _ROUTE_INTRO_TEMPLATES,
        _STEP_TEMPLATES,
        get_step_description,
    )

    # Get goal intro
    intro = _ROUTE_INTRO_TEMPLATES.get(goal.value, "为你规划了一条路线")

    # Build step descriptions
    steps = []
    for i, stop in enumerate(stops):
        # Use scene_id as stop_type for template lookup
        description = get_step_description(goal, stop.scene_id)
        steps.append(f"第{i + 1}步：{description}")

    return f"{intro}\n" + "\n".join(steps)
