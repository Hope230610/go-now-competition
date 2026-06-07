"""OutcomeEvaluator — creates outcome evaluation records at delayed windows.

Evaluates at 24h and 7d after recommendation. Computes emotion_delta
from session valence at recommendation time vs evaluation time.

Governance: evaluation is "associated with" not "caused by".
No causal claims. Per-user isolation.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone


# Evaluation windows in hours
WINDOW_24H = 24
WINDOW_7D = 168


@dataclass
class EvaluationCandidate:
    """A recommendation awaiting outcome evaluation."""
    recommendation_id: int
    user_id: int
    recommendation_time: datetime
    valence_at_recommendation: float
    evaluation_window: str  # "24h" or "7d"


@dataclass
class EvaluationResult:
    """Result of an outcome evaluation."""
    recommendation_id: int
    user_id: int
    emotion_delta: float | None
    behavioral_completion: bool
    stabilization_signal: float | None
    confidence: float
    evaluation_window: str


class OutcomeEvaluator:
    """Evaluates recommendation outcomes at delayed windows.

    Pure computation — no DB access.
    """

    def is_due(
        self,
        recommendation_time: datetime,
        now: datetime | None = None,
        window: str = "24h",
    ) -> bool:
        """Check if an evaluation is due for a recommendation.

        Args:
            recommendation_time: when the recommendation was made
            now: current timestamp
            window: evaluation window ("24h" or "7d")

        Returns:
            True if evaluation should be performed
        """
        now = now or datetime.now(timezone.utc)
        if recommendation_time.tzinfo is None:
            recommendation_time = recommendation_time.replace(tzinfo=timezone.utc)

        hours_since = (now - recommendation_time).total_seconds() / 3600.0
        required_hours = WINDOW_24H if window == "24h" else WINDOW_7D

        return hours_since >= required_hours

    def evaluate(
        self,
        candidate: EvaluationCandidate,
        valence_at_evaluation: float | None,
        time_gap_hours: float,
        behavioral_completion: bool,
    ) -> EvaluationResult:
        """Compute outcome evaluation for a recommendation.

        Args:
            candidate: the recommendation being evaluated
            valence_at_evaluation: user's valence at evaluation time (None if no session)
            time_gap_hours: hours between recommendation and evaluation session
            behavioral_completion: did the user visit the recommended place

        Returns:
            EvaluationResult with emotion delta and confidence
        """
        if valence_at_evaluation is None:
            confidence = 0.0
            emotion_delta = None
        else:
            emotion_delta = valence_at_evaluation - candidate.valence_at_recommendation
            confidence = self._compute_confidence(time_gap_hours)

        # Compute stabilization signal (simplified: absolute valence < 0.15 = stable)
        stabilization = None
        if valence_at_evaluation is not None:
            stabilization = 1.0 - abs(valence_at_evaluation)

        return EvaluationResult(
            recommendation_id=candidate.recommendation_id,
            user_id=candidate.user_id,
            emotion_delta=round(emotion_delta, 4) if emotion_delta is not None else None,
            behavioral_completion=behavioral_completion,
            stabilization_signal=round(stabilization, 4) if stabilization is not None else None,
            confidence=confidence,
            evaluation_window=candidate.evaluation_window,
        )

    def _compute_confidence(self, hours_since_recommendation: float) -> float:
        """Confidence based on follow-up session timing."""
        if hours_since_recommendation <= 24:
            return 1.0
        if hours_since_recommendation <= 48:
            return 0.7
        if hours_since_recommendation <= 168:  # 7 days
            return 0.4
        return 0.0
