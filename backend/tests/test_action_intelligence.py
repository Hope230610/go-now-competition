"""Tests for Action Intelligence Engine — pure logic modules (no DB required)."""

from __future__ import annotations

from datetime import datetime, timezone, timedelta

import pytest

from app.services.action_intelligence.models import (
    ActionArchetype,
    ActionProfile,
    ActionSuccessScore,
    BehaviorPattern,
    PredictionContext,
    RouteMemory,
    RouteOptimizationConfig,
)
from app.services.action_intelligence.departure_predictor import (
    DeparturePredictor,
    RuleBasedPredictor,
)
from app.services.action_intelligence.action_success import ActionSuccessCalculator
from app.services.action_intelligence.behavior_insights import BehaviorInsightEngine
from app.services.action_intelligence.action_profile import ActionProfileClassifier


# ============================================================
# Helpers
# ============================================================

def _make_memory(
    user_id: str = "1",
    route_id: str = "r1",
    *,
    viewed: bool = True,
    accepted: bool = False,
    started: bool = False,
    completed: bool = False,
    abandoned: bool = False,
    completion_rate: float = 0.0,
    stay_duration: int | None = None,
    feedback_score: float | None = None,
    scene_types: list[str] | None = None,
) -> RouteMemory:
    now = datetime.now(timezone.utc)
    return RouteMemory(
        user_id=user_id,
        route_id=route_id,
        emotion="stress",
        goal="release_pressure",
        route_features={"scene_types": scene_types or [], "stop_count": 3},
        generated_at=now if viewed else None,
        accepted_at=now if accepted else None,
        started_at=now if started else None,
        completed_at=now if completed else None,
        abandoned_at=now if abandoned else None,
        feedback_score=feedback_score,
        stay_duration=stay_duration,
        completion_rate=completion_rate,
    )


# ============================================================
# 1. RuleBasedPredictor
# ============================================================

class TestRuleBasedPredictor:
    def setup_method(self):
        self.predictor = RuleBasedPredictor()

    def test_returns_float_in_range(self):
        ctx = PredictionContext(emotion="stress", time_of_day=datetime.now())
        result = self.predictor.predict(ctx)
        assert 0.0 <= result <= 1.0

    def test_cold_start_uses_default_accept_rate(self):
        ctx = PredictionContext(
            emotion="stress",
            time_of_day=datetime(2026, 6, 6, 14, 0),  # 14:00
            weather="sunny",
            stop_count=3,
            emotion_scene_match=0.8,
        )
        result = self.predictor.predict(ctx)
        # user_accept_rate defaults to 0.5
        expected = (
            0.5 * 0.35 + 0.8 * 0.25 + 1.0 * 0.20 + 1.0 * 0.10 + 1.0 * 0.10
        )
        assert abs(result - expected) < 0.01

    def test_time_fitness_morning(self):
        ctx = PredictionContext(time_of_day=datetime(2026, 6, 6, 10, 30))
        result = self.predictor.predict(ctx)
        assert 0.0 <= result <= 1.0

    def test_time_fitness_evening(self):
        ctx = PredictionContext(time_of_day=datetime(2026, 6, 6, 19, 0))
        result = self.predictor.predict(ctx)
        assert 0.0 <= result <= 1.0

    def test_time_fitness_late_night(self):
        ctx = PredictionContext(time_of_day=datetime(2026, 6, 6, 23, 0))
        result = self.predictor.predict(ctx)
        # Late night = 0.4 time_fitness → lower probability
        assert result < 0.8

    def test_weather_sunny(self):
        ctx = PredictionContext(weather="sunny")
        result = self.predictor.predict(ctx)
        assert result > 0.3

    def test_weather_heavy_rain(self):
        ctx_rain = PredictionContext(weather="heavy_rain")
        ctx_sun = PredictionContext(weather="sunny")
        rain = self.predictor.predict(ctx_rain)
        sun = self.predictor.predict(ctx_sun)
        assert rain < sun

    def test_weather_none_default(self):
        ctx = PredictionContext(weather=None)
        result = self.predictor.predict(ctx)
        assert 0.0 <= result <= 1.0

    def test_complexity_2_stops(self):
        ctx = PredictionContext(stop_count=2)
        result = self.predictor.predict(ctx)
        assert 0.0 <= result <= 1.0

    def test_complexity_5_stops_penalized(self):
        ctx_simple = PredictionContext(stop_count=2)
        ctx_complex = PredictionContext(stop_count=5)
        simple = self.predictor.predict(ctx_simple)
        complex_ = self.predictor.predict(ctx_complex)
        assert simple >= complex_

    def test_archetype_low_action_boosts_emotion_match(self):
        profile = ActionProfile(
            user_id="1",
            archetype=ActionArchetype.LOW_ACTION,
            accept_rate=0.2,
        )
        ctx = PredictionContext(
            historical_behavior=profile,
            emotion_scene_match=0.9,
        )
        result = self.predictor.predict(ctx)
        assert 0.0 <= result <= 1.0

    def test_archetype_hesitant_adjusts_complexity(self):
        profile = ActionProfile(
            user_id="1",
            archetype=ActionArchetype.HESITANT,
            accept_rate=0.45,
        )
        ctx = PredictionContext(
            historical_behavior=profile,
            stop_count=4,
        )
        result = self.predictor.predict(ctx)
        assert 0.0 <= result <= 1.0

    def test_output_is_clamped(self):
        ctx = PredictionContext(
            emotion_scene_match=1.0,
            time_of_day=datetime(2026, 6, 6, 12, 0),
            weather="sunny",
            stop_count=2,
        )
        profile = ActionProfile(user_id="1", accept_rate=1.0)
        ctx.historical_behavior = profile
        result = self.predictor.predict(ctx)
        assert result <= 1.0

    def test_is_abstract_subclass(self):
        assert issubclass(RuleBasedPredictor, DeparturePredictor)


