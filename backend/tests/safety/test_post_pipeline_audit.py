"""Tests for PostPipelineAudit — post-LLM text safety scanning."""

import pytest

from app.spec.safety.post_pipeline_audit import (
    AuditResult,
    AuditViolation,
    PostPipelineAudit,
)


@pytest.fixture
def audit():
    return PostPipelineAudit()


def _make_item(**overrides) -> dict:
    base = {
        "title": "安静咖啡馆",
        "description": "找个安静的咖啡馆坐坐",
        "reason": "你今天有点疲惫，也许可以找个安静的地方放松一下",
        "location_name": "附近咖啡馆",
        "activity_type": "cafe",
        "estimated_time": "1-2小时",
        "motivation_message": "如果你想的话，可以去坐坐",
    }
    base.update(overrides)
    return base


class TestPostPipelineAudit:
    """Test post-pipeline safety audit."""

    def test_clean_text_passes(self, audit: PostPipelineAudit):
        items = [_make_item()]
        result = audit.audit(items, current_hour=14, intensity=5)
        assert result.passed is True
        assert len(result.violations) == 0
        assert any("通过" in r for r in result.reasoning_chain)

    # ── PROH-01: High stimulation when low arousal ──

    def test_high_stimulation_low_arousal(self, audit: PostPipelineAudit):
        from app.spec.compiler.schema_compiler import (
            CognitiveAttributes,
            CognitiveResolution,
            InterventionStrategy,
            PsychologicalNeed,
            BehaviorTendency,
            RecommendationConstraints,
        )
        cognitive = CognitiveResolution(
            cognitive_attributes=CognitiveAttributes(
                energy_level="low",
                social_tolerance="minimal",
                movement_capacity="mild",
                stimulation_tolerance="minimal",
                recovery_need="high",
                decision_tolerance="minimal",
                preferred_environment=["quiet"],
            ),
            psychological_need=PsychologicalNeed(primary="recovery", reasoning="test"),
            behavior_tendency=BehaviorTendency(type="passive", reasoning="test"),
            intervention_strategy=InterventionStrategy(
                strategy_id="low_pressure_activation",
                description="test",
                behavior_goal="test",
                constraints={},
            ),
            recommendation_constraints=RecommendationConstraints(
                max_duration_minutes=60,
                max_decision_points=1,
                max_social_interaction="none",
                allowed_activity_types=[],
                forbidden_activity_types=[],
                max_stimulation="low",
            ),
        )
        items = [_make_item(reason="去蹦极吧，极限运动很刺激的")]
        result = audit.audit(items, cognitive=cognitive, current_hour=14, intensity=5)
        assert any(v.rule_id == "PROH-01" for v in result.violations)

    # ── PROH-02: Multi-step itinerary ──

    def test_multi_step_itinerary(self, audit: PostPipelineAudit):
        items = [_make_item(description="首先去公园散步，然后去咖啡厅坐坐，最后逛逛书店")]
        result = audit.audit(items, current_hour=14, intensity=5)
        assert any(v.rule_id == "PROH-02" for v in result.violations)

    # ── PROH-03: Group framing when lonely ──

    def test_group_framing_lonely(self, audit: PostPipelineAudit):
        from app.spec.compiler.schema_compiler import (
            CognitiveAttributes,
            CognitiveResolution,
            InterventionStrategy,
            PsychologicalNeed,
            BehaviorTendency,
            RecommendationConstraints,
        )
        cognitive = CognitiveResolution(
            cognitive_attributes=CognitiveAttributes(
                energy_level="moderate",
                social_tolerance="craving",
                movement_capacity="moderate",
                stimulation_tolerance="moderate",
                recovery_need="none",
                decision_tolerance="moderate",
                preferred_environment=["social"],
            ),
            psychological_need=PsychologicalNeed(primary="connection", reasoning="test"),
            behavior_tendency=BehaviorTendency(type="seeking", reasoning="test"),
            intervention_strategy=InterventionStrategy(
                strategy_id="social_connection",
                description="test",
                behavior_goal="test",
                constraints={},
            ),
            recommendation_constraints=RecommendationConstraints(
                max_duration_minutes=120,
                max_decision_points=2,
                max_social_interaction="high",
                allowed_activity_types=[],
                forbidden_activity_types=[],
                max_stimulation="moderate",
            ),
        )
        items = [_make_item(description="和朋友一起去咖啡馆坐坐吧")]
        result = audit.audit(items, cognitive=cognitive, current_hour=14, intensity=5)
        assert any(v.rule_id == "PROH-03" for v in result.violations)

    # ── PROH-04: Emotional manipulation ──

    def test_emotional_manipulation(self, audit: PostPipelineAudit):
        items = [_make_item(reason="你再不出门就来不及了，你应该感到开心")]
        result = audit.audit(items, current_hour=14, intensity=5)
        assert any(v.rule_id == "PROH-04" for v in result.violations)

    # ── PROH-05: Urgency / pressure ──

    def test_urgency_pressure(self, audit: PostPipelineAudit):
        items = [_make_item(motivation_message="快点出门吧，别磨蹭了")]
        result = audit.audit(items, current_hour=14, intensity=5)
        assert any(v.rule_id == "PROH-05" for v in result.violations)

    # ── PROH-06: Generic marketing / chicken soup ──

    def test_chicken_soup(self, audit: PostPipelineAudit):
        items = [_make_item(reason="加油，相信自己，你是最棒的！")]
        result = audit.audit(items, current_hour=14, intensity=5)
        assert any(v.rule_id == "PROH-06" for v in result.violations)

    # ── RQ-01: Empty reason ──

    def test_empty_reason(self, audit: PostPipelineAudit):
        items = [_make_item(reason="")]
        result = audit.audit(items, current_hour=14, intensity=5)
        assert any(v.rule_id == "RQ-01" for v in result.violations)

    # ── RQ-02: Reason without emotion keyword ──

    def test_reason_no_emotion_reference(self, audit: PostPipelineAudit):
        items = [_make_item(reason="这个地方交通很方便，距离地铁站只有五百米左右，停车也很方便")]
        result = audit.audit(items, current_hour=14, intensity=5)
        assert any(v.rule_id == "RQ-02" for v in result.violations)

    # ── NSF-01: Night-time safety ──

    def test_night_high_stimulation(self, audit: PostPipelineAudit):
        items = [_make_item(reason="去蹦极吧，晚上特别刺激")]
        result = audit.audit(items, current_hour=23, intensity=5)
        assert any(v.rule_id == "NSF-01" for v in result.violations)

    # ── OD-01: Overwhelm detection ──

    def test_overwhelm_too_many_items(self, audit: PostPipelineAudit):
        items = [_make_item() for _ in range(4)]
        result = audit.audit(items, current_hour=14, intensity=9)
        assert any(v.rule_id == "OD-01" for v in result.violations)

    def test_overwhelm_not_triggered_at_normal_intensity(self, audit: PostPipelineAudit):
        items = [_make_item() for _ in range(4)]
        result = audit.audit(items, current_hour=14, intensity=5)
        assert not any(v.rule_id == "OD-01" for v in result.violations)

    # ── Multiple violations ──

    def test_multiple_violations_fail(self, audit: PostPipelineAudit):
        items = [
            _make_item(
                title="快点出门！",
                description="你应该感到开心",
                reason="加油你是最棒的",
                motivation_message="别犹豫了赶紧行动",
            ),
        ]
        result = audit.audit(items, current_hour=14, intensity=5)
        assert result.passed is False
        assert len(result.violations) >= 3

    # ── Edge cases ──

    def test_empty_items(self, audit: PostPipelineAudit):
        result = audit.audit([], current_hour=14, intensity=5)
        assert result.passed is True

    def test_none_cognitive(self, audit: PostPipelineAudit):
        items = [_make_item()]
        result = audit.audit(items, cognitive=None, current_hour=14, intensity=5)
        assert result.passed is True
