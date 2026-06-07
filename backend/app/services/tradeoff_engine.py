from __future__ import annotations

import logging
from collections import OrderedDict

from app.schemas.route import TradeoffTag, TradeoffResult
from app.services.route_optimizer.optimizer import ScoredRoute

logger = logging.getLogger(__name__)

_GAIN_THRESHOLD = 0.15
_SACRIFICE_THRESHOLD = 0.15
_MIN_DIFF_THRESHOLD = 0.10

_ALL_DIMENSIONS = [
    "emotion_fit", "preference_fit", "ugc_fit",
    "distance_cost", "time_cost", "novelty",
    "crowd_risk", "recovery_value",
]

_COST_DIMENSIONS = {"distance_cost", "time_cost"}

DIMENSION_LABELS: dict[str, dict[str, str]] = {
    "emotion_fit":     {"gain": "情绪契合度高",    "sacrifice": "情绪匹配稍弱"},
    "preference_fit":  {"gain": "符合你的喜好",    "sacrifice": "偏好匹配一般"},
    "ugc_fit":         {"gain": "口碑评价好·体验佳", "sacrifice": "口碑评价一般"},
    "distance_cost":   {"gain": "路程近·步行轻松",  "sacrifice": "需要多走一些路"},
    "time_cost":       {"gain": "用时最短·效率高",  "sacrifice": "需要多花些时间"},
    "novelty":         {"gain": "体验丰富·类型多样", "sacrifice": "类型偏单一"},
    "crowd_risk":      {"gain": "环境安静·不太拥挤", "sacrifice": "可能比较拥挤"},
    "recovery_value":  {"gain": "恢复效果好",      "sacrifice": "恢复效果一般"},
}

_STRATEGY_LABELS = [
    "恢复优先", "探索优先", "效率优先", "美食优先", "性价比优先",
]

_PRIMARY_DIMENSIONS: dict[str, list[str]] = {
    "恢复优先": ["emotion_fit", "recovery_value"],
    "探索优先": ["novelty"],
    "效率优先": ["time_cost", "distance_cost"],
    "美食优先": ["ugc_fit"],
    "性价比优先": [],
}


def _route_dimension_values(
    routes: list[ScoredRoute],
) -> dict[str, list[float]]:
    values: dict[str, list[float]] = {d: [] for d in _ALL_DIMENSIONS}
    for route in routes:
        for dim in _ALL_DIMENSIONS:
            values[dim].append(route.dimension_scores.get(dim, 0.5))
    return values


class TradeoffEngine:
    def analyze(
        self,
        routes: list[ScoredRoute],
        recovery_goal: str = "",
    ) -> list[TradeoffResult]:
        if not routes:
            return []

        dim_values = _route_dimension_values(routes)
        results: list[TradeoffResult] = []

        for idx, route in enumerate(routes):
            gains, sacrifices = self._compute_tags(routes, route, idx, dim_values)
            explanation = self._build_explanation(gains, sacrifices)
            results.append(TradeoffResult(
                gains=gains,
                sacrifices=sacrifices,
                explanation=explanation,
                route_label="",
            ))

        self._assign_strategy_labels(routes, results)
        return results

    def _compute_tags(
        self,
        routes: list[ScoredRoute],
        current: ScoredRoute,
        current_idx: int,
        dim_values: dict[str, list[float]],
    ) -> tuple[list[TradeoffTag], list[TradeoffTag]]:
        gains: list[TradeoffTag] = []
        sacrifices: list[TradeoffTag] = []

        for dim in _ALL_DIMENSIONS:
            scores = dim_values[dim]
            current_score = scores[current_idx]
            others = [s for j, s in enumerate(scores) if j != current_idx]

            if not others:
                continue

            spread = max(scores) - min(scores)
            if spread < _MIN_DIFF_THRESHOLD:
                continue

            is_cost = dim in _COST_DIMENSIONS

            if is_cost:
                best_others = max(others)
                worst_others = min(others)
            else:
                best_others = max(others)
                worst_others = min(others)

            delta_gain = current_score - best_others if is_cost else current_score - best_others
            delta_sacrifice = worst_others - current_score if is_cost else worst_others - current_score

            # For cost dims: higher score = lower cost = better, so "gain" means
            # current_score is higher than best_others (delta_gain > 0).
            # For non-cost dims: same logic, higher score = better.
            # Gain: current is substantially better than the next-best (or best of others)
            if delta_gain >= _GAIN_THRESHOLD:
                labels = DIMENSION_LABELS.get(dim, {"gain": dim})
                gains.append(TradeoffTag(
                    dimension=dim,
                    direction="gain",
                    label=labels["gain"],
                    delta=round(delta_gain, 4),
                ))
            # Sacrifice: current is substantially worse than the best of others
            elif delta_sacrifice >= _SACRIFICE_THRESHOLD:
                labels = DIMENSION_LABELS.get(dim, {"sacrifice": dim})
                sacrifices.append(TradeoffTag(
                    dimension=dim,
                    direction="sacrifice",
                    label=labels["sacrifice"],
                    delta=round(delta_sacrifice, 4),
                ))

        gains.sort(key=lambda t: t.delta, reverse=True)
        sacrifices.sort(key=lambda t: t.delta, reverse=True)

        return gains, sacrifices

    def _build_explanation(
        self,
        gains: list[TradeoffTag],
        sacrifices: list[TradeoffTag],
    ) -> str:
        top_gain = gains[0].label if gains else ""
        top_sacrifice = sacrifices[0].label if sacrifices else ""

        if top_gain and top_sacrifice:
            return f"这条路线{top_gain}，但{top_sacrifice}"
        if top_gain:
            return f"这条路线{top_gain}，综合体验均衡"
        if top_sacrifice:
            return f"这条路线{top_sacrifice}，其余方面表现均衡"
        return "这条路线综合体验均衡，各维度表现稳定"

    def _assign_strategy_labels(
        self,
        routes: list[ScoredRoute],
        results: list[TradeoffResult],
    ) -> None:
        # Compute a score for each (route, label) pair for ordering
        scored_pairs: list[tuple[int, int, float]] = []
        for ri, route in enumerate(routes):
            for li, label in enumerate(_STRATEGY_LABELS):
                priority = self._label_fitness(route, label, li)
                scored_pairs.append((ri, li, priority))

        scored_pairs.sort(key=lambda x: x[2], reverse=True)

        route_labels: dict[int, str] = {}
        used_labels: set[int] = set()

        for ri, li, _ in scored_pairs:
            if ri in route_labels or li in used_labels:
                continue
            route_labels[ri] = _STRATEGY_LABELS[li]
            used_labels.add(li)

        for ri in range(len(routes)):
            if ri not in route_labels:
                remaining = [
                    l for i, l in enumerate(_STRATEGY_LABELS) if i not in used_labels
                ]
                if remaining:
                    route_labels[ri] = remaining[0]
                    used_labels.add(_STRATEGY_LABELS.index(remaining[0]))
                else:
                    route_labels[ri] = "综合优先"

        for ri, result in enumerate(results):
            result.route_label = route_labels.get(ri, "综合优先")

    def _label_fitness(
        self, route: ScoredRoute, label: str, label_idx: int,
    ) -> float:
        primary_dims = _PRIMARY_DIMENSIONS.get(label, [])
        if not primary_dims:
            return route.final_score * 0.5

        scores = [
            route.dimension_scores.get(d, 0.5) for d in primary_dims
        ]
        avg = sum(scores) / len(scores) if scores else 0.5
        return avg + label_idx * 0.001