# ============================================================
# 2. ActionSuccessCalculator
# ============================================================

class TestActionSuccessCalculator:
    def setup_method(self):
        self.calc = ActionSuccessCalculator()

    def test_empty_memories_returns_defaults(self):
        result = self.calc.calculate([])
        assert result.accept_rate == 0.5
        assert result.start_rate == 0.5
        assert result.completion_rate == 0.5

    def test_accept_rate_calculation(self):
        memories = [
            _make_memory(viewed=True, accepted=True, route_id="r1"),
            _make_memory(viewed=True, accepted=True, route_id="r2"),
            _make_memory(viewed=True, accepted=False, route_id="r3"),
            _make_memory(viewed=True, accepted=False, route_id="r4"),
        ]
        result = self.calc.calculate(memories)
        assert abs(result.accept_rate - 0.5) < 0.01

    def test_start_rate_calculation(self):
        memories = [
            _make_memory(accepted=True, started=True, route_id="r1"),
            _make_memory(accepted=True, started=True, route_id="r2"),
            _make_memory(accepted=True, started=False, route_id="r3"),
        ]
        result = self.calc.calculate(memories)
        assert abs(result.start_rate - 2 / 3) < 0.01

    def test_completion_rate_calculation(self):
        memories = [
            _make_memory(started=True, completed=True, route_id="r1"),
            _make_memory(started=True, completed=False, route_id="r2"),
        ]
        result = self.calc.calculate(memories)
        assert abs(result.completion_rate - 0.5) < 0.01

    def test_stay_duration_factor(self):
        memories = [
            _make_memory(stay_duration=60, route_id="r1"),
            _make_memory(stay_duration=180, route_id="r2"),
        ]
        result = self.calc.calculate(memories)
        avg = (60 + 180) / 2 / 120  # = 1.0
        assert abs(result.avg_stay_duration - min(1.0, avg)) < 0.01

    def test_feedback_factor(self):
        memories = [
            _make_memory(feedback_score=4.0, route_id="r1"),
            _make_memory(feedback_score=5.0, route_id="r2"),
        ]
        result = self.calc.calculate(memories)
        avg = (4.0 + 5.0) / 2 / 5.0  # = 0.9
        assert abs(result.avg_feedback_score - avg) < 0.01

    def test_final_score_weighted(self):
        score = ActionSuccessScore(
            accept_rate=0.8,
            start_rate=0.6,
            completion_rate=0.9,
            repeat_rate=0.3,
            avg_stay_duration=0.7,
            avg_feedback_score=0.5,
        )
        expected = 0.8 * 0.25 + 0.6 * 0.20 + 0.9 * 0.25 + 0.3 * 0.10 + 0.7 * 0.10 + 0.5 * 0.10
        assert abs(score.final_score - expected) < 0.001


