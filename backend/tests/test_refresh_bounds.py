"""Tests for BoundedUpdateProcessor — safety bounds on adaptive state updates.

Tests delta clamping, damping factor application, cold-start ramp,
identity confidence cap, repetition loop break, and stale anchoring expiry.
"""

import pytest

from app.services.orchestration.refresh_bounds import (
    BoundedUpdateProcessor,
    PER_SESSION_DELTA_LIMIT,
    LONG_TERM_CONFIDENCE_CAP,
    COLD_START_MAX_SESSIONS,
)


class TestDeltaClamping:
    def test_delta_within_limit_passes_through(self):
        proc = BoundedUpdateProcessor()
        result = proc.process_signal_update(
            signal_key="outdoor_affinity",
            current_value=0.5,
            proposed_value=0.6,
        )
        assert result.clamped_delta == pytest.approx(0.1, abs=0.01)

    def test_delta_exceeding_limit_is_clamped(self):
        proc = BoundedUpdateProcessor()
        result = proc.process_signal_update(
            signal_key="outdoor_affinity",
            current_value=0.3,
            proposed_value=0.8,
        )
        assert abs(result.clamped_delta) <= PER_SESSION_DELTA_LIMIT

    def test_negative_delta_within_limit(self):
        proc = BoundedUpdateProcessor()
        result = proc.process_signal_update(
            signal_key="indoor_affinity",
            current_value=0.7,
            proposed_value=0.6,
        )
        assert result.clamped_delta == pytest.approx(-0.1, abs=0.01)

    def test_negative_delta_exceeding_limit_is_clamped(self):
        proc = BoundedUpdateProcessor()
        result = proc.process_signal_update(
            signal_key="indoor_affinity",
            current_value=0.8,
            proposed_value=0.2,
        )
        assert abs(result.clamped_delta) <= PER_SESSION_DELTA_LIMIT

    def test_zero_delta(self):
        proc = BoundedUpdateProcessor()
        result = proc.process_signal_update(
            signal_key="outdoor_affinity",
            current_value=0.5,
            proposed_value=0.5,
        )
        assert result.clamped_delta == 0.0

    def test_value_bounded_0_to_1(self):
        proc = BoundedUpdateProcessor()
        result = proc.process_signal_update(
            signal_key="outdoor_affinity",
            current_value=0.95,
            proposed_value=1.5,
        )
        assert 0.0 <= result.clamped_value <= 1.0

    def test_value_bounded_below_zero(self):
        proc = BoundedUpdateProcessor()
        result = proc.process_signal_update(
            signal_key="outdoor_affinity",
            current_value=0.05,
            proposed_value=-0.5,
        )
        assert 0.0 <= result.clamped_value <= 1.0


class TestDampingFactor:
    def test_no_damping_below_threshold(self):
        proc = BoundedUpdateProcessor(damping_factor=1.0)
        result = proc.process_signal_update(
            signal_key="outdoor_affinity",
            current_value=0.5,
            proposed_value=0.6,
        )
        assert result.damping_applied == 1.0

    def test_damping_reduces_update(self):
        proc = BoundedUpdateProcessor(damping_factor=0.5)
        result = proc.process_signal_update(
            signal_key="outdoor_affinity",
            current_value=0.5,
            proposed_value=0.6,
        )
        assert result.damping_applied == 0.5
        # Effective delta should be halved
        assert abs(result.clamped_value - 0.5) < abs(0.6 - 0.5)


class TestColdStartRamp:
    def test_session_1_minimal_influence(self):
        proc = BoundedUpdateProcessor(session_count=1)
        scale = proc._cold_start_scale()
        assert scale == pytest.approx(0.1, abs=0.01)

    def test_session_5_half_influence(self):
        proc = BoundedUpdateProcessor(session_count=5)
        scale = proc._cold_start_scale()
        assert scale == pytest.approx(0.5, abs=0.01)

    def test_session_10_full_influence(self):
        proc = BoundedUpdateProcessor(session_count=10)
        scale = proc._cold_start_scale()
        assert scale == 1.0

    def test_session_11_full_influence(self):
        proc = BoundedUpdateProcessor(session_count=11)
        scale = proc._cold_start_scale()
        assert scale == 1.0

    def test_session_0_no_influence(self):
        proc = BoundedUpdateProcessor(session_count=0)
        scale = proc._cold_start_scale()
        assert scale == 0.0

    def test_apply_cold_start_scale(self):
        proc = BoundedUpdateProcessor(session_count=5)
        scaled = proc.apply_cold_start_scale(0.8)
        assert scaled == pytest.approx(0.4, abs=0.01)


class TestConfidenceCap:
    def test_long_term_cap_applied(self):
        proc = BoundedUpdateProcessor()
        capped = proc.apply_confidence_cap(0.95, is_long_term=True)
        assert capped == LONG_TERM_CONFIDENCE_CAP

    def test_long_term_cap_not_exceeded(self):
        proc = BoundedUpdateProcessor()
        capped = proc.apply_confidence_cap(0.7, is_long_term=True)
        assert capped == 0.7

    def test_short_term_no_cap(self):
        proc = BoundedUpdateProcessor()
        capped = proc.apply_confidence_cap(0.95, is_long_term=False)
        assert capped == 0.95

    def test_signal_update_applies_long_term_cap(self):
        proc = BoundedUpdateProcessor()
        result = proc.process_signal_update(
            signal_key="outdoor_affinity",
            current_value=0.5,
            proposed_value=0.6,
            current_confidence=0.9,
            is_long_term=True,
        )
        assert result.confidence_cap_applied is True


class TestRepetitionLoopBreak:
    def test_loop_detected_returns_true(self):
        proc = BoundedUpdateProcessor()
        assert proc.should_break_repetition_loop(True) is True

    def test_no_loop_returns_false(self):
        proc = BoundedUpdateProcessor()
        assert proc.should_break_repetition_loop(False) is False


class TestForceDecay:
    def test_stale_signal_force_decayed(self):
        proc = BoundedUpdateProcessor()
        decayed = proc.compute_force_decay(
            signal_value=0.6,
            days_since_reinforcement=60,
            normal_half_life_days=14,
        )
        assert decayed < 0.1

    def test_fresh_signal_not_decayed(self):
        proc = BoundedUpdateProcessor()
        value = proc.compute_force_decay(
            signal_value=0.6,
            days_since_reinforcement=5,
            normal_half_life_days=14,
        )
        assert value == 0.6

    def test_repetition_loop_doubles_decay_rate(self):
        proc = BoundedUpdateProcessor()
        normal = proc.compute_force_decay(
            signal_value=0.6,
            days_since_reinforcement=30,
            normal_half_life_days=14,
        )
        loop = proc.compute_force_decay(
            signal_value=0.6,
            days_since_reinforcement=30,
            normal_half_life_days=14,
            is_repetition_loop=True,
        )
        assert loop < normal
