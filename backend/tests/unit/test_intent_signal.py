"""Tests for IntentSignal — V2 intent detection with confidence."""

import pytest

from app.schemas.action_intent import ActionIntentType
from app.services.behavior.intent_detector import detect_intent_signal


class TestStrongSignals:
    """Explicit intent patterns → high confidence."""

    def test_strong_go_out(self):
        signal = detect_intent_signal("想出去透透气")
        assert signal.intent_type == ActionIntentType.GO_OUT
        assert signal.confidence == 0.95
        assert signal.ambivalence == 0.0
        assert len(signal.matched_patterns) > 0

    def test_strong_stay(self):
        signal = detect_intent_signal("不想出门")
        assert signal.intent_type == ActionIntentType.STAY
        assert signal.confidence == 0.95

    def test_strong_stay_negation_priority(self):
        signal = detect_intent_signal("不想出去走走")
        assert signal.intent_type == ActionIntentType.STAY
        assert signal.confidence == 0.95

    def test_strong_go_out_variants(self):
        for text in ("想透气", "想出门", "想走走", "想拍照", "想换个地方"):
            signal = detect_intent_signal(text)
            assert signal.intent_type == ActionIntentType.GO_OUT, f"'{text}' should be GO_OUT"
            assert signal.confidence == 0.95

    def test_strong_stay_variants(self):
        for text in ("想躺着", "不想动", "想待着", "想回家"):
            signal = detect_intent_signal(text)
            assert signal.intent_type == ActionIntentType.STAY, f"'{text}' should be STAY"
            assert signal.confidence == 0.95


class TestWeakSignals:
    """Hedged language → low confidence."""

    def test_weak_go_out(self):
        signal = detect_intent_signal("好像想出去走走")
        assert signal.intent_type == ActionIntentType.GO_OUT
        assert signal.confidence == 0.55

    def test_weak_stay(self):
        signal = detect_intent_signal("有点不太想动")
        assert signal.intent_type == ActionIntentType.STAY
        assert signal.confidence == 0.55

    def test_weak_go_out_variants(self):
        for text in ("有点想走走", "可能想出门"):
            signal = detect_intent_signal(text)
            assert signal.intent_type == ActionIntentType.GO_OUT, f"'{text}' should be weak GO_OUT"
            assert signal.confidence == 0.55

    def test_weak_stay_variants(self):
        for text in ("好像不太想出去", "大概不想出门"):
            signal = detect_intent_signal(text)
            assert signal.intent_type == ActionIntentType.STAY, f"'{text}' should be weak STAY"
            assert signal.confidence == 0.55


class TestAmbivalence:
    """Conflicting signals → high ambivalence."""

    def test_explicit_ambivalence(self):
        signal = detect_intent_signal("不知道要不要出去")
        assert signal.intent_type == ActionIntentType.UNKNOWN
        assert signal.ambivalence >= 0.6

    def test_mixed_signals(self):
        signal = detect_intent_signal("想出去但不想动")
        assert signal.ambivalence >= 0.8
        # Ambivalent → intent_type is STAY (negation priority) but detected via ambivalence path
        assert signal.intent_type in (ActionIntentType.STAY, ActionIntentType.UNKNOWN)

    def test_conflict_markers(self):
        for text in ("有点矛盾", "纠结"):
            signal = detect_intent_signal(text)
            assert signal.ambivalence >= 0.6, f"'{text}' should be ambivalent"


class TestUnknown:
    """No intent signal → UNKNOWN."""

    def test_empty_input(self):
        signal = detect_intent_signal("")
        assert signal.intent_type == ActionIntentType.UNKNOWN
        assert signal.confidence == 0.0

    def test_no_intent_keywords(self):
        signal = detect_intent_signal("今天心情不太好")
        assert signal.intent_type == ActionIntentType.UNKNOWN
        assert signal.confidence == 0.0

    def test_emotion_only(self):
        signal = detect_intent_signal("好无聊啊")
        assert signal.intent_type == ActionIntentType.UNKNOWN


class TestBackwardCompatibility:
    """IntentSignal properties mirror ActionIntent interface."""

    def test_detected_property(self):
        signal = detect_intent_signal("想出去")
        assert signal.detected is True

    def test_detected_false_for_unknown(self):
        signal = detect_intent_signal("今天有点烦")
        assert signal.detected is False

    def test_is_strong(self):
        signal = detect_intent_signal("想出去")
        assert signal.is_strong is True

    def test_is_weak(self):
        signal = detect_intent_signal("好像想出去")
        assert signal.is_weak is True

    def test_is_ambivalent(self):
        signal = detect_intent_signal("不知道要不要出去")
        assert signal.is_ambivalent is True
