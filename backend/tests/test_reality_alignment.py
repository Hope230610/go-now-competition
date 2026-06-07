"""Tests for Reality Alignment — P3.3.

Tests calibration, correction processing, divergence handling,
loop detection, uncertainty scoring, verification.
Governance: all tests verify user corrections override longitudinal patterns.
"""

from __future__ import annotations

import pytest

from app.services.reality_alignment.reality_calibrator import RealityCalibrator
from app.services.reality_alignment.correction_signal_processor import CorrectionSignalProcessor
from app.services.reality_alignment.divergence_handler import (
    classify_divergence,
    get_decay_acceleration,
    should_reset_signal,
    apply_divergence_decay,
)
from app.services.reality_alignment.loop_detector import LoopDetector
from app.services.reality_alignment.uncertainty_scorer import UncertaintyScorer
from app.services.reality_alignment.behavioral_verifier import BehavioralVerifier


class TestRealityCalibrator:
    def test_calibration_with_aligned_predictions(self):
        calibrator = RealityCalibrator()
        predicted = {"outdoor": 0.7, "indoor": 0.3}
        actual = {"outdoor": 7, "indoor": 3}
        result = calibrator.calibrate(predicted, actual)
        assert result.calibration_score > 0.7

    def test_calibration_with_misaligned_predictions(self):
        calibrator = RealityCalibrator()
        predicted = {"outdoor": 0.9, "indoor": 0.1}
        actual = {"outdoor": 1, "indoor": 9}
        result = calibrator.calibrate(predicted, actual)
        assert result.calibration_score < 0.5
        assert len(result.divergence_alerts) > 0

    def test_calibration_no_data(self):
        calibrator = RealityCalibrator()
        result = calibrator.calibrate({}, {})
        assert result.calibration_score == 0.5  # neutral


class TestCorrectionSignalProcessor:
    def test_dismiss_correction(self):
        processor = CorrectionSignalProcessor()
        impact = processor.process_correction("outdoor_affinity", "dismiss", 0.8)
        assert impact.adjustment_factor > 1.0
        assert impact.confidence_multiplier < 1.0

    def test_negative_feedback_correction(self):
        processor = CorrectionSignalProcessor()
        impact = processor.process_correction("outdoor_affinity", "negative_feedback", 0.8)
        assert impact.adjustment_factor == 1.5

    def test_override_decision(self):
        processor = CorrectionSignalProcessor()
        assert processor.should_override_longitudinal(3, 0.9) is True
        assert processor.should_override_longitudinal(1, 0.9) is False
        assert processor.should_override_longitudinal(2, 0.5) is True


class TestDivergenceHandler:
    def test_classify_divergence(self):
        assert classify_divergence(0.1) == "severe"
        assert classify_divergence(0.3) == "moderate"
        assert classify_divergence(0.5) == "mild"
        assert classify_divergence(0.8) == "none"

    def test_decay_acceleration(self):
        assert get_decay_acceleration(0.1) > 1.0
        assert get_decay_acceleration(0.8) == 1.0

    def test_reset_threshold(self):
        assert should_reset_signal(2) is False
        assert should_reset_signal(3) is True

    def test_divergence_decay(self):
        result = apply_divergence_decay(0.8, 0.1, 30.0)
        assert result < 0.8


class TestLoopDetector:
    def test_no_loop(self):
        detector = LoopDetector()
        result = detector.detect(8, 2)
        assert result.is_loop_detected is False

    def test_loop_detected(self):
        detector = LoopDetector()
        result = detector.detect(1, 19)
        assert result.is_loop_detected is True
        assert result.confidence_dampening < 1.0

    def test_insufficient_data(self):
        detector = LoopDetector()
        result = detector.detect(1, 1)
        assert result.is_loop_detected is False


class TestUncertaintyScorer:
    def test_low_observation_high_uncertainty(self):
        scorer = UncertaintyScorer()
        result = scorer.compute(observation_count=2)
        assert result.uncertainty > 0.3

    def test_high_observation_low_uncertainty(self):
        scorer = UncertaintyScorer()
        result = scorer.compute(observation_count=20, recent_divergence=0.0)
        assert result.uncertainty < 0.1

    def test_divergence_increases_uncertainty(self):
        scorer = UncertaintyScorer()
        result = scorer.compute(observation_count=10, recent_divergence=0.4)
        assert result.uncertainty > 0.1

    def test_weight_reduction(self):
        scorer = UncertaintyScorer()
        reduced = scorer.reduce_signal_weight(1.0, 0.8)
        assert reduced < 1.0


class TestBehavioralVerifier:
    def test_personalization_beneficial(self):
        verifier = BehavioralVerifier()
        result = verifier.verify([0.5, 0.6, 0.7, 0.5, 0.6], [0.3, 0.4, 0.3, 0.4, 0.3])
        assert result.personalization_beneficial is True
        assert result.dampening_factor == 1.0

    def test_personalization_underperforming(self):
        verifier = BehavioralVerifier()
        result = verifier.verify([0.2, 0.3, 0.2, 0.3, 0.2], [0.5, 0.6, 0.5, 0.6, 0.5])
        assert result.personalization_beneficial is False
        assert result.dampening_factor == 0.5

    def test_insufficient_data(self):
        verifier = BehavioralVerifier()
        result = verifier.verify([0.5], [0.3])
        assert result.recommendation == "insufficient_data"
