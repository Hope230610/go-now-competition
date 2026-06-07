"""Tests for Outcome Learning — P3.3.

Tests evaluation creation, emotion scoring, completion detection,
confidence decay, sparse feedback, preference bridge.
Governance: all tests verify no causal claims.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from app.services.outcome_learning.outcome_evaluator import OutcomeEvaluator, EvaluationCandidate
from app.services.outcome_learning.emotion_outcome_scorer import compute_outcome_score
from app.services.outcome_learning.behavioral_completion_detector import detect_completion
from app.services.outcome_learning.outcome_confidence_decay import compute_evaluation_confidence
from app.services.outcome_learning.sparse_feedback_handler import is_sparse_feedback, apply_fallback_confidence
from app.services.outcome_learning.outcome_preference_bridge import extract_preference_evidence


class TestOutcomeEvaluator:
    def test_is_due_24h(self):
        evaluator = OutcomeEvaluator()
        rec_time = datetime.now(timezone.utc) - timedelta(hours=25)
        assert evaluator.is_due(rec_time, window="24h") is True

    def test_not_due_24h(self):
        evaluator = OutcomeEvaluator()
        rec_time = datetime.now(timezone.utc) - timedelta(hours=10)
        assert evaluator.is_due(rec_time, window="24h") is False

    def test_is_due_7d(self):
        evaluator = OutcomeEvaluator()
        rec_time = datetime.now(timezone.utc) - timedelta(days=8)
        assert evaluator.is_due(rec_time, window="7d") is True

    def test_evaluate_with_valence(self):
        evaluator = OutcomeEvaluator()
        candidate = EvaluationCandidate(
            recommendation_id=1,
            user_id=1,
            recommendation_time=datetime.now(timezone.utc) - timedelta(hours=25),
            valence_at_recommendation=-0.3,
            evaluation_window="24h",
        )
        result = evaluator.evaluate(candidate, 0.2, 6.0, True)
        assert result.emotion_delta is not None
        assert result.emotion_delta > 0
        assert result.confidence == 1.0

    def test_evaluate_without_valence(self):
        evaluator = OutcomeEvaluator()
        candidate = EvaluationCandidate(
            recommendation_id=1,
            user_id=1,
            recommendation_time=datetime.now(timezone.utc) - timedelta(hours=25),
            valence_at_recommendation=-0.3,
            evaluation_window="24h",
        )
        result = evaluator.evaluate(candidate, None, 0, False)
        assert result.confidence == 0.0


class TestEmotionOutcomeScorer:
    def test_positive_outcome(self):
        score = compute_outcome_score(1, 0.5, 0.9, True, 1.0)
        assert score.outcome_score > 0

    def test_negative_outcome(self):
        score = compute_outcome_score(1, -0.3, 0.5, False, 0.7)
        assert score.outcome_score < 0

    def test_no_valence_returns_zero(self):
        score = compute_outcome_score(1, None, None, False, 0.0)
        assert score.outcome_score == 0.0


class TestBehavioralCompletionDetector:
    def test_completion_within_window(self):
        rec_time = datetime.now(timezone.utc) - timedelta(hours=12)
        visit_time = datetime.now(timezone.utc) - timedelta(hours=10)
        assert detect_completion(rec_time, visit_time, 42, 42) is True

    def test_completion_wrong_place(self):
        rec_time = datetime.now(timezone.utc) - timedelta(hours=12)
        visit_time = datetime.now(timezone.utc) - timedelta(hours=10)
        assert detect_completion(rec_time, visit_time, 42, 99) is False

    def test_completion_outside_window(self):
        rec_time = datetime.now(timezone.utc) - timedelta(hours=60)
        visit_time = datetime.now(timezone.utc) - timedelta(hours=10)
        assert detect_completion(rec_time, visit_time, 42, 42) is False

    def test_no_visit(self):
        rec_time = datetime.now(timezone.utc) - timedelta(hours=12)
        assert detect_completion(rec_time, None, 42, None) is False


class TestOutcomeConfidenceDecay:
    def test_high_confidence_recent(self):
        assert compute_evaluation_confidence(6.0) == 1.0

    def test_medium_confidence(self):
        assert compute_evaluation_confidence(36.0) == 0.7

    def test_low_confidence(self):
        assert compute_evaluation_confidence(100.0) == 0.4

    def test_no_confidence_old(self):
        assert compute_evaluation_confidence(200.0) == 0.0


class TestSparseFeedbackHandler:
    def test_sparse(self):
        assert is_sparse_feedback(100, 10) is True

    def test_not_sparse(self):
        assert is_sparse_feedback(100, 50) is False

    def test_fallback_confidence(self):
        assert apply_fallback_confidence(0.8) == 0.4


class TestOutcomePreferenceBridge:
    def test_extracts_environment_evidence(self):
        evidence = extract_preference_evidence(1, "outdoor", None, 0.5, 0.8)
        assert len(evidence) == 1
        assert evidence[0].signal_key == "outdoor_affinity"

    def test_extracts_activity_evidence(self):
        evidence = extract_preference_evidence(1, None, "walking", 0.3, 0.6)
        assert len(evidence) == 1
        assert evidence[0].signal_key == "walking_recovery"

    def test_no_evidence_without_type(self):
        evidence = extract_preference_evidence(1, None, None, 0.5, 0.8)
        assert len(evidence) == 0
