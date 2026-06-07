"""Tests for ExplainabilityAssembler — P3-A explainability wire-up."""

from __future__ import annotations

import pytest
from dataclasses import dataclass

from app.services.explainability_assembler import ExplainabilityAssembler, ExplainabilityData


# --- Mock data structures matching pipeline output shapes ---


@dataclass
class MockPsychologicalNeed:
    primary: str = "recovery"
    secondary: str | None = None
    reasoning: str = "你当前状态需要安静恢复"


@dataclass
class MockBehaviorTendency:
    type: str = "withdrawal"
    reasoning: str = "倾向于独处"


@dataclass
class MockInterventionStrategy:
    strategy_id: str = "low_pressure_activation"
    description: str = "低压力激活"
    behavior_goal: str = "在不增加压力的前提下，帮助你迈出一小步"
    constraints: dict = None

    def __post_init__(self):
        if self.constraints is None:
            self.constraints = {}


@dataclass
class MockCognitiveResolution:
    cognitive_attributes: object = None
    psychological_need: object = None
    behavior_tendency: object = None
    intervention_strategy: object = None
    recommendation_constraints: object = None
    schema_version: str = "cognitive_v1"

    def __post_init__(self):
        if self.psychological_need is None:
            self.psychological_need = MockPsychologicalNeed()
        if self.behavior_tendency is None:
            self.behavior_tendency = MockBehaviorTendency()
        if self.intervention_strategy is None:
            self.intervention_strategy = MockInterventionStrategy()


@dataclass
class MockDimensionScore:
    dimension: str = "stimulation"
    archetype_value: str = "low"
    target_range: list = None
    points: int = 5
    match_type: str = "exact"

    def __post_init__(self):
        if self.target_range is None:
            self.target_range = ["minimal", "low"]


@dataclass
class MockScoredArchetype:
    archetype_id: str = "quiet_cafe"
    archetype_name_zh: str = "安静咖啡馆"
    total_score: int = 25
    dimension_scores: list = None
    tags: list = None
    invariant_violated: bool = False
    violation_reason: str | None = None

    def __post_init__(self):
        if self.dimension_scores is None:
            self.dimension_scores = [MockDimensionScore()]


@dataclass
class MockSpaceMatching:
    space_requirements: object = None
    ranked_archetypes: list = None
    matching_rules_applied: list = None
    invariant_checks: list = None
    schema_version: str = "v1"

    def __post_init__(self):
        if self.ranked_archetypes is None:
            self.ranked_archetypes = [MockScoredArchetype()]


@dataclass
class MockEmotionAnalysis:
    primary_emotion: str = "疲惫"
    secondary_emotion: str | None = None
    intensity: int = 6
    valence: float = -0.3
    arousal: float = 0.4
    raw_labels_matched: list = None
    confidence: float = 0.85
    schema_version: str = "v1"

    def __post_init__(self):
        if self.raw_labels_matched is None:
            self.raw_labels_matched = ["疲惫", "压力"]


# --- Tests ---


