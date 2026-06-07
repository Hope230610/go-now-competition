"""ABTestRunner — execute and compare two pipelines on benchmark cases."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from app.services.poi_universe.models import UnifiedPOI
from app.validation.ab_test.models import (
    ABComparisonReport,
    ABTestConfig,
    MetricDelta,
    MetricStats,
)
from app.validation.ab_test.stats import (
    compute_win_tie_loss,
    paired_t_test,
)
from app.validation.benchmarks.models import BenchmarkCase
from app.validation.evaluator.quality_evaluator import (
    RouteQualityEvaluator,
    RouteQualityReport,
)

logger = logging.getLogger(__name__)

_REPORT_DIR = Path(__file__).parent.parent / "reports"


class ABTestRunner:
    """Run AB tests comparing pipeline quality on benchmark cases."""

    def __init__(self, evaluator: RouteQualityEvaluator | None = None) -> None:
        self._evaluator = evaluator or RouteQualityEvaluator()

    def run(
        self,
        config: ABTestConfig,
        cases: list[BenchmarkCase],
        baseline_results: dict[str, list[UnifiedPOI]],
        treatment_results: dict[str, list[UnifiedPOI]],
    ) -> ABComparisonReport:
        """Run an AB test with pre-computed pipeline results.

        Args:
            config: AB test configuration
            cases: Benchmark cases to evaluate
            baseline_results: case_id -> route_stops for baseline pipeline
            treatment_results: case_id -> route_stops for treatment pipeline
        """
        case_map = {c.id: c for c in cases}
        case_ids = (
            [c.id for c in cases]
            if config.benchmark_case_ids == "all"
            else config.benchmark_case_ids
        )

        baseline_scores: dict[str, dict[str, float]] = {}
        treatment_scores: dict[str, dict[str, float]] = {}
        baseline_failures = 0
        treatment_failures = 0
        scene_type_map: dict[str, str] = {}

        for case_id in case_ids:
            case = case_map.get(case_id)
            if case is None:
                continue
            scene_type_map[case_id] = case.scene_type

            # Evaluate baseline
            b_stops = baseline_results.get(case_id, [])
            if b_stops:
                b_report = self._evaluator.evaluate(b_stops, case)
                baseline_scores[case_id] = {
                    "route_quality_score": b_report.route_quality_score,
                    **b_report.dimension_scores,
                    "constraint_satisfaction_rate": b_report.dimension_scores.get("constraint_fit", 0),
                }
            else:
                baseline_failures += 1
                baseline_scores[case_id] = {m: 0.0 for m in config.metrics}

            # Evaluate treatment
            t_stops = treatment_results.get(case_id, [])
            if t_stops:
                t_report = self._evaluator.evaluate(t_stops, case)
                treatment_scores[case_id] = {
                    "route_quality_score": t_report.route_quality_score,
                    **t_report.dimension_scores,
                    "constraint_satisfaction_rate": t_report.dimension_scores.get("constraint_fit", 0),
                }
            else:
                treatment_failures += 1
                treatment_scores[case_id] = {m: 0.0 for m in config.metrics}

        # Compute per-metric comparisons
        metric_deltas: dict[str, MetricDelta] = {}
        win_counts: dict[str, dict[str, int]] = {}

        for metric in config.metrics:
            b_vals = [baseline_scores[cid].get(metric, 0) for cid in case_ids if cid in baseline_scores]
            t_vals = [treatment_scores[cid].get(metric, 0) for cid in case_ids if cid in treatment_scores]

            if not b_vals or not t_vals:
                continue

            test = paired_t_test(b_vals, t_vals)
            wtl = compute_win_tie_loss(b_vals, t_vals)

            b_mean = sum(b_vals) / len(b_vals)
            t_mean = sum(t_vals) / len(t_vals)
            b_std = (sum((v - b_mean) ** 2 for v in b_vals) / len(b_vals)) ** 0.5
            t_std = (sum((v - t_mean) ** 2 for v in t_vals) / len(t_vals)) ** 0.5

            metric_deltas[metric] = MetricDelta(
                delta=round(t_mean - b_mean, 4),
                p_value=test.p_value,
                significant=test.significant,
                baseline_stats=MetricStats(
                    mean=round(b_mean, 4), std=round(b_std, 4),
                    ci_lower=test.ci_lower, ci_upper=test.ci_upper,
                ),
                treatment_stats=MetricStats(
                    mean=round(t_mean, 4), std=round(t_std, 4),
                    ci_lower=0, ci_upper=0,
                ),
            )
            win_counts[metric] = wtl

        # Per-scene breakdown
        per_scene: dict[str, dict[str, float]] = {}
        scenes = set(scene_type_map.values())
        for scene in scenes:
            scene_ids = [cid for cid, st in scene_type_map.items() if st == scene]
            per_scene[scene] = {}
            for metric in config.metrics:
                b_mean = sum(baseline_scores[cid].get(metric, 0) for cid in scene_ids if cid in baseline_scores) / max(len(scene_ids), 1)
                t_mean = sum(treatment_scores[cid].get(metric, 0) for cid in scene_ids if cid in treatment_scores) / max(len(scene_ids), 1)
                per_scene[scene][metric] = round(t_mean - b_mean, 4)

        # Recommendation
        main_metric = "route_quality_score"
        main_delta = metric_deltas.get(main_metric)
        if main_delta and main_delta.significant and main_delta.delta > 0:
            recommendation = f"{config.treatment_pipeline} outperforms {config.baseline_pipeline} on {main_metric} (delta={main_delta.delta:.4f}, p={main_delta.p_value:.4f})"
        elif main_delta and main_delta.significant and main_delta.delta < 0:
            recommendation = f"{config.baseline_pipeline} outperforms {config.treatment_pipeline} on {main_metric} (delta={main_delta.delta:.4f}, p={main_delta.p_value:.4f})"
        else:
            recommendation = f"No statistically significant difference on {main_metric}"

        return ABComparisonReport(
            test_id=config.test_id,
            test_name=config.name,
            baseline_pipeline=config.baseline_pipeline,
            treatment_pipeline=config.treatment_pipeline,
            n_cases=len(case_ids),
            metric_deltas=metric_deltas,
            win_counts=win_counts,
            per_scene=per_scene,
            recommendation=recommendation,
            pipeline_failures={
                config.baseline_pipeline: baseline_failures,
                config.treatment_pipeline: treatment_failures,
            },
        )

    def save_report(self, report: ABComparisonReport, path: Path | None = None) -> Path:
        """Save AB report as JSON."""
        out_path = path or (_REPORT_DIR / "ab_comparison_report.json")
        out_path.parent.mkdir(parents=True, exist_ok=True)

        data = {
            "test_id": report.test_id,
            "test_name": report.test_name,
            "baseline_pipeline": report.baseline_pipeline,
            "treatment_pipeline": report.treatment_pipeline,
            "n_cases": report.n_cases,
            "recommendation": report.recommendation,
            "pipeline_failures": report.pipeline_failures,
            "metric_deltas": {
                m: {
                    "delta": d.delta,
                    "p_value": d.p_value,
                    "significant": d.significant,
                    "baseline_mean": d.baseline_stats.mean,
                    "treatment_mean": d.treatment_stats.mean,
                }
                for m, d in report.metric_deltas.items()
            },
            "win_counts": report.win_counts,
            "per_scene": report.per_scene,
        }
        out_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        logger.info("AB report saved to %s", out_path)
        return out_path
