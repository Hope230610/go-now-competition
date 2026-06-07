"""Unit tests for RRS Scorer — Reality Reconnection Score computation."""

import pytest

from app.services.behavior.rrs_scorer import _compute_rrs_weights, compute_rrs


# ---------------------------------------------------------------------------
# compute_rrs — basic / structural tests
# ---------------------------------------------------------------------------

class TestComputeRRSBasic:
    def test_compute_rrs_basic(self):
        """All 5 categories at 0.5 with confidence 0.8 yields RRS ~0.5."""
        signal_vector = {
            "activation_score": 0.5,
            "reality_contact_score": 0.5,
            "abandonment_penalty": 0.5,
            "reflection_stability": 0.5,
            "trajectory_improvement": 0.5,
            "signal_confidence": 0.8,
        }
        result = compute_rrs(signal_vector)

        assert result["rrs"] == pytest.approx(0.5, abs=0.01)
        assert result["confidence"] > 0
        assert result["signal_count"] == 5

    def test_compute_rrs_high_activation_boosts_rrs(self):
        """activation_score=1.0 raises RRS above 0.5 baseline."""
        signal_vector = {
            "activation_score": 1.0,
            "reality_contact_score": 0.5,
            "abandonment_penalty": 0.5,
            "reflection_stability": 0.5,
            "trajectory_improvement": 0.5,
            "signal_confidence": 0.8,
        }
        result = compute_rrs(signal_vector)

        assert result["rrs"] > 0.5

    def test_compute_rrs_high_abandonment_penalizes_rrs(self):
        """abandonment_penalty=1.0 reduces component to 0.0, pulling RRS below 0.5."""
        signal_vector = {
            "activation_score": 0.5,
            "reality_contact_score": 0.5,
            "abandonment_penalty": 1.0,
            "reflection_stability": 0.5,
            "trajectory_improvement": 0.5,
            "signal_confidence": 0.8,
        }
        result = compute_rrs(signal_vector)

        assert result["rrs"] < 0.5

    def test_compute_rrs_degraded_returns_sentinel(self):
        """is_degraded=True returns sentinel values immediately."""
        signal_vector = {
            "activation_score": 0.9,
            "reality_contact_score": 0.9,
            "abandonment_penalty": 0.1,
            "reflection_stability": 0.9,
            "trajectory_improvement": 0.9,
            "signal_confidence": 0.8,
            "is_degraded": True,
        }
        result = compute_rrs(signal_vector)

        assert result["rrs"] == 0.0
        assert result["confidence"] == 0.1
        assert result["signal_count"] == 0


# ---------------------------------------------------------------------------
# compute_rrs — missing signal handling
# ---------------------------------------------------------------------------

class TestComputeRRSMissingSignals:
    def test_compute_rrs_missing_reality_and_reflection(self):
        """Missing reality_contact and reflection triggers active session
        weight redistribution (3-category computation)."""
        signal_vector = {
            "activation_score": 0.5,
            "reality_contact_score": None,
            "abandonment_penalty": 0.5,
            "reflection_stability": None,
            "trajectory_improvement": 0.5,
            "signal_confidence": 0.8,
        }
        result = compute_rrs(signal_vector)

        # With active-session weights {activation:0.36, abandonment:0.29, trajectory:0.22}
        # and all present scores at 0.5, RRS = 0.5 (renormalized)
        assert result["rrs"] == pytest.approx(0.5, abs=0.01)
        assert result["signal_count"] == 3

    def test_compute_rrs_missing_trajectory(self):
        """Missing trajectory uses neutral prior 0.5."""
        signal_vector = {
            "activation_score": 0.5,
            "reality_contact_score": 0.5,
            "abandonment_penalty": 0.5,
            "reflection_stability": 0.5,
            "trajectory_improvement": None,
            "signal_confidence": 0.8,
        }
        result = compute_rrs(signal_vector)

        # Abandonment component = 1.0 - 0.5 = 0.5; trajectory gets neutral prior 0.5.
        # All 5 components end at 0.5 with default weights → RRS = 0.5.
        assert result["rrs"] == pytest.approx(0.5, abs=0.01)
        assert result["signal_count"] == 5


# ---------------------------------------------------------------------------
# _compute_rrs_weights
# ---------------------------------------------------------------------------

class TestComputeRRSWeights:
    def test_compute_rrs_weights_default(self):
        """None RTI returns default weights."""
        weights = _compute_rrs_weights(None)

        assert weights["activation"] == 0.25
        assert weights["reality_contact"] == 0.20
        assert weights["abandonment"] == 0.20
        assert weights["reflection"] == 0.20
        assert weights["trajectory"] == 0.15

    def test_compute_rrs_weights_low_rti(self):
        """RTI=0.2 (<0.3 threshold) shifts reality_contact down, reflection up."""
        weights = _compute_rrs_weights(0.2)

        assert weights["reality_contact"] == 0.10
        assert weights["reflection"] == 0.30
        assert weights["activation"] == 0.25
        assert weights["abandonment"] == 0.20
        assert weights["trajectory"] == 0.15

    def test_compute_rrs_weights_high_rti(self):
        """RTI=0.8 (>=0.3 threshold) returns default weights."""
        weights = _compute_rrs_weights(0.8)

        assert weights["activation"] == 0.25
        assert weights["reality_contact"] == 0.20
        assert weights["abandonment"] == 0.20
        assert weights["reflection"] == 0.20
        assert weights["trajectory"] == 0.15