class TestExplainabilityAssembler:
    def setup_method(self):
        self.assembler = ExplainabilityAssembler()

    def test_assemble_with_all_data(self):
        data = self.assembler.assemble(
            cognitive_resolution=MockCognitiveResolution(),
            space_matching=MockSpaceMatching(),
            constraint_violations=[],
            emotion_analysis=MockEmotionAnalysis(),
        )
        assert data is not None
        assert isinstance(data, ExplainabilityData)
        assert "安静" in data.psychological_need
        assert "压力" in data.behavior_goal or "迈出" in data.behavior_goal
        assert "安静咖啡馆" in data.why_this_scene
        assert "压力" in data.why_low_pressure or "压力" in data.psychological_need
        assert "恢复" in data.expected_emotional_shift or "放松" in data.expected_emotional_shift

    def test_assemble_returns_none_without_cognitive_resolution(self):
        data = self.assembler.assemble(
            cognitive_resolution=None,
            space_matching=MockSpaceMatching(),
            constraint_violations=[],
            emotion_analysis=MockEmotionAnalysis(),
        )
        assert data is None

    def test_assemble_returns_none_without_emotion_analysis(self):
        data = self.assembler.assemble(
            cognitive_resolution=MockCognitiveResolution(),
            space_matching=MockSpaceMatching(),
            constraint_violations=[],
            emotion_analysis=None,
        )
        assert data is None

    def test_assemble_without_space_matching(self):
        data = self.assembler.assemble(
            cognitive_resolution=MockCognitiveResolution(),
            space_matching=None,
            constraint_violations=[],
            emotion_analysis=MockEmotionAnalysis(),
        )
        assert data is not None
        assert "空间需求" in data.why_this_scene

    def test_to_record_fields(self):
        data = ExplainabilityData(
            psychological_need="你需要安静",
            behavior_goal="帮助你放松",
            why_this_scene="咖啡馆匹配你的需求",
            why_low_pressure="已排除高压力选项",
            expected_emotional_shift="希望你逐渐放松",
        )
        fields = self.assembler.to_record_fields(data)
        assert fields["emotion_reasoning"] == "你需要安静"
        assert fields["scenario_reasoning"] == "咖啡馆匹配你的需求"
        assert fields["emotion_match_detail"]["psychological_need"] == "你需要安静"
        assert fields["emotion_match_detail"]["behavior_goal"] == "帮助你放松"
        assert fields["scenario_match_detail"]["why_this_scene"] == "咖啡馆匹配你的需求"
        assert fields["scenario_match_detail"]["why_low_pressure"] == "已排除高压力选项"

    def test_to_response_dict(self):
        data = ExplainabilityData(
            psychological_need="你需要安静",
            behavior_goal="帮助你放松",
            why_this_scene="咖啡馆匹配你的需求",
            why_low_pressure="已排除高压力选项",
            expected_emotional_shift="希望你逐渐放松",
        )
        resp = self.assembler.to_response_dict(data)
        assert resp["psychological_need"] == "你需要安静"
        assert resp["behavior_goal"] == "帮助你放松"
        assert resp["why_this_scene"] == "咖啡馆匹配你的需求"
        assert resp["why_low_pressure"] == "已排除高压力选项"
        assert resp["expected_emotional_shift"] == "希望你逐渐放松"

    def test_psychological_need_mapping(self):
        cr = MockCognitiveResolution()
        cr.psychological_need = MockPsychologicalNeed(primary="connection")
        data = self.assembler.assemble(
            cognitive_resolution=cr,
            emotion_analysis=MockEmotionAnalysis(),
        )
        assert data is not None
        assert "陪伴" in data.psychological_need

    def test_expected_shift_negative_valence(self):
        ea = MockEmotionAnalysis(valence=-0.6)
        data = self.assembler.assemble(
            cognitive_resolution=MockCognitiveResolution(),
            emotion_analysis=ea,
        )
        assert data is not None
        assert "低落" in data.expected_emotional_shift or "恢复平静" in data.expected_emotional_shift

    def test_expected_shift_high_intensity(self):
        ea = MockEmotionAnalysis(valence=-0.1, intensity=8)
        data = self.assembler.assemble(
            cognitive_resolution=MockCognitiveResolution(),
            emotion_analysis=ea,
        )
        assert data is not None
        assert "强烈" in data.expected_emotional_shift or "缓解" in data.expected_emotional_shift

    def test_soft_constraint_violations_in_why_low_pressure(self):
        violations = [
            {"constraint_type": "soft", "reason": "夜间外出需谨慎", "severity": "medium"},
            {"constraint_type": "hard", "reason": "超过营业时间", "severity": "critical"},
        ]
        data = self.assembler.assemble(
            cognitive_resolution=MockCognitiveResolution(),
            constraint_violations=violations,
            emotion_analysis=MockEmotionAnalysis(),
        )
        assert data is not None
        assert "夜间外出需谨慎" in data.why_low_pressure

    def test_no_soft_violations_default_message(self):
        data = self.assembler.assemble(
            cognitive_resolution=MockCognitiveResolution(),
            constraint_violations=[],
            emotion_analysis=MockEmotionAnalysis(),
        )
        assert data is not None
        assert "压力" in data.why_low_pressure

    def test_dataclass_is_frozen(self):
        data = ExplainabilityData(
            psychological_need="test",
            behavior_goal="test",
            why_this_scene="test",
            why_low_pressure="test",
            expected_emotional_shift="test",
        )
        with pytest.raises(AttributeError):
            data.psychological_need = "changed"
