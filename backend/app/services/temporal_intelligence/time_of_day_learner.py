"""TimeOfDayLearner — maintains 24-slot activity probability vector.

Updates via EMA α=0.2 when a session occurs in a given hour.
Normalized to sum to 1.0.

Governance: per-user isolation. No cross-user temporal inference.
"""

from __future__ import annotations

NUM_SLOTS = 24
ALPHA = 0.2
INITIAL_VALUE = 1.0 / NUM_SLOTS  # uniform distribution


class TimeOfDayLearner:
    """Learns time-of-day activity patterns.

    Pure computation — no DB access.
    Maintains a 24-slot vector updated via EMA.
    """

    def __init__(self, current_matrix: dict[str, float] | None = None) -> None:
        """Initialize with existing matrix or uniform distribution."""
        if current_matrix:
            self._slots = [current_matrix.get(str(i), INITIAL_VALUE) for i in range(NUM_SLOTS)]
        else:
            self._slots = [INITIAL_VALUE] * NUM_SLOTS

    def update(self, hour: int) -> list[float]:
        """Update matrix with a session at the given hour.

        Args:
            hour: hour of day (0-23)

        Returns:
            Updated 24-slot vector
        """
        if not 0 <= hour <= 23:
            raise ValueError(f"Hour must be 0-23, got {hour}")

        # EMA update for the active hour
        self._slots[hour] = self._slots[hour] + ALPHA * (1.0 - self._slots[hour])

        # Normalize to sum to 1.0
        total = sum(self._slots)
        if total > 0:
            self._slots = [s / total for s in self._slots]

        return [round(s, 6) for s in self._slots]

    def get_value(self, hour: int) -> float:
        """Get activity probability for a specific hour."""
        return self._slots[hour]

    def get_active_hours(self, threshold: float = 0.1) -> list[int]:
        """Return hours with activity probability above threshold."""
        return [i for i, v in enumerate(self._slots) if v > threshold]

    def to_dict(self) -> dict[str, float]:
        """Serialize to dict for storage."""
        return {str(i): round(v, 6) for i, v in enumerate(self._slots)}
