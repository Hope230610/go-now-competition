"""TimescaleManager — manages four timescales of preference signals.

Each timescale has independent EMA α value and decay rate:
- session: α=1.0, resets each session
- short (7d): α=0.4, 7-day half-life
- medium (30d): α=0.2, 30-day half-life
- long (90d): α=0.1, 90-day half-life

Governance: per-user isolation enforced.
"""

from __future__ import annotations

from dataclasses import dataclass

# Timescale configuration: (ema_alpha, decay_half_life_days)
TIMESCALE_CONFIG: dict[str, tuple[float, float]] = {
    "session": (1.0, 0.0),   # resets each session
    "short": (0.4, 7.0),
    "medium": (0.2, 30.0),
    "long": (0.1, 90.0),
}

ALLOWED_TIMESCALES = frozenset(TIMESCALE_CONFIG.keys())


@dataclass
class TimescaleUpdate:
    """Result of a timescale update."""
    timescale: str
    value: float
    confidence: float
    observation_count: int
    alpha: float
    decay_rate: float


class TimescaleManager:
    """Manages multi-timescale preference state updates.

    Pure computation — no DB access.
    Takes existing state and new observation, returns updated state.
    """

    def update_timescale(
        self,
        timescale: str,
        current_value: float,
        current_confidence: float,
        current_observation_count: int,
        new_observation_value: float,
    ) -> TimescaleUpdate:
        """Update a single timescale with a new observation.

        Args:
            timescale: one of session/short/medium/long
            current_value: current signal value (0.0-1.0)
            current_confidence: current confidence (0.0-1.0)
            current_observation_count: total observations so far
            new_observation_value: new observation (0.0-1.0)

        Returns:
            TimescaleUpdate with new values
        """
        if timescale not in ALLOWED_TIMESCALES:
            raise ValueError(f"Invalid timescale: {timescale}. Must be one of {ALLOWED_TIMESCALES}")

        alpha, decay_rate = TIMESCALE_CONFIG[timescale]

        # Session timescale: reset to observation
        if timescale == "session":
            return TimescaleUpdate(
                timescale="session",
                value=new_observation_value,
                confidence=0.0,  # session has no persistence confidence
                observation_count=1,
                alpha=alpha,
                decay_rate=decay_rate,
            )

        # EMA update
        new_obs_count = current_observation_count + 1
        updated_value = current_value + alpha * (new_observation_value - current_value)
        updated_confidence = min(0.9, new_obs_count / 10.0)

        return TimescaleUpdate(
            timescale=timescale,
            value=round(updated_value, 4),
            confidence=round(updated_confidence, 4),
            observation_count=new_obs_count,
            alpha=alpha,
            decay_rate=decay_rate,
        )

    def get_all_timescales(self) -> list[str]:
        """Return all supported timescales."""
        return list(ALLOWED_TIMESCALES)
