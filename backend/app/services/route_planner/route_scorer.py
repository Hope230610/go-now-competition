"""RouteScorer — eight-dimension weighted route scoring.

Dimensions:
  1. Emotion Fit       (0.20) — how well stops match the recovery arc
  2. Distance Cost     (0.10) — penalizes routes exceeding walking budget
  3. Time Cost         (0.10) — penalizes routes far from time budget
  4. Crowd Risk        (0.10) — penalizes crowded stops
  5. Preference Match  (0.10) — food, pace, queue tolerance
  6. Novelty           (0.10) — never-visited places
  7. Recovery Fit      (0.15) — emotional progression quality + goal affinity
  8. History Affinity  (0.15) — preference history match (place_type frequency)

Adjustment API shifts weights without rewriting the algorithm.
Recovery-first preset promotes Recovery Fit to 0.30.
"""

from __future__ import annotations

from dataclasses import dataclass

import structlog

from app.schemas.route import (
    AdjustmentType,
    ConstraintSet,
    EmotionNeedResult,
    RouteExplanation,
    RoutePlan,
    RouteScore,
    RouteScoreBreakdown,
)
from app.services.route_planner.recovery_goal import (
    RecoveryGoal,
    get_goal_scene_affinity,
    resolve_goal_from_emotion,
)
from app.services.route_planner.scene_profile import (
    get_scene_profile,
    score_scene_goal_affinity,
)

logger = structlog.get_logger(__name__)


@dataclass
class ScoringWeights:
    """Tunable dimension weights. Must sum to 1.0."""

    emotion_fit: float = 0.20
    distance_cost: float = 0.10
    time_cost: float = 0.10
    crowd_risk: float = 0.10
    preference_match: float = 0.10
    novelty: float = 0.10
    recovery_value: float = 0.15
    history_affinity: float = 0.15

    def as_dict(self) -> dict[str, float]:
        return {
            "emotion_fit": self.emotion_fit,
            "distance_cost": self.distance_cost,
            "time_cost": self.time_cost,
            "crowd_risk": self.crowd_risk,
            "preference_match": self.preference_match,
            "novelty": self.novelty,
            "recovery_value": self.recovery_value,
            "history_affinity": self.history_affinity,
        }


# Recovery-first preset — Recovery Fit dominates
RECOVERY_FIRST_WEIGHTS = ScoringWeights(
    emotion_fit=0.15,
    distance_cost=0.08,
    time_cost=0.08,
    crowd_risk=0.08,
    preference_match=0.08,
    novelty=0.08,
    recovery_value=0.30,
    history_affinity=0.15,
)


# Adjustment presets — only shift weights, don't add new dimensions
ADJUSTMENT_PRESETS: dict[str, dict[str, float]] = {
    "less_walking": {
        "emotion_fit": 0.10, "distance_cost": 0.30, "time_cost": 0.08,
        "crowd_risk": 0.08, "preference_match": 0.08, "novelty": 0.08, "recovery_value": 0.13, "history_affinity": 0.15,
    },
    "less_queuing": {
        "emotion_fit": 0.10, "distance_cost": 0.08, "time_cost": 0.08,
        "crowd_risk": 0.30, "preference_match": 0.08, "novelty": 0.08, "recovery_value": 0.13, "history_affinity": 0.15,
    },
    "time_priority": {
        "emotion_fit": 0.10, "distance_cost": 0.08, "time_cost": 0.30,
        "crowd_risk": 0.08, "preference_match": 0.08, "novelty": 0.08, "recovery_value": 0.13, "history_affinity": 0.15,
    },
    "food_priority": {
        "emotion_fit": 0.08, "distance_cost": 0.08, "time_cost": 0.08,
        "crowd_risk": 0.05, "preference_match": 0.35, "novelty": 0.08, "recovery_value": 0.13, "history_affinity": 0.15,
    },
    "relaxation_priority": {
        "emotion_fit": 0.25, "distance_cost": 0.10, "time_cost": 0.08,
        "crowd_risk": 0.08, "preference_match": 0.08, "novelty": 0.05, "recovery_value": 0.21, "history_affinity": 0.15,
    },
}


