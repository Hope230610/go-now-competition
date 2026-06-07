"""PreferenceReplayEngine — in-memory preference learning simulation."""

from __future__ import annotations

import json
import logging
import math
from pathlib import Path

from app.validation.replay.models import (
    DriftCurvePoint,
    PreferenceDriftCurve,
    PreferenceSnapshot,
    ReplayReport,
    ReplayResult,
    ReplayScenario,
)

logger = logging.getLogger(__name__)

_EMA_ALPHA = 0.85
_EVENT_REWARDS: dict[str, float] = {
    "poi_arrive": 1.0,
    "route_complete": 1.2,
    "route_abort": -0.3,
    "route_select": 0.5,
    "route_view": 0.0,
    "route_start": 0.3,
}

_REPORT_DIR = Path(__file__).parent.parent / "reports"


class PreferenceReplayEngine:
    """Replay preference learning events in-memory without DB writes."""

    def replay_scenario(self, scenario: ReplayScenario) -> ReplayResult:
        """Replay a single scenario and record trajectory."""
        weights = dict(scenario.user_profile_initial)
        # Initialize defaults for any scene types in events but not in initial profile
        for event in scenario.event_sequence:
            if event.scene_type not in weights:
                weights[event.scene_type] = 0.5

        snapshots: list[PreferenceSnapshot] = []

        for i, event in enumerate(scenario.event_sequence):
            reward = _EVENT_REWARDS.get(event.event_type, 0.0)
            if reward != 0.0:
                current = weights.get(event.scene_type, 0.5)
                new_value = _EMA_ALPHA * current + (1 - _EMA_ALPHA) * reward
                weights[event.scene_type] = max(0.0, min(1.0, round(new_value, 4)))

            snapshots.append(PreferenceSnapshot(
                event_index=i,
                event_type=event.event_type,
                scene_type=event.scene_type,
                weights=dict(weights),
            ))

        # Convergence check
        target = scenario.expected_convergence.target_scene_type
        expected_min = scenario.expected_convergence.min_preference_weight
        actual = weights.get(target, 0.0)
        convergence_passed = actual >= expected_min

        # Stability check: last 5 snapshots std dev < 0.05
        stabilized = False
        if len(snapshots) >= 5:
            last_5_weights = [s.weights.get(target, 0.0) for s in snapshots[-5:]]
            mean_w = sum(last_5_weights) / len(last_5_weights)
            std_w = (sum((w - mean_w) ** 2 for w in last_5_weights) / len(last_5_weights)) ** 0.5
            stabilized = std_w < 0.05

        return ReplayResult(
            scenario_id=scenario.scenario_id,
            snapshots=snapshots,
            final_weights=dict(weights),
            convergence_passed=convergence_passed and stabilized,
            target_weight_actual=round(actual, 4),
            target_weight_expected=expected_min,
            stabilized=stabilized,
        )

    def compute_drift_curve(self, result: ReplayResult) -> PreferenceDriftCurve:
        """Convert replay result to a drift curve for plotting."""
        all_scene_types: set[str] = set()
        for s in result.snapshots:
            all_scene_types.update(s.weights.keys())

        curve = [
            DriftCurvePoint(event_index=s.event_index, weights=s.weights)
            for s in result.snapshots
        ]

        return PreferenceDriftCurve(
            scenario_id=result.scenario_id,
            scene_types=sorted(all_scene_types),
            curve=curve,
        )

    def replay_batch(self, scenarios: list[ReplayScenario]) -> ReplayReport:
        """Replay all scenarios and produce aggregated report."""
        results = [self.replay_scenario(s) for s in scenarios]
        passed = sum(1 for r in results if r.convergence_passed)

        # Average events to convergence (for those that converged)
        events_to_convergence: list[int] = []
        for scenario, result in zip(scenarios, results):
            if result.convergence_passed:
                target = scenario.expected_convergence.target_scene_type
                for s in result.snapshots:
                    if s.weights.get(target, 0.0) >= scenario.expected_convergence.min_preference_weight:
                        events_to_convergence.append(s.event_index + 1)
                        break

        avg_events = (
            sum(events_to_convergence) / len(events_to_convergence)
            if events_to_convergence else float("nan")
        )

        return ReplayReport(
            total_scenarios=len(scenarios),
            convergence_passed=passed,
            convergence_rate=round(passed / len(scenarios), 4) if scenarios else 0.0,
            avg_events_to_convergence=round(avg_events, 1) if not math.isnan(avg_events) else 0.0,
            per_scenario=results,
        )

    def save_report(self, report: ReplayReport, path: Path | None = None) -> Path:
        """Save replay report as JSON."""
        out_path = path or (_REPORT_DIR / "preference_replay_report.json")
        out_path.parent.mkdir(parents=True, exist_ok=True)

        data = {
            "total_scenarios": report.total_scenarios,
            "convergence_passed": report.convergence_passed,
            "convergence_rate": report.convergence_rate,
            "avg_events_to_convergence": report.avg_events_to_convergence,
            "per_scenario": [
                {
                    "scenario_id": r.scenario_id,
                    "convergence_passed": r.convergence_passed,
                    "target_weight_actual": r.target_weight_actual,
                    "target_weight_expected": r.target_weight_expected,
                    "stabilized": r.stabilized,
                    "final_weights": r.final_weights,
                }
                for r in report.per_scenario
            ],
        }
        out_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        logger.info("Replay report saved to %s", out_path)
        return out_path
