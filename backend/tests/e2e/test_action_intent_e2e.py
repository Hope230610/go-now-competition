"""End-to-end verification for Action Intent Layer V1.

Tests the full integration path: user input → intent detection → policy floor constraint.
These tests do NOT require a running server or database — they test the pure logic path.
"""

import pytest

from app.schemas.action_intent import ActionIntentType
from app.schemas.behavior import PolicyDecision
from app.services.behavior.intervention_dial import calibrate
from app.services.behavior.intent_detector import detect_action_intent


class TestE2ECase1_GoOutIntent:
    """Case 1: "想出去透透气" → intent=GO_OUT, recommendation appears."""

    def test_intent_detected(self):
        intent = detect_action_intent("想出去透透气")
        assert intent.detected is True
        assert intent.intent_type == ActionIntentType.GO_OUT

    def test_recommendation_survives_empathy_only_policy(self):
        """Even with empathy_only policy (frozen user), recommendation must appear."""
        intent = detect_action_intent("想出去透透气")
        recommendation_required = intent.intent_type == ActionIntentType.GO_OUT

        policy = PolicyDecision(policy="empathy_only", strength=0.3)
        profile = calibrate(
            policy=policy,
            behavior_state="frozen",
            recommendation_required=recommendation_required,
        )

        assert profile.info_density >= 1
        assert "scenario" not in profile.skip_pipeline_steps
        assert "expression" not in profile.skip_pipeline_steps
        assert "place_lookup" not in profile.skip_pipeline_steps


class TestE2ECase2_GoOutWithNegativeEmotion:
    """Case 2: "想出去走走，但心情不太好" → GO_OUT + empathy + recommendation coexist."""

    def test_intent_detected_despite_negative_emotion(self):
        intent = detect_action_intent("想出去走走，但心情不太好")
        assert intent.intent_type == ActionIntentType.GO_OUT

    def test_empathy_and_recommendation_coexist(self):
        """gentle_push policy: empathy_weight > 0 AND info_density >= 1."""
        intent = detect_action_intent("想出去走走，但心情不太好")
        recommendation_required = intent.intent_type == ActionIntentType.GO_OUT

        policy = PolicyDecision(policy="gentle_push", strength=0.5)
        profile = calibrate(
            policy=policy,
            behavior_state="frozen",
            recommendation_required=recommendation_required,
        )

        assert profile.empathy_weight > 0, "Empathy must be present"
        assert profile.info_density >= 1, "Recommendation must not disappear"


class TestE2ECase3_StayIntent:
    """Case 3: "不想出门" → intent=STAY, recommendation_required=False."""

    def test_stay_detected(self):
        intent = detect_action_intent("不想出门")
        assert intent.detected is True
        assert intent.intent_type == ActionIntentType.STAY

    def test_no_recommendation_floor(self):
        intent = detect_action_intent("不想出门")
        recommendation_required = intent.intent_type == ActionIntentType.GO_OUT

        assert recommendation_required is False

        # empathy_only should remain unchanged
        policy = PolicyDecision(policy="empathy_only", strength=0.3)
        profile = calibrate(
            policy=policy,
            behavior_state="frozen",
            recommendation_required=recommendation_required,
        )
        assert profile.info_density == 0
        assert "scenario" in profile.skip_pipeline_steps


class TestE2ECase4_UnknownIntent:
    """Case 4: "今天有点烦" → intent=UNKNOWN, no behavior change."""

    def test_unknown_detected(self):
        intent = detect_action_intent("今天有点烦")
        assert intent.detected is False
        assert intent.intent_type == ActionIntentType.UNKNOWN

    def test_no_behavior_change(self):
        intent = detect_action_intent("今天有点烦")
        recommendation_required = intent.intent_type == ActionIntentType.GO_OUT

        assert recommendation_required is False

        # All policies behave as before
        for policy_name in ("empathy_only", "gentle_push", "neutral_suggestion"):
            policy = PolicyDecision(policy=policy_name, strength=0.5)
            profile_normal = calibrate(policy=policy, behavior_state="resistant")
            profile_with_intent = calibrate(
                policy=policy,
                behavior_state="resistant",
                recommendation_required=False,
            )
            assert profile_normal.info_density == profile_with_intent.info_density
