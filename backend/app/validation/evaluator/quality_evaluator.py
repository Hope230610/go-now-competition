"""RouteQualityEvaluator — 4-dimension quality scoring for routes."""

from __future__ import annotations

from dataclasses import dataclass, field

from app.services.poi_universe.models import UnifiedPOI
from app.validation.benchmarks.models import BenchmarkCase
from app.validation.evaluator.scoring_utils import (
    score_constraint_fit,
    score_diversity,
    score_emotion_fit,
    score_ugc_alignment,
)

# Quality score weights
_WEIGHTS = {
    "emotion_fit": 0.35,
    "constraint_fit": 0.30,
    "diversity": 0.15,
    "ugc_alignment": 0.20,
}


@dataclass
class DimensionScore:
    """Individual dimension score with value."""

    value: float  # 0.0-1.0


@dataclass
class RouteQualityReport:
    """Quality evaluation result for a single route against a benchmark case."""

    case_id: str
    scene_type: str
    difficulty: str
    route_stops_count: int
    dimension_scores: dict[str, float] = field(default_factory=dict)
    route_quality_score: float = 0.0


@dataclass
class SceneStats:
    """Aggregated stats for a scene type."""

    count: int = 0
    mean_quality_score: float = 0.0
    mean_emotion_fit: float = 0.0
    mean_constraint_fit: float = 0.0
    mean_diversity: float = 0.0
    mean_ugc_alignment: float = 0.0


@dataclass
class QualityReport:
    """Aggregated quality report across all evaluations."""

    total_evaluations: int = 0
    overall_mean: float = 0.0
    overall_std: float = 0.0
    per_scene: dict[str, SceneStats] = field(default_factory=dict)
    per_difficulty: dict[str, SceneStats] = field(default_factory=dict)
    top_5: list[RouteQualityReport] = field(default_factory=list)
    bottom_5: list[RouteQualityReport] = field(default_factory=list)


@dataclass
class ComparisonReport:
    """V1 vs V2 comparison report."""

    v1_mean_scores: dict[str, float] = field(default_factory=dict)
    v2_mean_scores: dict[str, float] = field(default_factory=dict)
    deltas: dict[str, float] = field(default_factory=dict)
    v1_overall: float = 0.0
    v2_overall: float = 0.0


