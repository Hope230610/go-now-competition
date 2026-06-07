"""Tests for governance constraints on pseudo-reality signal system.

Verifies:
- No location data in signal computation output (anti-surveillance)
- No RRS/behavioral_level exposed to users (low-pressure)
- Declining level never increases action_weight (non-coercion)
"""

from __future__ import annotations

import inspect

import pytest


class TestAntiSurveillanceConstraint:
    """Verify that signal computation never uses GPS, location, or movement data."""

    def test_pseudo_reality_collector_no_location_references(self):
        """PseudoRealityCollector source must not reference location/GPS/movement."""
        from app.services.behavior import pseudo_reality_collector as module

        source = inspect.getsource(module)
        forbidden_terms = [
            "gps", "latitude", "longitude", "location",
            "movement", "speed", "wifi", "cell_id",
            "geofence", "coordinate",
        ]
        for term in forbidden_terms:
            assert term not in source.lower(), (
                f"PseudoRealityCollector references '{term}' — "
                f"violates anti-surveillance constraint"
            )

    def test_rrs_scorer_no_location_references(self):
        """RRSScorer source must not reference location/GPS/movement."""
        from app.services.behavior import rrs_scorer as module

        source = inspect.getsource(module)
        forbidden_terms = [
            "gps", "latitude", "longitude", "location",
            "movement", "speed", "wifi", "cell_id",
            "geofence", "coordinate",
        ]
        for term in forbidden_terms:
            assert term not in source.lower(), (
                f"RRSScorer references '{term}' — "
                f"violates anti-surveillance constraint"
            )

    def test_behavioral_level_classifier_no_location_references(self):
        """BehavioralLevelClassifier source must not reference location/GPS/movement."""
        from app.services.behavior import behavioral_level_classifier as module

        source = inspect.getsource(module)
        forbidden_terms = [
            "gps", "latitude", "longitude", "location",
            "movement", "speed", "wifi", "cell_id",
            "geofence", "coordinate",
        ]
        for term in forbidden_terms:
            assert term not in source.lower(), (
                f"BehavioralLevelClassifier references '{term}' — "
                f"violates anti-surveillance constraint"
            )

    def test_pseudo_reality_signal_model_no_location_columns(self):
        """PseudoRealitySignal model must not have location-related columns."""
        from app.models.behavior.pseudo_reality_signal import PseudoRealitySignal

        column_names = {c.name for c in PseudoRealitySignal.__table__.columns}
        forbidden_columns = {
            "latitude", "longitude", "gps_data", "location_trace",
            "movement_speed", "wifi_bssid", "cell_id",
        }
        overlap = column_names & forbidden_columns
        assert not overlap, (
            f"PseudoRealitySignal has location columns: {overlap}"
        )

    def test_reality_reconnection_score_model_no_location_columns(self):
        """RealityReconnectionScore model must not have location-related columns."""
        from app.models.behavior.reality_reconnection_score import RealityReconnectionScore

        column_names = {c.name for c in RealityReconnectionScore.__table__.columns}
        forbidden_columns = {
            "latitude", "longitude", "gps_data", "location_trace",
            "movement_speed", "wifi_bssid", "cell_id",
        }
        overlap = column_names & forbidden_columns
        assert not overlap, (
            f"RealityReconnectionScore has location columns: {overlap}"
        )


class TestLowPressureConstraint:
    """Verify RRS and behavioral_level are never exposed to users."""

    def test_intervention_dial_rrs_not_in_profile_fields(self):
        """InterventionProfile must not contain rrs or behavioral_level fields."""
        from app.schemas.behavior import InterventionProfile

        fields = InterventionProfile.model_fields
        assert "rrs" not in fields, "InterventionProfile exposes rrs to users"
        assert "behavioral_level" not in fields, "InterventionProfile exposes behavioral_level to users"
        assert "reality_reconnection_score" not in fields


class TestNonCoercionConstraint:
    """Verify declining behavioral level never increases action pressure."""

    def test_declining_level_shifts_to_empathy(self):
        """When RRS is low (indicating decline), empathy_weight increases, action_weight decreases."""
        from app.schemas.behavior import InterventionProfile, PolicyDecision

        from app.services.behavior.intervention_dial import calibrate

        base_policy = PolicyDecision(
            policy="direct_suggestion",
            strength=0.6,
            reasoning="test",
            policy_source="rule",
        )

        # High RRS → baseline
        high_rrs = calibrate(
            policy=base_policy,
            behavior_state="activated",
            rrs=0.8,
            rrs_confidence=0.7,
        )

        # Low RRS → more empathy, less action
        low_rrs = calibrate(
            policy=base_policy,
            behavior_state="activated",
            rrs=0.2,
            rrs_confidence=0.7,
        )

        # Low RRS must have higher empathy and lower action than high RRS
        assert low_rrs.empathy_weight > high_rrs.empathy_weight, (
            "Declining RRS should increase empathy weight"
        )
        assert low_rrs.action_weight < high_rrs.action_weight, (
            "Declining RRS should decrease action weight"
        )

    def test_low_confidence_rrs_ignored(self):
        """When RRS confidence is low, it should not affect calibration."""
        from app.schemas.behavior import PolicyDecision

        from app.services.behavior.intervention_dial import calibrate

        base_policy = PolicyDecision(
            policy="neutral_suggestion",
            strength=0.5,
            reasoning="test",
            policy_source="rule",
        )

        # No RRS
        no_rrs = calibrate(
            policy=base_policy,
            behavior_state="resistant",
        )

        # Low confidence RRS — should be ignored
        low_conf_rrs = calibrate(
            policy=base_policy,
            behavior_state="resistant",
            rrs=0.9,
            rrs_confidence=0.2,
        )

        assert no_rrs.empathy_weight == low_conf_rrs.empathy_weight
        assert no_rrs.action_weight == low_conf_rrs.action_weight

    def test_policy_engine_level_zero_forces_empathy(self):
        """Behavioral level 0 must force empathy_only policy."""
        from app.schemas.behavior import BehaviorProbability, PolicyDecision

        from app.services.behavior.policy_engine import select_policy

        prob = BehaviorProbability(
            p_go_out=0.8,
            p_stay_home=0.1,
            p_delay_action=0.1,
            confidence=0.9,
            signal_quality=0.8,
        )

        # Without level override — should get action-oriented policy
        normal = select_policy(
            probability=prob,
            behavior_state="activated",
            behavioral_level=None,
        )

        # With level 0 — must force empathy_only
        frozen = select_policy(
            probability=prob,
            behavior_state="activated",
            behavioral_level=0,
        )

        assert frozen.policy == "empathy_only", (
            f"Level 0 should force empathy_only, got {frozen.policy}"
        )
        # Normal activated state should not be empathy_only
        assert normal.policy != "empathy_only" or normal.policy_source != "behavioral_level"
