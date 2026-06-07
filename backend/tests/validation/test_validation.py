"""Tests for the validation framework modules."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from app.services.ugc.models import UGCFeatureVector
from app.services.poi_universe.models import UnifiedPOI
from app.validation.benchmarks.models import BenchmarkCase, BenchmarkConstraints, CaseNotFoundError, ExpectedOutput
from app.validation.benchmarks.suite import BenchmarkSuite
from app.validation.evaluator.quality_evaluator import RouteQualityEvaluator
from app.validation.evaluator.scoring_utils import (
    score_constraint_fit,
    score_diversity,
    score_emotion_fit,
    score_ugc_alignment,
)
from app.validation.replay.engine import PreferenceReplayEngine
from app.validation.replay.models import (
    ExpectedConvergence,
    ReplayEvent,
    ReplayScenario,
)
from app.validation.ugc_truth.accuracy_evaluator import UGCAccuracyEvaluator
from app.validation.ugc_truth.models import UGCTruthEntry


# ---- Helpers ----

def _make_poi(
    scene_id: str = "cafe",
    lat: float = 22.54,
    lng: float = 114.06,
    ugc: UGCFeatureVector | None = None,
    price: str | None = "$$",
) -> UnifiedPOI:
    return UnifiedPOI(
        id=f"poi-{scene_id}",
        name=f"Test {scene_id}",
        lat=lat,
        lng=lng,
        source="seed",
        scene_id=scene_id,
        ugc_features=ugc,
        price_level=price,
    )


def _make_case(
    case_id: str = "TEST-001",
    scene_type: str = "post_work_stress",
    difficulty: str = "medium",
    required_scenes: list[str] | None = None,
    budget: int = 100,
    duration: int = 120,
) -> BenchmarkCase:
    return BenchmarkCase(
        id=case_id,
        scene_type=scene_type,
        user_input="test input",
        emotion_tag="stress",
        constraints=BenchmarkConstraints(budget_yuan=budget, duration_minutes=duration),
        expected_output=ExpectedOutput(
            required_scene_types=required_scenes or [],
            min_emotion_fit_score=0.5,
        ),
        difficulty=difficulty,
    )


# ---- Scoring Utils Tests ----

class TestScoringUtils:
    def test_emotion_fit_empty_stops(self):
        assert score_emotion_fit([]) == 0.0

    def test_emotion_fit_matching_scenes(self):
        stops = [_make_poi("cafe"), _make_poi("park")]
        score = score_emotion_fit(stops, required_scene_types=["cafe", "park"])
        assert score == 1.0

    def test_emotion_fit_partial_match(self):
        stops = [_make_poi("cafe"), _make_poi("museum")]
        score = score_emotion_fit(stops, required_scene_types=["cafe", "park"])
        assert score == 0.5

    def test_emotion_fit_forbidden_penalty(self):
        stops = [_make_poi("bar"), _make_poi("cafe")]
        score = score_emotion_fit(stops, forbidden_scene_types=["bar"])
        assert score < 0.5

    def test_constraint_fit_budget_exceeded(self):
        stops = [_make_poi(price="$$$"), _make_poi(price="$$$")]
        score = score_constraint_fit(stops, budget_yuan=50)
        assert score < 0.5

    def test_diversity_single_stop(self):
        assert score_diversity([_make_poi()]) == 0.0

    def test_diversity_all_same(self):
        stops = [_make_poi("cafe"), _make_poi("cafe")]
        assert score_diversity(stops) == 0.0

    def test_diversity_all_different(self):
        stops = [_make_poi("cafe"), _make_poi("park")]
        assert score_diversity(stops) == 1.0

    def test_ugc_alignment_default(self):
        ugc = UGCFeatureVector(recovery_value=0.8, wait_risk=0.1, quiet_score=0.7)
        stops = [_make_poi(ugc=ugc)]
        score = score_ugc_alignment(stops)
        assert 0.5 < score <= 1.0

    def test_ugc_alignment_with_targets(self):
        ugc = UGCFeatureVector(quiet_score=0.8, recovery_value=0.7, solo_friendly=0.9)
        stops = [_make_poi(ugc=ugc)]
        score = score_ugc_alignment(stops, target_quiet=0.8, target_recovery=0.7, target_solo=0.9)
        assert score > 0.95


# ---- Benchmark Suite Tests ----

class TestBenchmarkSuite:
    def test_load_all(self):
        suite = BenchmarkSuite()
        cases = suite.load_all()
        assert len(cases) >= 100

    def test_load_by_scene(self):
        suite = BenchmarkSuite()
        stress_cases = suite.load_by_scene("post_work_stress")
        assert len(stress_cases) >= 15
        for c in stress_cases:
            assert c.scene_type == "post_work_stress"

    def test_load_by_difficulty(self):
        suite = BenchmarkSuite()
        easy_cases = suite.load_by_difficulty("easy")
        assert len(easy_cases) > 0
        for c in easy_cases:
            assert c.difficulty == "easy"

    def test_get_case_not_found(self):
        suite = BenchmarkSuite()
        with pytest.raises(CaseNotFoundError):
            suite.get_case("NONEXISTENT-999")

    def test_case_schema_valid(self):
        suite = BenchmarkSuite()
        cases = suite.load_all()
        for case in cases[:5]:
            assert case.id
            assert case.scene_type
            assert case.user_input
            assert case.emotion_tag
            assert case.difficulty in ("easy", "medium", "hard")


# ---- Quality Evaluator Tests ----

class TestRouteQualityEvaluator:
    def test_evaluate_single_route(self):
        evaluator = RouteQualityEvaluator()
        stops = [_make_poi("cafe"), _make_poi("park")]
        case = _make_case(required_scenes=["cafe", "park"])
        report = evaluator.evaluate(stops, case)
        assert 0.0 <= report.route_quality_score <= 1.0
        assert report.case_id == "TEST-001"
        assert "emotion_fit" in report.dimension_scores

    def test_evaluate_empty_route(self):
        evaluator = RouteQualityEvaluator()
        case = _make_case()
        report = evaluator.evaluate([], case)
        assert report.route_quality_score == 0.0

    def test_evaluate_high_quality_route(self):
        evaluator = RouteQualityEvaluator()
        ugc = UGCFeatureVector(recovery_value=0.9, wait_risk=0.1, quiet_score=0.8, solo_friendly=0.8)
        stops = [_make_poi("cafe", ugc=ugc), _make_poi("park", ugc=ugc), _make_poi("bookstore", ugc=ugc)]
        case = _make_case(required_scenes=["cafe", "park"], budget=500, duration=300)
        report = evaluator.evaluate(stops, case)
        assert report.route_quality_score > 0.5

    def test_evaluate_batch(self):
        evaluator = RouteQualityEvaluator()
        cases = [_make_case(f"TEST-{i:03d}", required_scenes=["cafe"]) for i in range(5)]
        routes = {f"TEST-{i:03d}": [_make_poi("cafe"), _make_poi("park")] for i in range(5)}
        reports, quality_report = evaluator.evaluate_batch(routes, cases)
        assert len(reports) == 5
        assert quality_report.total_evaluations == 5
        assert quality_report.overall_mean >= 0

    def test_compare_v1_v2(self):
        evaluator = RouteQualityEvaluator()
        v1_reports = []
        v2_reports = []
        for i in range(10):
            case = _make_case(f"V1-{i:03d}", required_scenes=["cafe"])
            v1_reports.append(evaluator.evaluate([_make_poi("museum")], case))
            v2_reports.append(evaluator.evaluate([_make_poi("cafe"), _make_poi("park")], case))
        comparison = evaluator.compare_v1_v2(v1_reports, v2_reports)
        assert comparison.v2_overall > comparison.v1_overall


# ---- UGC Accuracy Tests ----

class TestUGCAccuracyEvaluator:
    def test_perfect_prediction(self):
        truth = UGCTruthEntry(
            poi_id="t1", poi_name="Test", poi_category="cafe",
            reviews=["review1", "review2", "review3"],
            ground_truth=UGCFeatureVector(quiet_score=0.8, crowd_score=0.2),
        )
        evaluator = UGCAccuracyEvaluator()
        results = evaluator.evaluate_entry(truth.ground_truth, truth)
        for dim, (pred_val, truth_val, pred_high, truth_high) in results.items():
            assert abs(pred_val - truth_val) < 0.01

    def test_batch_evaluation(self):
        entries = [
            UGCTruthEntry(
                poi_id=f"t{i}", poi_name=f"Test {i}", poi_category="cafe",
                reviews=["r1", "r2", "r3"],
                ground_truth=UGCFeatureVector(quiet_score=0.8),
            )
            for i in range(5)
        ]
        predictions = [(e.ground_truth, True) for e in entries]
        evaluator = UGCAccuracyEvaluator()
        report = evaluator.evaluate_batch(predictions, entries)
        assert report.macro_f1 == 1.0
        assert report.passed


# ---- Preference Replay Tests ----

class TestPreferenceReplay:
    def test_replay_convergence(self):
        engine = PreferenceReplayEngine()
        events = [ReplayEvent(event_type="poi_arrive", scene_type="cafe")] * 25 + \
                 [ReplayEvent(event_type="route_abort", scene_type="park")] * 5
        scenario = ReplayScenario(
            scenario_id="test-conv",
            event_sequence=events,
            expected_convergence=ExpectedConvergence(
                target_scene_type="cafe", min_preference_weight=0.60,
            ),
        )
        result = engine.replay_scenario(scenario)
        assert result.convergence_passed
        assert result.target_weight_actual >= 0.60

    def test_replay_no_convergence(self):
        engine = PreferenceReplayEngine()
        events = [ReplayEvent(event_type="route_abort", scene_type="cafe")] * 30
        scenario = ReplayScenario(
            scenario_id="test-no-conv",
            event_sequence=events,
            expected_convergence=ExpectedConvergence(
                target_scene_type="cafe", min_preference_weight=0.70,
            ),
        )
        result = engine.replay_scenario(scenario)
        assert not result.convergence_passed

    def test_drift_curve(self):
        engine = PreferenceReplayEngine()
        events = [ReplayEvent(event_type="poi_arrive", scene_type="cafe")] * 10
        scenario = ReplayScenario(
            scenario_id="test-curve",
            event_sequence=events,
            expected_convergence=ExpectedConvergence(
                target_scene_type="cafe", min_preference_weight=0.50,
            ),
        )
        result = engine.replay_scenario(scenario)
        curve = engine.compute_drift_curve(result)
        assert len(curve.curve) == 10
        assert "cafe" in curve.scene_types

    def test_batch_replay(self):
        engine = PreferenceReplayEngine()
        scenarios = []
        for i in range(3):
            events = [ReplayEvent(event_type="poi_arrive", scene_type="cafe")] * 15 + \
                     [ReplayEvent(event_type="route_abort", scene_type="park")] * 5
            scenarios.append(ReplayScenario(
                scenario_id=f"batch-{i}",
                event_sequence=events,
                expected_convergence=ExpectedConvergence(
                    target_scene_type="cafe", min_preference_weight=0.60,
                ),
            ))
        report = engine.replay_batch(scenarios)
        assert report.total_scenarios == 3
        assert report.convergence_rate > 0

    def test_full_scenario_from_file(self):
        """Test loading and running a scenario from the actual scenarios file."""
        scenarios_dir = Path(__file__).parent.parent.parent / "app" / "validation" / "replay" / "scenarios"
        if not scenarios_dir.exists():
            pytest.skip("Scenarios directory not found")

        engine = PreferenceReplayEngine()
        for f in scenarios_dir.glob("*.json"):
            data = json.loads(f.read_text(encoding="utf-8"))
            for item in data[:1]:  # Test first scenario from each file
                scenario = ReplayScenario(**item)
                result = engine.replay_scenario(scenario)
                assert result.scenario_id == scenario.scenario_id
                assert len(result.snapshots) == len(scenario.event_sequence)
            break