class RouteScorer:
    """Score route plans across seven dimensions."""

    def __init__(self, weights: ScoringWeights | None = None):
        self.weights = weights or ScoringWeights()

    def score_route(
        self,
        route: RoutePlan,
        need_result: EmotionNeedResult,
        constraints: ConstraintSet,
        visited_place_ids: set[int] | None = None,
        preference_profile: dict[str, float] | None = None,
    ) -> RoutePlan:
        """Score a route and return a new RoutePlan with updated score."""
        w = self.weights

        ef = self._score_emotion_fit(route, need_result)
        dc = self._score_distance_cost(route, constraints)
        tc = self._score_time_cost(route, constraints)
        cr = self._score_crowd_risk(route)
        pm = self._score_preference_match(route, constraints)
        nv = self._score_novelty(route, visited_place_ids or set())
        rv = self._score_recovery_value(route, need_result)
        ha = self._score_history_affinity(route, preference_profile)

        breakdown = RouteScoreBreakdown(
            emotion_fit=round(ef, 3),
            distance_cost=round(dc, 3),
            time_cost=round(tc, 3),
            crowd_risk=round(cr, 3),
            preference_match=round(pm, 3),
            novelty=round(nv, 3),
            recovery_value=round(rv, 3),
            history_affinity=round(ha, 3),
        )

        final = (
            ef * w.emotion_fit
            + dc * w.distance_cost
            + tc * w.time_cost
            + cr * w.crowd_risk
            + pm * w.preference_match
            + nv * w.novelty
            + rv * w.recovery_value
            + ha * w.history_affinity
        )

        explanation = self._generate_explanation(
            breakdown, w, need_result, constraints
        )

        route.route_score = RouteScore(
            final_score=round(final, 3),
            breakdown=breakdown,
            explanation=explanation,
        )
        route.risk_notes = self._generate_risk_notes(route, constraints)

        return route

    def score_routes(
        self,
        routes: list[RoutePlan],
        need_result: EmotionNeedResult,
        constraints: ConstraintSet,
        visited_place_ids: set[int] | None = None,
        preference_profile: dict[str, float] | None = None,
    ) -> list[RoutePlan]:
        """Score all routes and sort by final_score descending."""
        scored = [
            self.score_route(r, need_result, constraints, visited_place_ids, preference_profile)
            for r in routes
        ]
        scored.sort(key=lambda r: r.route_score.final_score, reverse=True)
        return scored

    def apply_adjustment(
        self,
        adjustment_type: AdjustmentType,
    ) -> None:
        """Adjust scoring weights for re-ranking."""
        preset = ADJUSTMENT_PRESETS.get(adjustment_type.value)
        if preset:
            self.weights = ScoringWeights(**preset)

    # ------------------------------------------------------------------
    # Dimension scorers
    # ------------------------------------------------------------------

    def _score_emotion_fit(
        self, route: RoutePlan, need_result: EmotionNeedResult
    ) -> float:
        """Score how well stops match the recovery arc.

        Earlier stops weighted higher for the primary emotion need,
        later stops weighted higher for the recovery target.
        """
        sequence = need_result.recovery_sequence
        if not route.stops or not sequence:
            return 0.5

        total = 0.0
        for i, stop in enumerate(route.stops):
            # Position weight: first stop matters most for primary need
            position_weight = 1.0 - (i / max(len(route.stops), 1)) * 0.3
            # Stop type match to sequence
            seq_match = 1.0 if i < len(sequence) and stop.stop_type == sequence[i] else 0.5
            total += seq_match * position_weight

        return min(1.0, total / len(route.stops))

    def _score_distance_cost(
        self, route: RoutePlan, constraints: ConstraintSet
    ) -> float:
        """Score distance efficiency. 1.0 = well within budget."""
        if constraints.max_walking_distance_meters <= 0:
            return 0.5
        ratio = route.total_distance_meters / constraints.max_walking_distance_meters
        return max(0.0, 1.0 - min(ratio, 1.0))

    def _score_time_cost(
        self, route: RoutePlan, constraints: ConstraintSet
    ) -> float:
        """Score time fit. 1.0 = perfectly matches budget."""
        if constraints.time_budget_minutes <= 0:
            return 0.5
        deviation = abs(route.estimated_total_minutes - constraints.time_budget_minutes)
        ratio = deviation / constraints.time_budget_minutes
        return max(0.0, 1.0 - ratio)

    def _score_crowd_risk(self, route: RoutePlan) -> float:
        """Score crowd safety. 1.0 = all stops uncrowded."""
        if not route.stops:
            return 0.5
        avg_risk = sum(s.crowd_risk for s in route.stops) / len(route.stops)
        return max(0.0, 1.0 - avg_risk)

    def _score_preference_match(
        self, route: RoutePlan, constraints: ConstraintSet
    ) -> float:
        """Score how well route matches user preferences."""
        scores = []

        # Queue tolerance → crowd risk alignment
        if constraints.queue_tolerance.value == "none":
            avg_risk = (
                sum(s.crowd_risk for s in route.stops) / len(route.stops)
                if route.stops else 0.5
            )
            scores.append(max(0.0, 1.0 - avg_risk * 2))
        elif constraints.queue_tolerance.value == "low":
            avg_risk = (
                sum(s.crowd_risk for s in route.stops) / len(route.stops)
                if route.stops else 0.5
            )
            scores.append(max(0.0, 1.0 - avg_risk))
        else:
            scores.append(0.7)

        # Food preference → check for food-related stops
        food_stops = sum(
            1 for s in route.stops
            if s.stop_type in ("pleasure", "comfort", "enjoy")
        )
        food_ratio = food_stops / max(len(route.stops), 1)
        if constraints.food_preference.value == "premium":
            scores.append(min(1.0, food_ratio * 2))
        elif constraints.food_preference.value == "good":
            scores.append(min(1.0, food_ratio * 1.5 + 0.3))
        else:
            scores.append(0.7)

        return sum(scores) / len(scores) if scores else 0.5

    def _score_novelty(
        self, route: RoutePlan, visited_place_ids: set[int]
    ) -> float:
        """Score novelty. 1.0 = all new places."""
        if not route.stops:
            return 0.5
        if not visited_place_ids:
            return 0.5  # cold start
        new_count = sum(
            1 for s in route.stops if s.place_id not in visited_place_ids
        )
        return new_count / len(route.stops)

    def _score_recovery_value(
        self, route: RoutePlan, need_result: EmotionNeedResult
    ) -> float:
        """Score emotional progression quality (Recovery Fit).

        Combines:
        - Sequence alignment (40%): how well stop types match the recovery arc
        - SceneProfile-to-goal affinity (60%): how well each stop's scene
          profile supports the RecoveryGoal
        """
        if len(route.stops) < 2:
            return 0.3

        # Sequence alignment (40%)
        sequence = need_result.recovery_sequence
        alignment = 0.0
        for i, stop in enumerate(route.stops):
            if i < len(sequence) and stop.stop_type == sequence[i]:
                alignment += 1.0
        alignment = alignment / max(len(route.stops), 1)

        # SceneProfile-to-goal affinity (60%)
        recovery_goal = resolve_goal_from_emotion(need_result.emotion)
        affinity_total = 0.0
        for stop in route.stops:
            # Try scene_id first, then stop_type
            profile = get_scene_profile(stop.scene_id or stop.stop_type)
            affinity = score_scene_goal_affinity(profile, recovery_goal)
            affinity_total += affinity
        avg_affinity = affinity_total / max(len(route.stops), 1)

        return round(min(1.0, alignment * 0.4 + avg_affinity * 0.6), 3)

    def _score_history_affinity(
        self,
        route: RoutePlan,
        preference_profile: dict[str, float] | None,
    ) -> float:
        """Score preference history match.

        preference_profile maps place_type → weight (0-1).
        Each stop's place_type is looked up; average weight is the score.
        Returns 0.5 (neutral) when no profile is available.
        """
        if not preference_profile or not route.stops:
            return 0.5

        total = 0.0
        matched = 0
        for stop in route.stops:
            weight = preference_profile.get(stop.stop_type)
            if weight is not None:
                total += weight
                matched += 1
            else:
                total += 0.5

        score = total / len(route.stops)

        logger.info(
            "history_affinity.scored",
            route_id=route.route_id,
            score=round(score, 3),
            stops_matched=f"{matched}/{len(route.stops)}",
            profile_keys=list(preference_profile.keys())[:5],
        )

        return round(min(1.0, max(0.0, score)), 3)

    # ------------------------------------------------------------------
    # Explanation & risk
    # ------------------------------------------------------------------

    def _generate_explanation(
        self,
        breakdown: RouteScoreBreakdown,
        weights: ScoringWeights,
        need_result: EmotionNeedResult,
        constraints: ConstraintSet,
    ) -> RouteExplanation:
        """Generate human-readable explanation for the route score."""
        dims = {
            "emotion_fit": breakdown.emotion_fit,
            "distance_cost": breakdown.distance_cost,
            "time_cost": breakdown.time_cost,
            "crowd_risk": breakdown.crowd_risk,
            "preference_match": breakdown.preference_match,
            "novelty": breakdown.novelty,
            "recovery_value": breakdown.recovery_value,
            "history_affinity": breakdown.history_affinity,
        }

        dim_explanations: dict[str, str] = {}
        strongest = max(dims, key=dims.get.__wrapped__ if hasattr(dims.get, '__wrapped__') else lambda k: dims[k])  # type: ignore[arg-type]
        weakest = min(dims, key=lambda k: dims[k])

        explanation_map = {
            "emotion_fit": "路线节奏与你的情绪状态很匹配",
            "distance_cost": "步行距离在舒适范围内",
            "time_cost": "时间安排合理",
            "crowd_risk": "沿途不太拥挤",
            "preference_match": "符合你的偏好",
            "novelty": "有不少新去处可以探索",
            "recovery_value": "路线有清晰的情绪恢复推进感",
            "history_affinity": "路线匹配你的出行偏好",
        }
        for dim, score in dims.items():
            if score >= 0.7:
                dim_explanations[dim] = explanation_map.get(dim, "")

        # Overall summary — recovery-focused language
        style_summaries = {
            "low_pressure": "从安静休息开始，慢慢恢复精力",
            "ultra_low_pressure": "极致放松路线，适合现在的你",
            "gentle_release": "帮助释放压力的路径",
            "calming": "让心情平静下来的路径",
            "explorative": "充满新鲜感的探索路径",
            "gentle_comfort": "温暖治愈的路径",
            "social_light": "轻松愉快的路径",
            "celebratory": "享受当下的路径",
            "active": "充满活力的路径",
            "slow_enjoyment": "慢慢品味的路径",
            "balanced": "为你平衡安排的路径",
        }
        summary = style_summaries.get(
            need_result.route_style, "为你精心搭配的路线"
        )

        # Tradeoff notes
        tradeoffs = []
        if dims[weakest] < 0.5:
            tradeoff_map = {
                "emotion_fit": "情绪匹配度可以更高",
                "distance_cost": "需要多走一些路",
                "time_cost": "时间利用不太理想",
                "crowd_risk": "部分地点可能人较多",
                "preference_match": "部分偏好未完全满足",
                "novelty": "去过的地点较多",
                "recovery_value": "恢复推进感不够明显",
                "history_affinity": "与你的出行偏好不太匹配",
            }
            tradeoffs.append(tradeoff_map.get(weakest, ""))

        return RouteExplanation(
            overall_summary=summary,
            dimension_explanations=dim_explanations,
            tradeoff_notes=[t for t in tradeoffs if t],
        )

    def _generate_risk_notes(
        self, route: RoutePlan, constraints: ConstraintSet
    ) -> list[str]:
        """Generate risk warnings for the route."""
        notes = []

        for stop in route.stops:
            if stop.crowd_risk >= 0.7:
                notes.append(f"{stop.place_name}周末下午可能较拥挤")

        if route.total_distance_meters > constraints.max_walking_distance_meters * 0.9:
            notes.append("步行距离接近预算上限")

        if route.estimated_total_minutes > constraints.time_budget_minutes * 0.9:
            notes.append("时间安排较紧凑")

        return notes
