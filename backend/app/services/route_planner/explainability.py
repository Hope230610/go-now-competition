"""Delivery explainability helpers for route responses."""

from __future__ import annotations

from app.schemas.route import ConstraintSet, RoutePlan, TradeoffResult


_DIM_LABELS = {
    "emotion_fit": "情绪匹配度较高",
    "distance_cost": "步行负担较轻",
    "time_cost": "时间安排比较稳",
    "crowd_risk": "拥挤和排队风险较低",
    "preference_match": "贴合你的出行偏好",
    "novelty": "有一定新鲜感",
    "recovery_value": "有清晰的恢复推进感",
    "history_affinity": "符合已有偏好信号",
}


def enrich_route_explainability(
    route: RoutePlan,
    constraints: ConstraintSet,
    *,
    source: str,
    degraded: bool,
) -> RoutePlan:
    """Populate delivery-facing explanation fields on a route."""

    route.why_this_route = build_why_this_route(route)
    route.constraint_satisfaction = build_constraint_satisfaction(route, constraints)
    route.tradeoffs = build_tradeoffs(route)
    route.source = source
    route.degraded = degraded
    return route


def build_why_this_route(route: RoutePlan) -> list[str]:
    reasons: list[str] = []
    summary = route.route_score.explanation.overall_summary if route.route_score else ""
    if summary:
        reasons.append(summary)

    breakdown = route.route_score.breakdown if route.route_score else None
    if breakdown:
        dims = breakdown.model_dump()
        ranked = sorted(dims.items(), key=lambda item: item[1], reverse=True)
        for dim, score in ranked:
            if dim in _DIM_LABELS and score >= 0.6:
                reasons.append(_DIM_LABELS[dim])
            if len(reasons) >= 3:
                break

    if route.stops:
        stop_names = " → ".join(stop.place_name for stop in route.stops[:3])
        reasons.append(f"路线顺序可直接执行：{stop_names}")

    return reasons[:4]


def build_constraint_satisfaction(
    route: RoutePlan,
    constraints: ConstraintSet,
) -> dict[str, dict]:
    avg_crowd = (
        sum(stop.crowd_risk for stop in route.stops) / len(route.stops)
        if route.stops else 0.5
    )
    queue_threshold = {
        "none": 0.15,
        "low": 0.35,
        "moderate": 0.65,
        "high": 1.0,
    }.get(constraints.queue_tolerance.value, 0.65)

    time_score = _ratio_score(route.estimated_total_minutes, constraints.time_budget_minutes)
    walk_score = _ratio_score(route.total_distance_meters, constraints.max_walking_distance_meters)
    queue_score = max(0.0, min(1.0, 1.0 - avg_crowd))

    return {
        "time": {
            "satisfied": route.estimated_total_minutes <= constraints.time_budget_minutes,
            "actual_minutes": route.estimated_total_minutes,
            "budget_minutes": constraints.time_budget_minutes,
            "score": round(time_score, 3),
        },
        "walking": {
            "satisfied": route.total_distance_meters <= constraints.max_walking_distance_meters,
            "actual_meters": route.total_distance_meters,
            "budget_meters": constraints.max_walking_distance_meters,
            "score": round(walk_score, 3),
        },
        "queue": {
            "satisfied": avg_crowd <= queue_threshold,
            "average_risk": round(avg_crowd, 3),
            "tolerance": constraints.queue_tolerance.value,
            "score": round(queue_score, 3),
        },
        "budget": {
            "satisfied": True,
            "level": constraints.budget_level,
            "score": 0.7,
        },
    }


def build_tradeoffs(route: RoutePlan) -> list[dict]:
    if route.tradeoff:
        return [_tradeoff_to_dict(route.tradeoff)]

    breakdown = route.route_score.breakdown if route.route_score else None
    if not breakdown:
        return []

    dims = {
        key: value for key, value in breakdown.model_dump().items()
        if key in _DIM_LABELS
    }
    best_dim, best_score = max(dims.items(), key=lambda item: item[1])
    worst_dim, worst_score = min(dims.items(), key=lambda item: item[1])

    return [
        {
            "gain": _DIM_LABELS.get(best_dim, best_dim),
            "sacrifice": _DIM_LABELS.get(worst_dim, worst_dim),
            "explanation": (
                f"这条路线优势在于{_DIM_LABELS.get(best_dim, best_dim)}，"
                f"相对牺牲的是{_DIM_LABELS.get(worst_dim, worst_dim)}"
            ),
            "scores": {
                best_dim: round(best_score, 3),
                worst_dim: round(worst_score, 3),
            },
        }
    ]


def enrich_routes(
    routes: list[RoutePlan],
    constraints: ConstraintSet,
    *,
    source: str,
    degraded: bool,
) -> list[RoutePlan]:
    return [
        enrich_route_explainability(route, constraints, source=source, degraded=degraded)
        for route in routes
    ]


def _ratio_score(actual: int, budget: int) -> float:
    if budget <= 0:
        return 0.5
    return max(0.0, min(1.0, 1.0 - max(0.0, actual - budget) / budget))


def _tradeoff_to_dict(tradeoff: TradeoffResult) -> dict:
    data = tradeoff.model_dump()
    return {
        "gain": data.get("gains", []),
        "sacrifice": data.get("sacrifices", []),
        "explanation": data.get("explanation", ""),
        "route_label": data.get("route_label", ""),
    }

