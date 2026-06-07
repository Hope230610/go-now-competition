"""RecoveryVelocityComputer — EMA of positive emotion deltas.

Computes recovery velocity as the exponential moving average of
positive emotion deltas from session pairs. Capped at 0.8,
requires minimum 3 pairs.

Governance: no overfitting. Confidence gating at 0.3.
"""

from __future__ import annotations

from app.schemas.runtime import SessionPairAnalysis

# EMA smoothing factor
ALPHA = 0.3

# Maximum recovery velocity cap
MAX_VELOCITY = 0.8

# Minimum pairs required before velocity is computed
MIN_PAIRS = 3


def compute_recovery_velocity(
    pairs: list[SessionPairAnalysis],
    current_velocity: float = 0.0,
) -> float:
    """Compute recovery velocity from session pairs.

    Only incorporates "improved" pairs. Uses EMA with α=0.3.
    Requires minimum MIN_PAIRS improved pairs before producing
    a non-zero velocity.

    Args:
        pairs: session pair analyses
        current_velocity: existing velocity for EMA update (0.0 for new)

    Returns:
        Recovery velocity (0.0-0.8)
    """
    improved = [p for p in pairs if p.state_category == "improved"]

    if len(improved) < MIN_PAIRS:
        return 0.0

    # EMA over positive deltas
    velocity = current_velocity
    for p in improved:
        velocity = velocity + ALPHA * (p.emotion_delta - velocity)

    return round(min(MAX_VELOCITY, max(0.0, velocity)), 4)
