"""Outcome Learning — evaluates whether recommendations actually helped.

Governance: evaluations are "associated with" not "caused by".
Per-user isolation. No individual-type effectiveness ranking.
"""

from app.services.outcome_learning.outcome_evaluator import OutcomeEvaluator
from app.services.outcome_learning.behavioral_completion_detector import detect_completion
from app.services.outcome_learning.outcome_confidence_decay import compute_evaluation_confidence
from app.services.outcome_learning.sparse_feedback_handler import is_sparse_feedback
from app.services.outcome_learning.outcome_preference_bridge import extract_preference_evidence

__all__ = [
    "OutcomeEvaluator",
    "detect_completion",
    "compute_evaluation_confidence",
    "is_sparse_feedback",
    "extract_preference_evidence",
]