# ============================================================
# 3. BehaviorInsightEngine
# ============================================================

class TestBehaviorInsightEngine:
    def setup_method(self):
        self.engine = BehaviorInsightEngine()

    def test_empty_memories(self):
        pattern = self.engine.analyze([])
        assert pattern.total_routes_viewed == 0
        assert pattern.accept_rate == 0.0
        assert pattern.peak_action_hours == []
        assert pattern.preferred_scenes == []
        assert pattern.streak_current == 0

    def test_full_lifecycle(self):
        memories = [
            _make_memory(viewed=True, accepted=True, started=True, completed=True, route_id="r1"),
            _make_memory(viewed=True, accepted=True, started=True, completed=True, route_id="r2"),
            _make_memory(viewed=True, accepted=False, route_id="r3"),
        ]
        pattern = self.engine.analyze(memories)
        assert pattern.total_routes_viewed == 3
        assert pattern.total_routes_accepted == 2
        assert pattern.total_routes_completed == 2
        assert abs(pattern.accept_rate - 2 / 3) < 0.01

    def test_preferred_scenes(self):
        memories = [
            _make_memory(
                accepted=True, route_id="r1",
                scene_types=["quiet_cafe", "park_relax"],
            ),
            _make_memory(
                accepted=True, route_id="r2",
                scene_types=["quiet_cafe", "art_space"],
            ),
        ]
        pattern = self.engine.analyze(memories)
        assert "quiet_cafe" in pattern.preferred_scenes

    def test_abandonment_triggers(self):
        m = _make_memory(abandoned=True, route_id="r1")
        m.route_features = {"abandon_reason": "下雨了太远了"}
        pattern = self.engine.analyze([m])
        assert "下雨" in pattern.abandonment_triggers or "太远" in pattern.abandonment_triggers

    def test_peak_action_hours(self):
        now = datetime.now(timezone.utc)
        m1 = _make_memory(started=True, route_id="r1")
        m1.started_at = now.replace(hour=14)
        m2 = _make_memory(started=True, route_id="r2")
        m2.started_at = now.replace(hour=14)
        m3 = _make_memory(started=True, route_id="r3")
        m3.started_at = now.replace(hour=10)
        pattern = self.engine.analyze([m1, m2, m3])
        assert 14 in pattern.peak_action_hours

    def test_streak_computation(self):
        today = datetime.now(timezone.utc).date()
        m1 = _make_memory(completed=True, route_id="r1")
        m1.completed_at = datetime(today.year, today.month, today.day, tzinfo=timezone.utc)
        pattern = self.engine.analyze([m1])
        assert pattern.streak_current >= 1


# ============================================================
# 4. ActionProfileClassifier
# ============================================================

