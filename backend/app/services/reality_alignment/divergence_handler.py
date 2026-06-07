"""DivergenceHandler — handles prediction divergence with accelerated decay.

Applies accelerated confidence decay proportional to divergence magnitude.
Triggers signal reset after 3 consecutive low calibrations (<0.2).

Governance: reset is logged, user data is not silently lost.
"""

from __future__ import annotations

# Threshold for low calibration score
LOW_CALIBRATION_THRESHOLD = 0.2

# Number of consecutive low calibrations before reset
RESET_THRESHOLD = 3

# Acceleration factors for decay
DIVERGENCE_DECAY_FACTORS: dict[str, float] = {
    "mild": 1.5,      # divergence 0.2-0.4
    "moderate": 2.0,   # divergence 0.4-0.6
    "severe": 3.0,     # divergence > 0.6
}


def classify_divergence(calibration_score: float) -> str:
    """Classify divergence severity from calibration score."""
    if calibration_score < 0.2:
        return "severe"
    if calibration_score < 0.4:
        return "moderate"
    if calibration_score < 0.6:
        return "mild"
    return "none"


def get_decay_acceleration(calibration_score: float) -> float:
    """Get decay acceleration factor from calibration score.

    Args:
        calibration_score: overall alignment score (0.0-1.0)

    Returns:
        Decay acceleration multiplier (1.0 = normal, >1.0 = accelerated)
    """
    severity = classify_divergence(calibration_score)
    return DIVERGENCE_DECAY_FACTORS.get(severity, 1.0)


def should_reset_signal(
    consecutive_low_calibrations: int,
) -> bool:
    """Check if signal should be reset due to persistent divergence.

    Args:
        consecutive_low_calibrations: number of consecutive calibrations below threshold

    Returns:
        True if signal should be reset to cold start
    """
    return consecutive_low_calibrations >= RESET_THRESHOLD


def apply_divergence_decay(
    current_confidence: float,
    calibration_score: float,
    half_life_days: float,
) -> float:
    """Apply divergence-accelerated decay to confidence.

    Args:
        current_confidence: current signal confidence
        calibration_score: calibration alignment score
        half_life_days: base half-life in days

    Returns:
        Accelerated decayed confidence
    """
    import math

    acceleration = get_decay_acceleration(calibration_score)
    adjusted_half_life = half_life_days / acceleration

    # Apply one day of accelerated decay as approximation
    decay_factor = math.pow(2.0, -1.0 / adjusted_half_life)
    return round(max(0.0, current_confidence * decay_factor), 4)
