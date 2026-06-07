"""RecoveryProfileManager — creates and updates RecoveryCycleProfile.

Orchestrates recovery analysis: computes session pairs, velocity,
relapse intervals, stabilization windows, and resilience scores.
Applies decay and enforces minimum data requirements.

Governance: all operations should be logged to governance audit trail.
Minimum 3 session pairs required before profile influences scoring.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone

from app.services.recovery_cycle.session_pair_analyzer import SessionPairAnalyzer, SessionData
from app.services.recovery_cycle.recovery_velocity import compute_recovery_velocity
from app.services.recovery_cycle.relapse_tracker import compute_relapse_interval
from app.services.recovery_cycle.stabilization_detector import detect_longest_stabilization_window
from app.services.recovery_cycle.resilience_scorer import compute_resilience_score

# Decay half-lives in days
VELOCITY_DECAY_HALF_LIFE = 30.0
RESILIENCE_DECAY_HALF_LIFE = 30.0
RELAPSE_DECAY_HALF_LIFE = 60.0
STABILIZATION_DECAY_HALF_LIFE = 60.0

# Minimum session pairs before profile is valid
MIN_SESSION_PAIRS = 3

# Minimum confidence before profile influences scoring
MIN_CONFIDENCE = 0.3


class RecoveryProfileManager:
    """Manages the lifecycle of a RecoveryCycleProfile.

    Pure computation — takes existing profile data and sessions,
    returns updated profile values. No DB access.
    """

    def __init__(self) -> None:
        self._analyzer = SessionPairAnalyzer()

    def compute_updated_profile(
        self,
        sessions: list[SessionData],
        current_velocity: float = 0.0,
        current_relapse_interval: float = 0.0,
        current_resilience: float = 0.0,
        now: datetime | None = None,
    ) -> dict:
        """Compute updated profile values from session history.

        Args:
            sessions: ordered list of SessionData (oldest first)
            current_velocity: existing recovery velocity
            current_relapse_interval: existing relapse interval
            current_resilience: existing resilience score
            now: current timestamp

        Returns:
            Dict with updated profile values
        """
        now = now or datetime.now(timezone.utc)

        # Analyze session pairs
        pairs = self._analyzer.analyze_pairs(sessions)
        pair_count = len(pairs)

        # Compute metrics
        velocity = compute_recovery_velocity(pairs, current_velocity)
        relapse = compute_relapse_interval(pairs, current_relapse_interval)
        stabilization = detect_longest_stabilization_window(pairs)
        resilience = compute_resilience_score(pairs)

        # Apply decay to existing values if no new pairs
        if pair_count == 0:
            velocity = self._apply_decay(current_velocity, VELOCITY_DECAY_HALF_LIFE, now)
            relapse = self._apply_decay(current_relapse_interval, RELAPSE_DECAY_HALF_LIFE, now)
            resilience = self._apply_decay(current_resilience, RESILIENCE_DECAY_HALF_LIFE, now)

        # Confidence based on pair count
        confidence = min(0.9, pair_count / 10.0) if pair_count >= MIN_SESSION_PAIRS else 0.0

        return {
            "recovery_velocity": velocity,
            "relapse_interval": relapse,
            "stabilization_window": stabilization,
            "resilience_score": resilience,
            "session_pair_count": pair_count,
            "confidence": round(confidence, 4),
        }

    def _apply_decay(self, value: float, half_life: float, now: datetime) -> float:
        """Apply exponential decay. Not used for new computations,
        only when no new data arrives to update existing values.
        """
        # Decay is handled at the DB level via last_updated_at
        # This is a placeholder for in-memory decay when needed
        return value

    def is_profile_valid(self, confidence: float) -> bool:
        """Check if profile confidence is above minimum threshold."""
        return confidence >= MIN_CONFIDENCE
