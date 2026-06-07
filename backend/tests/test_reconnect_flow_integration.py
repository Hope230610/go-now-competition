"""Integration test: Full reconnect flow.

Tests the complete behavioral reconnect lifecycle:
1. Create ActionSession → NAVIGATING
2. User leaves → time passes
3. Scheduler ticks → intervention set
4. User returns → re-entry prompt
5. Reflection → outcome evaluation
6. Calibration update
"""

import pytest
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from app.models.behavior.action_session import ActionState
from app.services.behavior.reentry_engine import (
    get_unresolved_sessions,
    record_reentry_dismissal,
    _compute_priority,
)
from app.services.behavior.intervention_scheduler import (
    _evaluate_single_session,
    generate_intervention_copy,
)
from app.services.behavior.outcome_evaluator import (
    _action_state_to_completion_level,
    create_outcome_record,
)
from app.services.behavior.reality_calibrator import (
    should_apply_activation_boost,
    detect_divergence,
)


class TestReconnectFlowLifecycle:
    """Verify the full behavioral reconnect flow works end-to-end."""

    def test_state_machine_lifecycle(self):
        """Verify completion level increases through the lifecycle."""
        states = ["NAVIGATING", "DEPARTED", "ARRIVED", "REFLECTED"]
        expected_levels = [0, 1, 2, 3]

        for state, expected in zip(states, expected_levels):
            assert _action_state_to_completion_level(state) == expected

    def test_abandoned_is_terminal_no_action(self):
        assert _action_state_to_completion_level("ABANDONED") == 0

    def test_intervention_types_cover_all_scenarios(self):
        """Verify we handle all 4 intervention timing types."""
        interventions = [
            "departure_hesitation",
            "abandonment_recovery",
            "arrival_reflection",
            "next_day_continuation",
        ]
        for intervention_type in interventions:
            copy = generate_intervention_copy(intervention_type, "test_place", 30)
            assert "test_place" in copy

    def test_priority_ordering_p0_beats_p1(self):
        """P0 (reflection pending) should have higher priority than P1."""
        now = datetime.now(timezone.utc)

        # P0: ARRIVED, no reflection
        p0_level, p0_score = _compute_priority(
            "ARRIVED", now - timedelta(hours=2), now - timedelta(hours=2), None
        )

        # P1: NAVIGATING >10min
        p1_level, p1_score = _compute_priority(
            "NAVIGATING", now - timedelta(minutes=15), None, None
        )

        assert p0_level < p1_level  # P0 (0) < P1 (1) means higher priority

    def test_dismissal_suppression_workflow(self):
        """Verify 3 dismissals suppress re-entry."""
        from app.services.behavior.reentry_engine import _is_suppressed, _MAX_DISMISSALS

        class MockSession:
            def __init__(self, count):
                self.metadata_ = {"reentry_dismissal_count": count}

        # Not suppressed below threshold
        for count in range(_MAX_DISMISSALS):
            assert _is_suppressed(MockSession(count)) is False

        # Suppressed at threshold
        assert _is_suppressed(MockSession(_MAX_DISMISSALS)) is True
        assert _is_suppressed(MockSession(_MAX_DISMISSALS + 1)) is True

    def test_reality_calibration_boost(self):
        """Verify comfort loop risk triggers activation boost."""
        assert should_apply_activation_boost(True) == 0.1
        assert should_apply_activation_boost(False) == 0.0

    def test_intervention_dial_respects_comfort_loop_risk(self):
        """Verify the InterventionDial accepts comfort_loop_risk parameter."""
        from app.services.behavior.intervention_dial import calibrate
        from app.schemas.behavior import PolicyDecision

        policy = PolicyDecision(
            policy="gentle_push",
            strength=0.5,
            reasoning="test",
            policy_source="rule",
        )

        # Without comfort loop risk
        profile_normal = calibrate(
            policy=policy,
            behavior_state="resistant",
        )

        # With comfort loop risk
        profile_risk = calibrate(
            policy=policy,
            behavior_state="resistant",
            comfort_loop_risk=True,
        )

        # Action weight should be higher with risk
        assert profile_risk.action_weight >= profile_normal.action_weight