class TestActionProfileClassifier:
    def setup_method(self):
        self.classifier = ActionProfileClassifier()

    def test_cold_start_returns_hesitant(self):
        pattern = BehaviorPattern(total_routes_viewed=0)
        assert self.classifier.classify(pattern) == ActionArchetype.HESITANT

    def test_low_action(self):
        pattern = BehaviorPattern(
            total_routes_viewed=10,
            accept_rate=0.2,
            completion_rate=0.3,
        )
        assert self.classifier.classify(pattern) == ActionArchetype.LOW_ACTION

    def test_hesitant(self):
        pattern = BehaviorPattern(
            total_routes_viewed=10,
            accept_rate=0.45,
            completion_rate=0.7,
        )
        assert self.classifier.classify(pattern) == ActionArchetype.HESITANT

    def test_explorer(self):
        pattern = BehaviorPattern(
            total_routes_viewed=10,
            accept_rate=0.8,
            completion_rate=0.4,
        )
        assert self.classifier.classify(pattern) == ActionArchetype.EXPLORER

    def test_executor(self):
        pattern = BehaviorPattern(
            total_routes_viewed=10,
            accept_rate=0.9,
            completion_rate=0.85,
        )
        assert self.classifier.classify(pattern) == ActionArchetype.EXECUTOR

    def test_boundary_accept_rate_06(self):
        # accept_rate = 0.6 falls into HESITANT (<= 0.6)
        pattern = BehaviorPattern(
            total_routes_viewed=10,
            accept_rate=0.6,
            completion_rate=0.5,
        )
        assert self.classifier.classify(pattern) == ActionArchetype.HESITANT

    def test_boundary_accept_rate_06_completion_06(self):
        # accept_rate = 0.6, completion_rate = 0.6 → HESITANT (ar <= 0.6)
        pattern = BehaviorPattern(
            total_routes_viewed=10,
            accept_rate=0.6,
            completion_rate=0.6,
        )
        assert self.classifier.classify(pattern) == ActionArchetype.HESITANT

    def test_build_profile(self):
        pattern = BehaviorPattern(
            total_routes_viewed=10,
            accept_rate=0.9,
            completion_rate=0.8,
            start_rate=0.95,
        )
        profile = self.classifier.build_profile("user1", pattern)
        assert profile.user_id == "user1"
        assert profile.archetype == ActionArchetype.EXECUTOR
        assert profile.classified_at is not None


# ============================================================
# 5. RouteOptimizationConfig
# ============================================================

class TestRouteOptimizationConfig:
    def test_default_config(self):
        config = RouteOptimizationConfig()
        assert config.quality_weight == 0.6
        assert config.departure_weight == 0.4
        assert config.action_intelligence_enabled is False

    def test_custom_weights(self):
        config = RouteOptimizationConfig(quality_weight=0.7, departure_weight=0.3)
        assert config.quality_weight == 0.7

    def test_invalid_weights_sum(self):
        with pytest.raises(ValueError, match="must equal 1.0"):
            RouteOptimizationConfig(quality_weight=0.8, departure_weight=0.3)


# ============================================================
# 6. Model sanity checks
# ============================================================

class TestModels:
    def test_action_archetype_values(self):
        assert ActionArchetype.LOW_ACTION.value == "low_action"
        assert ActionArchetype.HESITANT.value == "hesitant"
        assert ActionArchetype.EXPLORER.value == "explorer"
        assert ActionArchetype.EXECUTOR.value == "executor"

    def test_route_memory_defaults(self):
        rm = RouteMemory(user_id="1", route_id="r1")
        assert rm.completion_rate == 0.0
        assert rm.abandoned_at is None
        assert rm.feedback_score is None

    def test_behavior_pattern_defaults(self):
        bp = BehaviorPattern()
        assert bp.total_routes_viewed == 0
        assert bp.streak_current == 0

    def test_prediction_context_defaults(self):
        ctx = PredictionContext()
        assert ctx.stop_count == 3
        assert ctx.emotion_scene_match == 0.5
        assert ctx.weather is None

    def test_action_success_score_all_zero(self):
        score = ActionSuccessScore(
            accept_rate=0.0,
            start_rate=0.0,
            completion_rate=0.0,
            repeat_rate=0.0,
            avg_stay_duration=0.0,
            avg_feedback_score=0.0,
        )
        assert score.final_score == 0.0

    def test_action_success_score_all_one(self):
        score = ActionSuccessScore(
            accept_rate=1.0,
            start_rate=1.0,
            completion_rate=1.0,
            repeat_rate=1.0,
            avg_stay_duration=1.0,
            avg_feedback_score=1.0,
        )
        assert score.final_score == 1.0
