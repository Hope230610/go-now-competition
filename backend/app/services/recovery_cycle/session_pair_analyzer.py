"""SessionPairAnalyzer — computes deltas between consecutive emotion sessions.

Analyzes session pairs to produce: emotion_delta, state_category,
and time_gap. Foundation for recovery velocity and relapse tracking.

Governance: only processes user's own sessions (per-user isolation).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from app.schemas.runtime import SessionPairAnalysis


# State category thresholds
IMPROVED_THRESHOLD = 0.05
DECLINED_THRESHOLD = -0.05


@dataclass
class SessionData:
    """Minimal session data needed for pair analysis."""

    session_id: int
    valence: float
    timestamp: datetime


class SessionPairAnalyzer:
    """Analyzes pairs of consecutive emotion sessions.

    Pure computation — no DB access, no side effects.
    Takes ordered session list, returns pair analyses.
    """

    def analyze_pairs(
        self,
        sessions: list[SessionData],
    ) -> list[SessionPairAnalysis]:
        """Compute deltas between consecutive session pairs.

        Args:
            sessions: ordered list of SessionData (oldest first)

        Returns:
            List of SessionPairAnalysis for each consecutive pair
        """
        if len(sessions) < 2:
            return []

        pairs: list[SessionPairAnalysis] = []
        for i in range(len(sessions) - 1):
            a = sessions[i]
            b = sessions[i + 1]

            emotion_delta = b.valence - a.valence
            state_category = self._categorize(emotion_delta)
            time_gap = self._compute_time_gap(a.timestamp, b.timestamp)

            pairs.append(
                SessionPairAnalysis(
                    session_a_id=a.session_id,
                    session_b_id=b.session_id,
                    valence_a=a.valence,
                    valence_b=b.valence,
                    emotion_delta=round(emotion_delta, 4),
                    state_category=state_category,
                    time_gap_hours=round(time_gap, 2),
                )
            )

        return pairs

    def _categorize(self, delta: float) -> str:
        if delta > IMPROVED_THRESHOLD:
            return "improved"
        if delta < DECLINED_THRESHOLD:
            return "declined"
        return "stable"

    def _compute_time_gap(self, a: datetime, b: datetime) -> float:
        """Hours between two timestamps."""
        if a.tzinfo is None:
            a = a.replace(tzinfo=timezone.utc)
        if b.tzinfo is None:
            b = b.replace(tzinfo=timezone.utc)
        return abs((b - a).total_seconds()) / 3600.0
