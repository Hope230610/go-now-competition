"""BoundedUpdateProcessor — enforces safety bounds on adaptive state updates.

Prevents:
- Rapid identity shifting (per-session delta limit: 0.15)
- Oscillation loops (damping factor: 0.5 after 3+ transitions/24h)
- Identity locking (long-term confidence cap: 0.8)
- Overfitting (cold-start linear ramp: sessions 1-10)

Governance: bounds enforce the "users are tendencies, not identities" principle.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import structlog

logger = structlog.get_logger(__name__)

PER_SESSION_DELTA_LIMIT = 0.15
LONG_TERM_CONFIDENCE_CAP = 0.8
COLD_START_MAX_SESSIONS = 10


@dataclass
class BoundedUpdate:
    """A proposed signal update with its computed bounds."""

    signal_key: str
    raw_value: float
    clamped_value: float
    delta: float
    clamped_delta: float
    damping_applied: float
    cold_start_scale: float
    confidence_cap_applied: bool


@dataclass
class BoundedUpdateProcessor:
    """Applies safety bounds to all adaptive state updates.

    Must be initialized with the user's damping factor (from the
    state machine) and session count (for cold-start ramp).
    """

    damping_factor: float = 1.0
    session_count: int = 0
    long_term_confidence_cap: float = LONG_TERM_CONFIDENCE_CAP
    delta_limit: float = PER_SESSION_DELTA_LIMIT

    def process_signal_update(
        self,
        signal_key: str,
        current_value: float,
        proposed_value: float,
        current_confidence: float = 0.0,
        is_long_term: bool = False,
    ) -> BoundedUpdate:
        """Apply all bounds to a proposed signal value update.

        Returns a BoundedUpdate with the final clamped values.
        """
        raw_delta = proposed_value - current_value
        clamped_delta = self._clamp_delta(raw_delta)
        clamped_value = current_value + clamped_delta

        # Apply damping
        effective_delta = clamped_delta * self.damping_factor
        clamped_value = current_value + effective_delta
        clamped_value = max(0.0, min(1.0, clamped_value))

        # Cold-start scale
        cold_start_scale = self._cold_start_scale()

        # Confidence cap for long-term signals
        confidence_cap_applied = False
        new_confidence = current_confidence
        if is_long_term and current_confidence > self.long_term_confidence_cap:
            new_confidence = self.long_term_confidence_cap
            confidence_cap_applied = True

        return BoundedUpdate(
            signal_key=signal_key,
            raw_value=proposed_value,
            clamped_value=round(clamped_value, 4),
            delta=round(raw_delta, 4),
            clamped_delta=round(clamped_delta, 4),
            damping_applied=self.damping_factor,
            cold_start_scale=cold_start_scale,
            confidence_cap_applied=confidence_cap_applied,
        )

    def clamp_delta(self, raw_delta: float) -> float:
        """Public accessor for delta clamping."""
        return self._clamp_delta(raw_delta)

    def _clamp_delta(self, raw_delta: float) -> float:
        if abs(raw_delta) > self.delta_limit:
            return self.delta_limit if raw_delta > 0 else -self.delta_limit
        return raw_delta

    def _cold_start_scale(self) -> float:
        if self.session_count >= COLD_START_MAX_SESSIONS:
            return 1.0
        if self.session_count <= 0:
            return 0.0
        return self.session_count / COLD_START_MAX_SESSIONS

    def apply_cold_start_scale(self, value: float) -> float:
        """Scale a longitudinal influence value by cold-start ramp."""
        scale = self._cold_start_scale()
        return round(value * scale, 4)

    def apply_confidence_cap(self, confidence: float, is_long_term: bool = False) -> float:
        """Cap confidence for long-term signals."""
        if is_long_term and confidence > self.long_term_confidence_cap:
            return self.long_term_confidence_cap
        return confidence

    def should_break_repetition_loop(
        self,
        reality_alignment_detected: bool,
    ) -> bool:
        """Check if repetition loop break should be applied.

        When reality alignment detects self-reinforcing loops,
        affected signals are decayed at 2x rate.
        """
        return reality_alignment_detected

    def compute_force_decay(
        self,
        signal_value: float,
        days_since_reinforcement: float,
        normal_half_life_days: float,
        is_repetition_loop: bool = False,
    ) -> float:
        """Compute force-decay for stale anchoring expiry.

        Signals not reinforced within 2x their decay half-life are
        force-decayed to below-threshold confidence.
        """
        effective_half_life = normal_half_life_days
        if is_repetition_loop:
            effective_half_life = normal_half_life_days / 2.0

        stale_threshold = effective_half_life * 2.0
        if days_since_reinforcement <= stale_threshold:
            return signal_value

        # Force decay to 0.05 (below usable threshold of 0.1)
        decay_factor = 0.05 / max(signal_value, 0.01)
        return round(signal_value * decay_factor, 4)
