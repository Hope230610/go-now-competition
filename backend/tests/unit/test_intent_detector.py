"""Unit tests for Action Intent Detector V1."""

import pytest

from app.schemas.action_intent import ActionIntentType
from app.services.behavior.intent_detector import detect_action_intent


class TestGoOutDetection:
    """GO_OUT intent: user explicitly expresses desire to go out."""

    @pytest.mark.parametrize(
        "text",
        [
            "想出去透透气",
            "想出去走走",
            "想走走",
            "想透气",
            "出去透透气",
            "想出门",
            "出去转转",
            "出去逛逛",
            "想拍照",
            "想散心",
            "想换个地方待着",
            "想出去走一走",
            "想去公园看看",
            "想溜达",
            "心情很差，想出去走走",
        ],
    )
    def test_go_out_patterns(self, text):
        result = detect_action_intent(text)
        assert result.detected is True
        assert result.intent_type == ActionIntentType.GO_OUT
        assert result.matched_pattern is not None


class TestStayDetection:
    """STAY intent: user explicitly expresses desire to stay."""

    @pytest.mark.parametrize(
        "text",
        [
            "不想出去",
            "不想出门",
            "哪也不想去",
            "哪都不想去",
            "想躺着",
            "不想动",
            "想待着",
            "想回家",
            "今天就想待着",
        ],
    )
    def test_stay_patterns(self, text):
        result = detect_action_intent(text)
        assert result.detected is True
        assert result.intent_type == ActionIntentType.STAY
        assert result.matched_pattern is not None


class TestNegativePriority:
    """STAY patterns must take priority over GO_OUT patterns."""

    def test_negation_wins_over_go_out(self):
        # "不想出去走走" contains both STAY ("不想出去") and GO_OUT ("想走走")
        result = detect_action_intent("不想出去走走")
        assert result.intent_type == ActionIntentType.STAY
        assert result.matched_pattern == "不想出去"

    def test_negation_wins_over_explore(self):
        result = detect_action_intent("不想出去逛逛")
        assert result.intent_type == ActionIntentType.STAY


class TestUnknownDetection:
    """UNKNOWN: no explicit intent expressed."""

    @pytest.mark.parametrize(
        "text",
        [
            "今天有点烦",
            "好无聊",
            "有点累",
            "不知道干嘛",
            "心情不好",
            "工作压力好大",
        ],
    )
    def test_no_intent(self, text):
        result = detect_action_intent(text)
        assert result.detected is False
        assert result.intent_type == ActionIntentType.UNKNOWN
        assert result.matched_pattern is None


class TestEdgeCases:
    """Edge cases and boundary conditions."""

    def test_empty_string(self):
        result = detect_action_intent("")
        assert result.detected is False
        assert result.intent_type == ActionIntentType.UNKNOWN

    def test_whitespace_only(self):
        result = detect_action_intent("   ")
        assert result.detected is False
        assert result.intent_type == ActionIntentType.UNKNOWN

    def test_long_text_with_intent(self):
        result = detect_action_intent(
            "今天工作特别累，被领导骂了一顿，心情特别差，想出去透透气换个心情"
        )
        assert result.intent_type == ActionIntentType.GO_OUT

    def test_long_text_without_intent(self):
        result = detect_action_intent(
            "今天工作特别累，被领导骂了一顿，心情特别差，不知道该怎么办"
        )
        assert result.intent_type == ActionIntentType.UNKNOWN

    def test_mixed_emotion_and_intent(self):
        # Emotion is negative, but intent is go_out — intent should still be detected
        result = detect_action_intent("很难受，想出去走走")
        assert result.intent_type == ActionIntentType.GO_OUT

    def test_go_out_pattern_none_for_unknown(self):
        result = detect_action_intent("随便聊聊")
        assert result.matched_pattern is None
