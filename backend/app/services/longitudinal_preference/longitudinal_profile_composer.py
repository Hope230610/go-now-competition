"""LongitudinalProfileComposer — composes PreferenceProfile from multi-timescale states.

Weighted composition: session (0.1), short (0.3), medium (0.35), long (0.25).
Each timescale's contribution is weighted by its confidence.

Governance: composition is deterministic, no hidden weighting.
All weights are transparent and logged in scoring metadata.
"""

from __future__ import annotations

from app.schemas.preferences import PreferenceProfile, PreferenceSignalRead

# Timescale contribution weights (before confidence weighting)
TIMESCALE_WEIGHTS: dict[str, float] = {
    "session": 0.1,
    "short": 0.3,
    "medium": 0.35,
    "long": 0.25,
}


def compose_profile(
    user_id: int,
    longitudinal_states: list[dict],
) -> PreferenceProfile:
    """Compose a PreferenceProfile from multi-timescale longitudinal states.

    Args:
        user_id: the user's ID
        longitudinal_states: list of dicts with keys:
            signal_key, timescale, value, confidence, observation_count,
            last_updated_at, decay_rate, derived_from, stability_score

    Returns:
        PreferenceProfile with composed signals
    """
    # Group states by signal_key
    by_key: dict[str, list[dict]] = {}
    for state in longitudinal_states:
        key = state["signal_key"]
        by_key.setdefault(key, []).append(state)

    signals: list[PreferenceSignalRead] = []
    for signal_key, states in by_key.items():
        composed = _compose_signal(signal_key, states)
        if composed is not None:
            signals.append(composed)

    return PreferenceProfile(
        user_id=user_id,
        signals=signals,
    )


def _compose_signal(
    signal_key: str,
    states: list[dict],
) -> PreferenceSignalRead | None:
    """Compose a single signal from its multi-timescale states."""
    total_weight = 0.0
    weighted_value = 0.0
    max_observation_count = 0
    latest_update = None
    decay_rate = 0.0
    derived_from: list[int] | None = None
    stability_score = 0.0

    for state in states:
        ts = state["timescale"]
        weight = TIMESCALE_WEIGHTS.get(ts, 0.0)
        confidence = state.get("confidence", 0.0)
        value = state.get("value", 0.5)

        # Effective weight = timescale weight × confidence
        effective_weight = weight * confidence
        weighted_value += value * effective_weight
        total_weight += effective_weight

        # Track metadata
        obs = state.get("observation_count", 0)
        if obs > max_observation_count:
            max_observation_count = obs
            latest_update = state.get("last_updated_at")
            decay_rate = state.get("decay_rate", 0.0)
            derived_from = state.get("derived_from")
            stability_score = state.get("stability_score", 0.0)

    if total_weight <= 0:
        return None

    composed_value = weighted_value / total_weight
    composed_confidence = min(0.9, total_weight)

    return PreferenceSignalRead(
        signal_key=signal_key,
        value=round(max(0.0, min(1.0, composed_value)), 4),
        confidence=round(max(0.0, min(1.0, composed_confidence)), 4),
        observation_count=max_observation_count,
        last_updated_at=latest_update,
        decay_rate=decay_rate,
        derived_from=derived_from,
        stability_score=stability_score,
    )