class RouteQualityEvaluator:
    """Evaluate route quality on 4 dimensions."""

    def evaluate(
        self,
        route_stops: list[UnifiedPOI],
        case: BenchmarkCase,
    ) -> RouteQualityReport:
        """Evaluate a single route against a benchmark case."""
        eo = case.expected_output
        cs = case.constraints

        # Determine UGC targets from scene type
        ugc_targets = _scene_ugc_targets(case.scene_type)

        dims = {
            "emotion_fit": score_emotion_fit(
                route_stops,
                required_scene_types=eo.required_scene_types or None,
                forbidden_scene_types=eo.forbidden_scene_types or None,
            ),
            "constraint_fit": score_constraint_fit(
                route_stops,
                budget_yuan=cs.budget_yuan,
                duration_minutes=cs.duration_minutes,
                queue_tolerance=cs.queue_tolerance,
                walking_preference=cs.walking_preference,
            ),
            "diversity": score_diversity(route_stops),
            "ugc_alignment": score_ugc_alignment(
                route_stops,
                target_quiet=ugc_targets.get("quiet"),
                target_recovery=ugc_targets.get("recovery"),
                target_solo=ugc_targets.get("solo"),
            ),
        }

        quality_score = sum(dims[k] * _WEIGHTS[k] for k in _WEIGHTS)

        return RouteQualityReport(
            case_id=case.id,
            scene_type=case.scene_type,
            difficulty=case.difficulty,
            route_stops_count=len(route_stops),
            dimension_scores=dims,
            route_quality_score=round(quality_score, 4),
        )

    def evaluate_batch(
        self,
        routes_per_case: dict[str, list[UnifiedPOI]],
        cases: list[BenchmarkCase],
    ) -> tuple[list[RouteQualityReport], QualityReport]:
        """Evaluate multiple routes against multiple cases."""
        case_map = {c.id: c for c in cases}
        reports: list[RouteQualityReport] = []

        for case_id, stops in routes_per_case.items():
            case = case_map.get(case_id)
            if case is None:
                continue
            report = self.evaluate(stops, case)
            reports.append(report)

        agg = self._aggregate(reports)
        return reports, agg

    def _aggregate(self, reports: list[RouteQualityReport]) -> QualityReport:
        """Aggregate individual reports into a summary."""
        if not reports:
            return QualityReport()

        scores = [r.route_quality_score for r in reports]
        mean = sum(scores) / len(scores)
        std = (sum((s - mean) ** 2 for s in scores) / len(scores)) ** 0.5

        # Per-scene stats
        per_scene: dict[str, SceneStats] = {}
        per_diff: dict[str, SceneStats] = {}

        for group, stats_map in [("scene_type", per_scene), ("difficulty", per_diff)]:
            for r in reports:
                key = getattr(r, group)
                if key not in stats_map:
                    stats_map[key] = SceneStats()
                s = stats_map[key]
                s.count += 1
                s.mean_quality_score += r.route_quality_score
                s.mean_emotion_fit += r.dimension_scores.get("emotion_fit", 0)
                s.mean_constraint_fit += r.dimension_scores.get("constraint_fit", 0)
                s.mean_diversity += r.dimension_scores.get("diversity", 0)
                s.mean_ugc_alignment += r.dimension_scores.get("ugc_alignment", 0)

            for s in stats_map.values():
                if s.count > 0:
                    s.mean_quality_score /= s.count
                    s.mean_emotion_fit /= s.count
                    s.mean_constraint_fit /= s.count
                    s.mean_diversity /= s.count
                    s.mean_ugc_alignment /= s.count

        sorted_reports = sorted(reports, key=lambda r: r.route_quality_score, reverse=True)

        return QualityReport(
            total_evaluations=len(reports),
            overall_mean=round(mean, 4),
            overall_std=round(std, 4),
            per_scene=per_scene,
            per_difficulty=per_diff,
            top_5=sorted_reports[:5],
            bottom_5=sorted_reports[-5:],
        )

    def compare_v1_v2(
        self,
        v1_reports: list[RouteQualityReport],
        v2_reports: list[RouteQualityReport],
    ) -> ComparisonReport:
        """Compare V1 and V2 quality reports."""
        def _mean_dims(reports: list[RouteQualityReport]) -> dict[str, float]:
            if not reports:
                return {}
            dims: dict[str, list[float]] = {}
            for r in reports:
                for k, v in r.dimension_scores.items():
                    dims.setdefault(k, []).append(v)
            return {k: sum(v) / len(v) for k, v in dims.items()}

        v1_means = _mean_dims(v1_reports)
        v2_means = _mean_dims(v2_reports)
        all_keys = set(v1_means) | set(v2_means)
        deltas = {k: v2_means.get(k, 0) - v1_means.get(k, 0) for k in all_keys}

        v1_overall = sum(r.route_quality_score for r in v1_reports) / len(v1_reports) if v1_reports else 0
        v2_overall = sum(r.route_quality_score for r in v2_reports) / len(v2_reports) if v2_reports else 0

        return ComparisonReport(
            v1_mean_scores=v1_means,
            v2_mean_scores=v2_means,
            deltas=deltas,
            v1_overall=round(v1_overall, 4),
            v2_overall=round(v2_overall, 4),
        )


def _scene_ugc_targets(scene_type: str) -> dict[str, float]:
    """Get target UGC feature values for a scene type."""
    targets = {
        "post_work_stress": {"quiet": 0.7, "recovery": 0.8, "solo": 0.7},
        "date_night": {"quiet": 0.5, "recovery": 0.4, "solo": 0.2},
        "solo_relax": {"quiet": 0.8, "recovery": 0.7, "solo": 0.9},
        "tourist_explore": {"quiet": 0.3, "recovery": 0.5, "solo": 0.5},
        "rainy_day": {"quiet": 0.6, "recovery": 0.6, "solo": 0.5},
    }
    return targets.get(scene_type, {})
