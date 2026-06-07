"""SessionFrequencyTracker — computes sessions per week.

Tracks average sessions per week over the last 30 days.
Updated daily using EMA α=0.1.

Governance: frequency data is behavioral, not engagement metric.
Not used to optimize for engagement.
"""

from __future__ import annotations

ALPHA = 0.1
DAYS_IN_WINDOW = 30


class SessionFrequencyTracker:
    """Tracks session frequency as sessions/week.

    Pure computation — no DB access.
    """

    def __init__(self, current_frequency: float = 0.0) -> None:
        self._frequency = current_frequency

    def update(self, sessions_in_window: int, window_days: int = DAYS_IN_WINDOW) -> float:
        """Update frequency with new observation.

        Args:
            sessions_in_window: number of sessions in the observation window
            window_days: length of the window in days (default 30)

        Returns:
            Updated sessions/week frequency
        """
        if window_days <= 0:
            return self._frequency

        raw_frequency = (sessions_in_window / window_days) * 7.0
        self._frequency = self._frequency + ALPHA * (raw_frequency - self._frequency)

        return round(max(0.0, self._frequency), 4)

    @property
    def frequency(self) -> float:
        return self._frequency
