"""Integration tests for Retention Behavioral Loop.

Tests the cold-start flow, retention funnel events, and continuation prompt.
Phase: Product Validation + Ignition
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.schemas.behavior import BehaviorProbability, PolicyDecision, InterventionProfile
from app.services.behavior.behavior_aggregator import compute_state
from app.services.behavior.policy_engine import select_policy
from app.services.behavior.intervention_dial import calibrate
from app.services.behavior.policy_registry import POLICIES, STATE_POLICY_RULES, STATE_PRESSURE_CEILING


# ---------------------------------------------------------------------------
# Task 7.1: Cold-start flow tests
# ---------------------------------------------------------------------------

class TestColdStartFlow:
    """Test first-session cold-start behavior."""

    def test_first_session_state_in_registry(self):
        """first_session state exists in STATE_PRESSURE_CEILING."""
        assert "first_session" in STATE_PRESSURE_CEILING
        assert STATE_PRESSURE_CEILING["first_session"] == 0.3

    def test_first_contact_policy_exists(self):
        """first_contact policy is defined in POLICIES."""
        assert "first_contact" in POLICIES
        assert POLICIES["first_contact"].max_recommendations == 1
        assert POLICIES["first_contact"].motivation_style == "warm_presence"

    def test_first_session_maps_to_first_contact(self):
        """first_session state maps to first_contact policy in STATE_POLICY_RULES."""
        matching_rules = [
            (state, p_min, p_max, policy)
            for state, p_min, p_max, policy in STATE_POLICY_RULES
            if state == "first_session"
        ]
        assert len(matching_rules) == 1
        assert matching_rules[0][3] == "first_contact"

    def test_select_policy_first_session(self):
        """PolicyEngine selects first_contact for first_session state."""
        prob = BehaviorProbability(p_go_out=0.5, signal_quality="cold_start", confidence=0.3)
        decision = select_policy(
            probability=prob,
            behavior_state="first_session",
            momentum=0.0,
            trajectory=None,
            experiment_variant=None,
            experiment_policy_override=None,
            emotion_valence=0.0,
        )
        assert decision.policy == "first_contact"
        assert decision.policy_source == "rule"

    def test_first_contact_intervention_profile(self):
        """InterventionDial produces correct profile for first_contact policy."""
        policy = PolicyDecision(
            policy="first_contact",
            strength=0.5,
            reasoning="test",
            policy_source="rule",
        )
        profile = calibrate(
            policy=policy,
            behavior_state="first_session",
            fatigue_level=0.0,
            emotion_intensity=0.5,
            emotion_valence=0.0,
        )
        assert profile.policy == "first_contact"
        assert profile.info_density == 1
        assert profile.empathy_weight == 0.8
        assert profile.action_weight == 0.2
        assert profile.pressure_ceiling == 0.3

    def test_fourth_session_reverts_to_normal(self):
        """Session 4+ uses normal policy rules (not first_contact)."""
        prob = BehaviorProbability(p_go_out=0.5, signal_quality="low", confidence=0.5)
        decision = select_policy(
            probability=prob,
            behavior_state="resistant",
            momentum=0.0,
            trajectory=None,
            experiment_variant=None,
            experiment_policy_override=None,
            emotion_valence=0.0,
        )
        # Should NOT be first_contact
        assert decision.policy != "first_contact"

    def test_first_session_state_order(self):
        """first_session is in the STATE_ORDER list."""
        from app.services.behavior.behavior_aggregator import STATE_ORDER
        assert "first_session" in STATE_ORDER
        assert STATE_ORDER[0] == "first_session"

    def test_compute_state_returns_resistant_for_empty_feedbacks(self):
        """compute_state returns resistant for empty feedbacks (no session_count override)."""
        assert compute_state([]) == "resistant"


# ---------------------------------------------------------------------------
# Task 7.2: Retention funnel event tests
# ---------------------------------------------------------------------------

class TestRetentionFunnelEvents:
    """Test retention funnel event types and recording."""

    def test_new_event_types_in_whitelist(self):
        """New event types are in the VALID_EVENT_TYPES whitelist."""
        from app.services.behavior_event_service import VALID_EVENT_TYPES
        assert "session_started" in VALID_EVENT_TYPES
        assert "feedback_tapped" in VALID_EVENT_TYPES
        assert "return_session" in VALID_EVENT_TYPES

    def test_funnel_router_registered(self):
        """Funnel router is registered in the API v1 router."""
        from app.api.v1 import router
        route_paths = [route.path for route in router.routes]
        assert any("funnel" in path for path in route_paths)


# ---------------------------------------------------------------------------
# Task 7.3: Continuation prompt tests
# ---------------------------------------------------------------------------

class TestContinuationPrompt:
    """Test continuation prompt generation logic."""

    def test_analyze_response_has_continuation_prompt(self):
        """AnalyzeResponse schema includes continuation_prompt field."""
        from app.schemas.session import AnalyzeResponse
        fields = AnalyzeResponse.model_fields
        assert "continuation_prompt" in fields

    def test_recommendation_item_has_cold_start_note(self):
        """RecommendationItemResponse schema includes cold_start_note field."""
        from app.schemas.session import RecommendationItemResponse
        fields = RecommendationItemResponse.model_fields
        assert "cold_start_note" in fields

    def test_continuation_prompt_defaults_to_none(self):
        """continuation_prompt defaults to None when not provided."""
        from app.schemas.session import AnalyzeResponse
        resp = AnalyzeResponse(
            session_id="test",
            emotion_analysis={"primary_emotion": "tired", "intensity": 5, "confidence": 0.8},
            recommendations=[],
            motivation_message="test",
        )
        assert resp.continuation_prompt is None

    def test_cold_start_note_defaults_to_none(self):
        """cold_start_note defaults to None when not provided."""
        from app.schemas.session import RecommendationItemResponse
        item = RecommendationItemResponse(
            title="test",
            description="test",
            reason="test",
            location_name="test",
            activity_type="test",
            estimated_time="30min",
            motivation_message="test",
        )
        assert item.cold_start_note is None
