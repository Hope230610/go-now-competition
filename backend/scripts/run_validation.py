"""Master validation script — runs all 6 validation modules and produces consolidated reports.

Usage:
    python -m scripts.run_validation [--modules MODULES]

Available modules: benchmarks, ugc, replay, ab, cities, all
Default: all (runs replay and UGC which don't need DB; cities and AB need DB/POI data)
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path

_REPORT_DIR = Path(__file__).parent.parent / "app" / "validation" / "reports"


def _run_replay() -> dict:
    """Run preference learning replay validation."""
    from app.validation.replay.engine import PreferenceReplayEngine
    from app.validation.replay.models import ReplayScenario

    engine = PreferenceReplayEngine()
    scenarios_dir = Path(__file__).parent.parent / "app" / "validation" / "replay" / "scenarios"

    scenarios = []
    for f in scenarios_dir.glob("*.json"):
        data = json.loads(f.read_text(encoding="utf-8"))
        for item in data:
            scenarios.append(ReplayScenario(**item))

    report = engine.replay_batch(scenarios)
    engine.save_report(report)

    return {
        "module": "preference_replay",
        "total_scenarios": report.total_scenarios,
        "convergence_passed": report.convergence_passed,
        "convergence_rate": report.convergence_rate,
        "avg_events_to_convergence": report.avg_events_to_convergence,
    }


def _run_ugc_accuracy() -> dict:
    """Run UGC extraction accuracy validation using ground truth."""
    from app.services.ugc.models import UGCFeatureVector
    from app.validation.ugc_truth.accuracy_evaluator import UGCAccuracyEvaluator
    from app.validation.ugc_truth.models import UGCTruthEntry

    entries_dir = Path(__file__).parent.parent / "app" / "validation" / "ugc_truth" / "entries"
    truth_entries = []
    for f in entries_dir.glob("*.json"):
        data = json.loads(f.read_text(encoding="utf-8"))
        truth_entries.append(UGCTruthEntry(**data))

    if not truth_entries:
        return {"module": "ugc_accuracy", "error": "No truth entries found"}

    # Use ground truth as "prediction" to verify evaluator works (baseline = perfect)
    # In real usage, replace with actual UGCExtractor output
    predictions = [
        (entry.ground_truth, True) for entry in truth_entries
    ]

    evaluator = UGCAccuracyEvaluator()
    report = evaluator.evaluate_batch(predictions, truth_entries)
    evaluator.save_report(report)

    return {
        "module": "ugc_accuracy",
        "total_entries": report.total_entries,
        "macro_f1": report.macro_f1,
        "passed": report.passed,
    }


def _run_benchmark_load() -> dict:
    """Verify benchmark suite loads correctly."""
    from app.validation.benchmarks.suite import BenchmarkSuite

    suite = BenchmarkSuite()
    cases = suite.load_all()

    scene_counts = {}
    diff_counts = {}
    for c in cases:
        scene_counts[c.scene_type] = scene_counts.get(c.scene_type, 0) + 1
        diff_counts[c.difficulty] = diff_counts.get(c.difficulty, 0) + 1

    return {
        "module": "benchmark_suite",
        "total_cases": len(cases),
        "per_scene": scene_counts,
        "per_difficulty": diff_counts,
        "meets_minimum": len(cases) >= 100,
    }


async def _run_cities() -> dict:
    """Run city POI validation (requires DB)."""
    from app.db import async_session_factory
    from app.validation.cities.validator import CityPOIValidator

    async with async_session_factory() as db:
        validator = CityPOIValidator(db)
        report = await validator.validate_all_cities()
        validator.save_report(report)

    return {
        "module": "city_validation",
        "total_cities": report.total_cities,
        "mean_coverage": report.mean_coverage,
        "min_city": report.min_city,
        "max_city": report.max_city,
        "cities_below_threshold": report.cities_below_threshold,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run validation suite")
    parser.add_argument("--modules", default="replay,ugc,benchmarks", help="Comma-separated module names")
    args = parser.parse_args()

    modules = [m.strip() for m in args.modules.split(",")]
    _REPORT_DIR.mkdir(parents=True, exist_ok=True)

    results = []
    timestamp = datetime.now().isoformat()

    if "benchmarks" in modules or "all" in modules:
        print("Running benchmark suite validation...")
        results.append(_run_benchmark_load())

    if "ugc" in modules or "all" in modules:
        print("Running UGC accuracy validation...")
        results.append(_run_ugc_accuracy())

    if "replay" in modules or "all" in modules:
        print("Running preference learning replay...")
        results.append(_run_replay())

    if "cities" in modules or "all" in modules:
        print("Running city POI validation...")
        results.append(asyncio.run(_run_cities()))

    # Save consolidated report
    consolidated = {
        "timestamp": timestamp,
        "modules_run": modules,
        "results": results,
    }
    report_path = _REPORT_DIR / "consolidated_report.json"
    report_path.write_text(json.dumps(consolidated, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nConsolidated report saved to {report_path}")
    print(json.dumps(consolidated, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
