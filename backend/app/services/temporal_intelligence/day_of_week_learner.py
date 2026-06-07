"""DayOfWeekLearner — maintains 7-slot activity probability vector.

Updates via EMA α=0.15 when a session occurs on a given day.

Governance: per-user isolation. No cross-user temporal inference.
"""

from __future__ import annotations

NUM_SLOTS = 7
ALPHA = 0.15
INITIAL_VALUE = 1.0 / NUM_SLOTS
DAY_NAMES = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


class DayOfWeekLearner:
    """Learns day-of-week activity patterns.

    Pure computation — no DB access.
    Maintains a 7-slot vector updated via EMA.
    """

    def __init__(self, current_matrix: dict[str, float] | None = None) -> None:
        if current_matrix:
            self._slots = [current_matrix.get(DAY_NAMES[i], INITIAL_VALUE) for i in range(NUM_SLOTS)]
        else:
            self._slots = [INITIAL_VALUE] * NUM_SLOTS

    def update(self, day_of_week: int) -> list[float]:
        """Update matrix with a session on the given day.

        Args:
            day_of_week: 0=Monday, 6=Sunday

        Returns:
            Updated 7-slot vector
        """
        if not 0 <= day_of_week <= 6:
            raise ValueError(f"Day must be 0-6, got {day_of_week}")

        self._slots[day_of_week] = self._slots[day_of_week] + ALPHA * (1.0 - self._slots[day_of_week])

        total = sum(self._slots)
        if total > 0:
            self._slots = [s / total for s in self._slots]

        return [round(s, 6) for s in self._slots]

    def get_value(self, day_of_week: int) -> float:
        return self._slots[day_of_week]

    def to_dict(self) -> dict[str, float]:
        return {DAY_NAMES[i]: round(v, 6) for i, v in enumerate(self._slots)}
