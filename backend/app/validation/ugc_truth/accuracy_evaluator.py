"""UGCAccuracyEvaluator — compute extraction accuracy metrics against truth set."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

from app.services.ugc.models import UGCFeatureVector
from app.validation.ugc_truth.models import UGCTruthEntry

logger = logging.getLogger(__name__)

_REPORT_DIR = Path(__file__).parent.parent / "reports"
_DIMENSIONS = ["quiet_score", "crowd_score", "wait_risk", "solo_friendly", "date_friendly", "recovery_value"]


@dataclass
class DimensionMetrics:
    """Per-dimension accuracy metrics."""

    mae: float = 0.0
    rmse: float = 0.0
    precision: float = 0.0
    recall: float = 0.0
    f1: float = 0.0


@dataclass
class UGCAccuracyReport:
    """Full UGC extraction accuracy report."""

    total_entries: int = 0
    per_dimension: dict[str, DimensionMetrics] = field(default_factory=dict)
    macro_f1: float = 0.0
    target_f1: float = 0.75
    passed: bool = False
    llm_metrics: dict[str, DimensionMetrics] = field(default_factory=dict)
    fallback_metrics: dict[str, DimensionMetrics] = field(default_factory=dict)


class UGCAccuracyEvaluator:
    """Evaluate UGC extraction accuracy against a truth set."""

    def __init__(self, threshold: float = 0.5) -> None:
        self._threshold = threshold  # Binary classification threshold

    def evaluate_entry(
        self,
        predicted: UGCFeatureVector,
        truth: UGCTruthEntry,
    ) -> dict[str, tuple[float, float, bool, bool]]:
        """Evaluate a single entry. Returns dim -> (pred, truth, pred_high, truth_high)."""
        results = {}
        for dim in _DIMENSIONS:
            pred_val = getattr(predicted, dim)
            truth_val = getattr(truth.ground_truth, dim)
            pred_high = pred_val >= self._threshold
            truth_high = truth_val >= self._threshold
            results[dim] = (pred_val, truth_val, pred_high, truth_high)
        return results

    def evaluate_batch(
        self,
        predictions: list[tuple[UGCFeatureVector, bool]],  # (prediction, used_llm)
        truth_entries: list[UGCTruthEntry],
    ) -> UGCAccuracyReport:
        """Evaluate batch of predictions against truth entries."""
        if len(predictions) != len(truth_entries):
            raise ValueError("predictions and truth_entries must have same length")

        # Collect per-dimension data
        dim_errors: dict[str, list[float]] = {d: [] for d in _DIMENSIONS}
        dim_tp: dict[str, int] = {d: 0 for d in _DIMENSIONS}
        dim_fp: dict[str, int] = {d: 0 for d in _DIMENSIONS}
        dim_fn: dict[str, int] = {d: 0 for d in _DIMENSIONS}
        dim_tn: dict[str, int] = {d: 0 for d in _DIMENSIONS}

        # Separate LLM vs fallback
        llm_errors: dict[str, list[float]] = {d: [] for d in _DIMENSIONS}
        fallback_errors: dict[str, list[float]] = {d: [] for d in _DIMENSIONS}
        llm_tp = {d: 0 for d in _DIMENSIONS}
        llm_fp = {d: 0 for d in _DIMENSIONS}
        llm_fn = {d: 0 for d in _DIMENSIONS}
        llm_tn = {d: 0 for d in _DIMENSIONS}
        fb_tp = {d: 0 for d in _DIMENSIONS}
        fb_fp = {d: 0 for d in _DIMENSIONS}
        fb_fn = {d: 0 for d in _DIMENSIONS}
        fb_tn = {d: 0 for d in _DIMENSIONS}

        for (pred, used_llm), truth in zip(predictions, truth_entries):
            results = self.evaluate_entry(pred, truth)
            for dim, (pred_val, truth_val, pred_high, truth_high) in results.items():
                error = abs(pred_val - truth_val)
                dim_errors[dim].append(error)

                if pred_high and truth_high:
                    dim_tp[dim] += 1
                elif pred_high and not truth_high:
                    dim_fp[dim] += 1
                elif not pred_high and truth_high:
                    dim_fn[dim] += 1
                else:
                    dim_tn[dim] += 1

                if used_llm:
                    llm_errors[dim].append(error)
                    if pred_high and truth_high:
                        llm_tp[dim] += 1
                    elif pred_high and not truth_high:
                        llm_fp[dim] += 1
                    elif not pred_high and truth_high:
                        llm_fn[dim] += 1
                    else:
                        llm_tn[dim] += 1
                else:
                    fallback_errors[dim].append(error)
                    if pred_high and truth_high:
                        fb_tp[dim] += 1
                    elif pred_high and not truth_high:
                        fb_fp[dim] += 1
                    elif not pred_high and truth_high:
                        fb_fn[dim] += 1
                    else:
                        fb_tn[dim] += 1

        # Compute metrics
        per_dim: dict[str, DimensionMetrics] = {}
        for dim in _DIMENSIONS:
            errors = dim_errors[dim]
            mae = sum(errors) / len(errors) if errors else 0.0
            rmse = (sum(e ** 2 for e in errors) / len(errors)) ** 0.5 if errors else 0.0
            p, r, f1 = _prf1(dim_tp[dim], dim_fp[dim], dim_fn[dim])
            per_dim[dim] = DimensionMetrics(mae=round(mae, 4), rmse=round(rmse, 4), precision=p, recall=r, f1=f1)

        # LLM metrics
        llm_per_dim: dict[str, DimensionMetrics] = {}
        for dim in _DIMENSIONS:
            errors = llm_errors[dim]
            mae = sum(errors) / len(errors) if errors else 0.0
            rmse = (sum(e ** 2 for e in errors) / len(errors)) ** 0.5 if errors else 0.0
            p, r, f1 = _prf1(llm_tp[dim], llm_fp[dim], llm_fn[dim])
            llm_per_dim[dim] = DimensionMetrics(mae=round(mae, 4), rmse=round(rmse, 4), precision=p, recall=r, f1=f1)

        # Fallback metrics
        fb_per_dim: dict[str, DimensionMetrics] = {}
        for dim in _DIMENSIONS:
            errors = fallback_errors[dim]
            mae = sum(errors) / len(errors) if errors else 0.0
            rmse = (sum(e ** 2 for e in errors) / len(errors)) ** 0.5 if errors else 0.0
            p, r, f1 = _prf1(fb_tp[dim], fb_fp[dim], fb_fn[dim])
            fb_per_dim[dim] = DimensionMetrics(mae=round(mae, 4), rmse=round(rmse, 4), precision=p, recall=r, f1=f1)

        macro_f1 = sum(m.f1 for m in per_dim.values()) / len(per_dim) if per_dim else 0.0

        return UGCAccuracyReport(
            total_entries=len(truth_entries),
            per_dimension=per_dim,
            macro_f1=round(macro_f1, 4),
            passed=macro_f1 >= 0.75,
            llm_metrics=llm_per_dim,
            fallback_metrics=fb_per_dim,
        )

    def save_report(self, report: UGCAccuracyReport, path: Path | None = None) -> Path:
        """Save report as JSON."""
        out_path = path or (_REPORT_DIR / "ugc_accuracy_report.json")
        out_path.parent.mkdir(parents=True, exist_ok=True)

        data = {
            "total_entries": report.total_entries,
            "macro_f1": report.macro_f1,
            "target_f1": report.target_f1,
            "passed": report.passed,
            "per_dimension": {
                dim: {
                    "mae": m.mae, "rmse": m.rmse,
                    "precision": m.precision, "recall": m.recall, "f1": m.f1,
                }
                for dim, m in report.per_dimension.items()
            },
            "llm_metrics": {
                dim: {"mae": m.mae, "rmse": m.rmse, "precision": m.precision, "recall": m.recall, "f1": m.f1}
                for dim, m in report.llm_metrics.items()
            },
            "fallback_metrics": {
                dim: {"mae": m.mae, "rmse": m.rmse, "precision": m.precision, "recall": m.recall, "f1": m.f1}
                for dim, m in report.fallback_metrics.items()
            },
        }
        out_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        logger.info("UGC accuracy report saved to %s", out_path)
        return out_path


def _prf1(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    """Compute precision, recall, F1."""
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
    return round(precision, 4), round(recall, 4), round(f1, 4)
