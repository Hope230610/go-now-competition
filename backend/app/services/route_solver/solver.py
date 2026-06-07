"""ConstraintSolver — multi-dimensional constraint evaluation for routes."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from app.schemas.route import ConstraintSet, QueueTolerance
from app.services.poi_universe.models import UnifiedPOI


@dataclass
class ConstraintResult:
    """Result of evaluating a route against constraints."""

    is_valid: bool
    total_score: float  # 0-100
    dimension_scores: dict[str, float] = field(default_factory=dict)
    violations: list[str] = field(default_factory=list)
    relaxed_constraints: list[str] = field(default_factory=list)


_BUDGET_MAP = {"low": 1, "medium": 2, "high": 3}
_BUDGET_REVERSE = {1: "low", 2: "medium", 3: "high"}


def _normalize_budget_level(budget_level: str) -> int:
    return _BUDGET_MAP.get(budget_level, 2)


def _denormalize_budget_level(level: int) -> str:
    return _BUDGET_REVERSE.get(max(1, min(3, level)), "medium")


# Relaxation priority: budget → queue → walk → time
_RELAX_ORDER = ["budget", "queue", "walk", "time"]
_RELAX_STEP = 0.20  # 20% per relaxation step


class ConstraintSolver:
    """Evaluate route feasibility and compute constraint satisfaction scores."""

    def evaluate(
        self,
        route_stops: list[UnifiedPOI],
        constraints: ConstraintSet,
    ) -> ConstraintResult:
        """Evaluate a single route against constraints.

        Returns ConstraintResult with per-dimension scores and violations.
        """
        violations: list[str] = []
        scores: dict[str, float] = {}

        # Time cost
        total_time = self._estimate_total_time(route_stops)
        time_budget = constraints.time_budget_minutes
        time_ratio = total_time / time_budget if time_budget > 0 else 1.0
        if time_ratio <= 1.0:
            scores["time"] = max(0, 100 * (1.0 - time_ratio * 0.3))
        else:
            scores["time"] = max(0, 100 * (1.0 - time_ratio))
            violations.append("time_exceeded")

        # Walk cost
        total_walk_m = self._estimate_total_walk(route_stops)
        walk_budget = constraints.max_walking_distance_meters
        walk_ratio = total_walk_m / walk_budget if walk_budget > 0 else 1.0
        if walk_ratio <= 1.0:
            scores["walk"] = max(0, 100 * (1.0 - walk_ratio * 0.3))
        else:
            scores["walk"] = max(0, 100 * (1.0 - walk_ratio))
            violations.append("walk_exceeded")

        # Budget cost
        budget_score = self._evaluate_budget(route_stops, constraints.budget_level)
        scores["budget"] = budget_score
        if budget_score < 30:
            violations.append("budget_exceeded")

        # Queue cost
        queue_score = self._evaluate_queue(route_stops, constraints.queue_tolerance)
        scores["queue"] = queue_score
        if queue_score < 30:
            violations.append("queue_risk_high")

        total_score = sum(scores.values()) / len(scores) if scores else 0.0
        is_valid = len(violations) == 0

        return ConstraintResult(
            is_valid=is_valid,
            total_score=round(total_score, 1),
            dimension_scores=scores,
            violations=violations,
        )

    def evaluate_batch_with_relaxation(
        self,
        routes: list[list[UnifiedPOI]],
        constraints: ConstraintSet,
        min_valid: int = 3,
    ) -> list[ConstraintResult]:
        """Evaluate multiple routes, applying constraint relaxation if needed.

        Relaxation priority: budget → queue → walk → time.
        Each step relaxes by 20% of the original constraint.
        """
        results = [self.evaluate(route, constraints) for route in routes]
        valid_count = sum(1 for r in results if r.is_valid)

        if valid_count >= min_valid:
            return results

        # Progressive relaxation
        relaxed_constraints: list[str] = []
        current_constraints = ConstraintSet(
            time_budget_minutes=constraints.time_budget_minutes,
            max_walking_distance_meters=constraints.max_walking_distance_meters,
            queue_tolerance=constraints.queue_tolerance,
            food_preference=constraints.food_preference,
            pace=constraints.pace,
            budget_level=constraints.budget_level,
        )

        for dimension in _RELAX_ORDER:
            if valid_count >= min_valid:
                break

            # Apply relaxation
            if dimension == "budget":
                current_budget = _normalize_budget_level(current_constraints.budget_level)
                new_budget = _denormalize_budget_level(min(3, current_budget + 1))
                current_constraints = ConstraintSet(
                    time_budget_minutes=current_constraints.time_budget_minutes,
                    max_walking_distance_meters=current_constraints.max_walking_distance_meters,
                    queue_tolerance=current_constraints.queue_tolerance,
                    food_preference=current_constraints.food_preference,
                    pace=current_constraints.pace,
                    budget_level=new_budget,
                )
            elif dimension == "queue":
                current_constraints = ConstraintSet(
                    time_budget_minutes=current_constraints.time_budget_minutes,
                    max_walking_distance_meters=current_constraints.max_walking_distance_meters,
                    queue_tolerance=QueueTolerance.HIGH,
                    food_preference=current_constraints.food_preference,
                    pace=current_constraints.pace,
                    budget_level=current_constraints.budget_level,
                )
            elif dimension == "walk":
                new_walk = current_constraints.max_walking_distance_meters * (1 + _RELAX_STEP)
                current_constraints = ConstraintSet(
                    time_budget_minutes=current_constraints.time_budget_minutes,
                    max_walking_distance_meters=int(new_walk),
                    queue_tolerance=current_constraints.queue_tolerance,
                    food_preference=current_constraints.food_preference,
                    pace=current_constraints.pace,
                    budget_level=current_constraints.budget_level,
                )
            elif dimension == "time":
                new_time = current_constraints.time_budget_minutes * (1 + _RELAX_STEP)
                current_constraints = ConstraintSet(
                    time_budget_minutes=int(new_time),
                    max_walking_distance_meters=current_constraints.max_walking_distance_meters,
                    queue_tolerance=current_constraints.queue_tolerance,
                    food_preference=current_constraints.food_preference,
                    pace=current_constraints.pace,
                    budget_level=current_constraints.budget_level,
                )

            relaxed_constraints.append(dimension)
            results = [self.evaluate(route, current_constraints) for route in routes]
            valid_count = sum(1 for r in results if r.is_valid)

        # Mark relaxed constraints on results
        for r in results:
            r.relaxed_constraints = list(relaxed_constraints)

        return results

    def _estimate_total_time(self, stops: list[UnifiedPOI]) -> int:
        """Estimate total route time in minutes (dwell + walk between stops)."""
        if not stops:
            return 0

        total = 0
        for i, stop in enumerate(stops):
            # Dwell time: 30 min default per stop
            total += 30
            # Walk time to next stop
            if i < len(stops) - 1:
                next_stop = stops[i + 1]
                dist_m = self._haversine_m(stop.lat, stop.lng, next_stop.lat, next_stop.lng)
                walk_min = dist_m / 80.0  # ~80m/min walking speed
                total += int(walk_min)

        return total

    def _estimate_total_walk(self, stops: list[UnifiedPOI]) -> int:
        """Estimate total walking distance in meters."""
        if len(stops) < 2:
            return 0

        total = 0
        for i in range(len(stops) - 1):
            total += self._haversine_m(
                stops[i].lat, stops[i].lng,
                stops[i + 1].lat, stops[i + 1].lng,
            )
        return int(total)

    def _evaluate_budget(self, stops: list[UnifiedPOI], budget_level: str) -> float:
        """Evaluate budget fit. Returns 0-100 score."""
        price_map = {"$": 1, "$$": 2, "$$$": 3}
        total_cost_level = 0
        counted = 0

        for stop in stops:
            if stop.price_level:
                total_cost_level += price_map.get(stop.price_level, 2)
                counted += 1

        if counted == 0:
            return 70.0  # No price data, assume OK

        avg_cost = total_cost_level / counted
        budget = max(1, _normalize_budget_level(budget_level))

        if avg_cost <= budget:
            return 100.0 - (avg_cost / budget) * 10
        else:
            return max(0, 100.0 * (1.0 - (avg_cost - budget) / budget))

    def _evaluate_queue(self, stops: list[UnifiedPOI], tolerance: str) -> float:
        """Evaluate queue risk. Returns 0-100 score."""
        tolerance_map = {"none": 0.1, "low": 0.3, "moderate": 0.6, "high": 0.9}
        threshold = tolerance_map.get(tolerance, 0.6)

        total_risk = 0.0
        counted = 0

        for stop in stops:
            if stop.ugc_features:
                total_risk += stop.ugc_features.wait_risk
                counted += 1

        if counted == 0:
            return 70.0  # No UGC data, assume OK

        avg_risk = total_risk / counted

        if avg_risk <= threshold:
            return 100.0 - avg_risk * 30
        else:
            return max(0, 100.0 * (1.0 - (avg_risk - threshold) / (1.0 - threshold)))

    @staticmethod
    def _haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
        R = 6371000.0
        dlat = math.radians(lat2 - lat1)
        dlng = math.radians(lng2 - lng1)
        a = (math.sin(dlat / 2) ** 2 +
             math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
             math.sin(dlng / 2) ** 2)
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        return R * c
