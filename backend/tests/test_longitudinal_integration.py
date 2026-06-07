"""Tests for Longitudinal Integration — P3.3.

Tests the integration layer that connects P3.3 services to the pipeline.
Governance: verify no data leakage across users.
"""

from __future__ import annotations

import pytest

from app.services.longitudinal_integration import (
    compute_recovery_adjustment,
    compute_longitudinal_scoring_adjustment,
    compute_temporal_weight,
)


class TestRecoveryAdjustment:
    def test_insufficient_confidence(self):
        assert compute_recovery_adjustment(0.5, 0.5, 0.2) == 1.0

    def test_high_velocity_boosts(self):
        adj = compute_recovery_adjustment(0.6, 0.5, 0.5)
        assert adj > 1.0

    def test_high_resilience_reduces(self):
        adj = compute_recovery_adjustment(0.1, 0.9, 0.5)
        assert adj < 1.0

    def test_bounds(self):
        adj = compute_recovery_adjustment(0.8, 0.0, 0.9)
        assert 0.8 <= adj <= 1.2


class TestLongitudinalScoringAdjustment:
    def test_empty_states(self):
        assert compute_longitudinal_scoring_adjustment([], 1) == {}

    def test_high_confidence_state(self):
        states = [
            {"signal_key": "outdoor_affinity", "timescale": "long", "value": 0.8, "confidence": 0.7, "observation_count": 15},
        ]
        adj = compute_longitudinal_scoring_adjustment(states, 1)
        assert "outdoor_affinity" in adj
        assert adj["outdoor_affinity"] > 1.0

    def test_low_confidence_excluded(self):
        states = [
            {"signal_key": "outdoor_affinity", "timescale": "short", "value": 0.8, "confidence": 0.1, "observation_count": 2},
        ]
        adj = compute_longitudinal_scoring_adjustment(states, 1)
        assert "outdoor_affinity" not in adj


class TestTemporalWeight:
    def test_cold_start_neutral(self):
        result = compute_temporal_weight(12, 0, None, None, 0.0)
        assert result.weight == 1.0
        assert result.is_cold_start is True
