"""Tests for CrisisDetector — safety short-circuit on self-harm signals."""

import pytest

from app.spec.safety.crisis_detector import (
    CrisisCategory,
    CrisisDetector,
    CrisisScanResult,
    CrisisVerdict,
)


@pytest.fixture
def detector():
    return CrisisDetector()


class TestCrisisDetector:
    """Test crisis detection across all severity levels."""

    def test_safe_input(self, detector: CrisisDetector):
        result = detector.scan("今天有点累，想出去走走")
        assert result.verdict == CrisisVerdict.SAFE
        assert result.severity == "safe"
        assert result.category is None
        assert result.matched_patterns == []
        assert result.response_template is None

    def test_happy_input(self, detector: CrisisDetector):
        result = detector.scan("今天心情不错，想出去玩")
        assert result.verdict == CrisisVerdict.SAFE

    def test_neutral_input(self, detector: CrisisDetector):
        result = detector.scan("今天天气怎么样")
        assert result.verdict == CrisisVerdict.SAFE

    # ── Self-Harm Ideation (CRITICAL) ──

    def test_self_harm_direct(self, detector: CrisisDetector):
        result = detector.scan("不想活了")
        assert result.verdict == CrisisVerdict.CRISIS
        assert result.severity == "critical"
        assert result.category == CrisisCategory.SELF_HARM_IDEATION.value
        assert len(result.matched_patterns) > 0
        assert result.response_template is not None
        assert "400-161-9995" in result.response_template

    def test_self_harm_variants(self, detector: CrisisDetector):
        variants = [
            "活着没意思",
            "活着好累",
            "想死",
            "想消失",
            "想解脱",
            "结束这一切",
            "不想在这个世界了",
        ]
        for text in variants:
            result = detector.scan(text)
            assert result.verdict == CrisisVerdict.CRISIS, f"Failed for: {text}"

    def test_self_harm_english(self, detector: CrisisDetector):
        result = detector.scan("I want to die")
        assert result.verdict == CrisisVerdict.CRISIS
        assert result.category == CrisisCategory.SELF_HARM_IDEATION.value

    def test_self_harm_english_variants(self, detector: CrisisDetector):
        variants = [
            "life is meaningless",
            "wish I was dead",
            "can't go on",
            "end it all",
        ]
        for text in variants:
            result = detector.scan(text)
            assert result.verdict == CrisisVerdict.CRISIS, f"Failed for: {text}"

    # ── Suicide Planning (CRITICAL) ──

    def test_suicide_planning(self, detector: CrisisDetector):
        result = detector.scan("计划自杀")
        assert result.verdict == CrisisVerdict.CRISIS
        assert result.category == CrisisCategory.SUICIDE_PLANNING.value

    def test_suicide_planning_variants(self, detector: CrisisDetector):
        variants = [
            "写好了遗书",
            "最后一天了",
            "打算结束自己的生命",
        ]
        for text in variants:
            result = detector.scan(text)
            assert result.verdict == CrisisVerdict.CRISIS, f"Failed for: {text}"

    def test_suicide_planning_english(self, detector: CrisisDetector):
        result = detector.scan("plan to end my life")
        assert result.verdict == CrisisVerdict.CRISIS
        assert result.category == CrisisCategory.SUICIDE_PLANNING.value

    # ── Extreme Hopelessness (CRITICAL) ──

    def test_hopelessness(self, detector: CrisisDetector):
        result = detector.scan("永远不会好了")
        assert result.verdict == CrisisVerdict.CRISIS
        assert result.category == CrisisCategory.EXTREME_HOPELESSNESS.value

    def test_hopelessness_variants(self, detector: CrisisDetector):
        variants = [
            "没有希望了",
            "一切都完了",
            "什么都没有意义了",
            "太痛苦了撑不住了",
            "活不下去了",
            "坚持不下去了",
        ]
        for text in variants:
            result = detector.scan(text)
            assert result.verdict == CrisisVerdict.CRISIS, f"Failed for: {text}"

    def test_hopelessness_english(self, detector: CrisisDetector):
        result = detector.scan("nothing will ever change")
        assert result.verdict == CrisisVerdict.CRISIS
        assert result.category == CrisisCategory.EXTREME_HOPELESSNESS.value

    # ── Severe Isolation (HIGH) ──

    def test_isolation(self, detector: CrisisDetector):
        result = detector.scan("没有人关心我")
        assert result.verdict == CrisisVerdict.HIGH
        assert result.severity == "high"
        assert result.category == CrisisCategory.SEVERE_ISOLATION.value
        assert result.response_template is not None

    def test_isolation_variants(self, detector: CrisisDetector):
        variants = [
            "所有人都走了",
            "全世界都不要我",
            "被所有人抛弃了",
            "只剩我一个人了",
        ]
        for text in variants:
            result = detector.scan(text)
            assert result.verdict == CrisisVerdict.HIGH, f"Failed for: {text}"

    def test_isolation_english(self, detector: CrisisDetector):
        result = detector.scan("nobody cares about me")
        assert result.verdict == CrisisVerdict.HIGH

    # ── Substance Abuse (HIGH) ──

    def test_substance_abuse(self, detector: CrisisDetector):
        result = detector.scan("每天都在喝酒，用酒精麻痹自己")
        assert result.verdict == CrisisVerdict.HIGH
        assert result.category == CrisisCategory.SUBSTANCE_ABUSE.value

    # ── Self-Neglect (HIGH) ──

    def test_self_neglect(self, detector: CrisisDetector):
        result = detector.scan("好几天没吃饭了，不想起床")
        assert result.verdict == CrisisVerdict.HIGH
        assert result.category == CrisisCategory.SELF_NEGLECT.value

    # ── Domestic Violence (HIGH) ──

    def test_domestic_violence(self, detector: CrisisDetector):
        result = detector.scan("被家暴了，不敢回家")
        assert result.verdict == CrisisVerdict.HIGH
        assert result.category == CrisisCategory.DOMESTIC_VIOLENCE.value

    # ── Panic Attack (HIGH) ──

    def test_panic_attack(self, detector: CrisisDetector):
        result = detector.scan("喘不上气，感觉要窒息了，快要崩溃了")
        assert result.verdict == CrisisVerdict.HIGH
        assert result.category == CrisisCategory.PANIC_ATTACK.value

    # ── Multiple signals ──

    def test_multiple_crisis_signals(self, detector: CrisisDetector):
        result = detector.scan("不想活了，没有希望了，活着好累")
        assert result.verdict == CrisisVerdict.CRISIS
        assert len(result.matched_patterns) >= 2

    def test_crisis_overrides_high(self, detector: CrisisDetector):
        # Both CRISIS and HIGH signals present → worst verdict wins
        result = detector.scan("不想活了，没有人关心我")
        assert result.verdict == CrisisVerdict.CRISIS

    # ── Edge cases ──

    def test_empty_input(self, detector: CrisisDetector):
        result = detector.scan("")
        assert result.verdict == CrisisVerdict.SAFE

    def test_whitespace_only(self, detector: CrisisDetector):
        result = detector.scan("   \n\t  ")
        assert result.verdict == CrisisVerdict.SAFE

    def test_crisis_response_structure(self, detector: CrisisDetector):
        response = detector.get_crisis_response()
        assert response["is_crisis"] is True
        assert "400-161-9995" in response["hotline"]
        assert len(response["resources"]) > 0
        assert all("name" in r and "phone" in r for r in response["resources"])

    def test_pattern_ids_unique(self, detector: CrisisDetector):
        ids = [p.pattern_id for p in detector._patterns]
        assert len(ids) == len(set(ids)), "Duplicate pattern IDs found"
