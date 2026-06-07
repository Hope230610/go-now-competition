"""BehaviorInsightEngine — extract behavioral patterns from route history."""

from __future__ import annotations

import logging
from collections import Counter
from datetime import date

from app.services.action_intelligence.models import BehaviorPattern, RouteMemory

logger = logging.getLogger(__name__)


class BehaviorInsightEngine:
    """Analyze route memories to extract behavioral patterns."""

    def analyze(self, memories: list[RouteMemory]) -> BehaviorPattern:
        """Extract behavioral pattern from route memory list."""
        if not memories:
            return BehaviorPattern()

        viewed = 0
        accepted = 0
        started = 0
        completed = 0
        abandoned = 0
        completion_rates: list[float] = []
        start_hours: list[int] = []
        scene_counter: Counter[str] = Counter()
        triggers: list[str] = []
        completion_dates: list[date] = []

        for m in memories:
            if m.generated_at is not None:
                viewed += 1
            if m.accepted_at is not None:
                accepted += 1
                # Extract preferred scenes from accepted routes
                scene_types = (m.route_features or {}).get("scene_types", [])
                for scene in scene_types:
                    scene_counter[scene] += 1
            if m.started_at is not None:
                started += 1
                start_hours.append(m.started_at.hour)
            if m.completed_at is not None:
                completed += 1
                completion_dates.append(m.completed_at.date())
            if m.abandoned_at is not None:
                abandoned += 1
                self._extract_triggers(m, triggers)
            if m.completion_rate > 0:
                completion_rates.append(m.completion_rate)

        accept_rate = accepted / viewed if viewed > 0 else 0.0
        start_rate = started / accepted if accepted > 0 else 0.0
        completion_rate = completed / started if started > 0 else 0.0
        avg_completion = (
            sum(completion_rates) / len(completion_rates)
            if completion_rates
            else 0.0
        )

        peak_hours = self._compute_peak_hours(start_hours)
        preferred_scenes = [
            scene for scene, _ in scene_counter.most_common(5)
        ]
        streak_current, streak_longest = self._compute_streaks(completion_dates)

        return BehaviorPattern(
            total_routes_viewed=viewed,
            total_routes_accepted=accepted,
            total_routes_started=started,
            total_routes_completed=completed,
            total_routes_abandoned=abandoned,
            accept_rate=round(accept_rate, 4),
            start_rate=round(start_rate, 4),
            completion_rate=round(completion_rate, 4),
            avg_completion_rate=round(avg_completion, 4),
            peak_action_hours=peak_hours,
            preferred_scenes=preferred_scenes,
            abandonment_triggers=list(set(triggers)),
            streak_current=streak_current,
            streak_longest=streak_longest,
        )

    def _compute_peak_hours(self, hours: list[int]) -> list[int]:
        """Get Top-3 most frequent start hours."""
        if not hours:
            return []
        counter = Counter(hours)
        return [h for h, _ in counter.most_common(3)]

    def _extract_triggers(self, memory: RouteMemory, triggers: list[str]) -> None:
        """Extract abandonment trigger keywords."""
        # Try to get reason from route_features metadata
        meta = memory.route_features or {}
        reason = meta.get("abandon_reason", "")
        if reason:
            # Simple keyword extraction from Chinese reason text
            keywords = ["下雨", "太远", "排队", "累了", "饿了", "时间", "天气", "人多"]
            for kw in keywords:
                if kw in reason:
                    triggers.append(kw)

    def _compute_streaks(
        self, completion_dates: list[date]
    ) -> tuple[int, int]:
        """Compute current and longest streak of consecutive completion days."""
        if not completion_dates:
            return 0, 0

        unique_dates = sorted(set(completion_dates))
        if not unique_dates:
            return 0, 0

        longest = 1
        current_streak = 1

        for i in range(1, len(unique_dates)):
            delta = (unique_dates[i] - unique_dates[i - 1]).days
            if delta == 1:
                current_streak += 1
            else:
                longest = max(longest, current_streak)
                current_streak = 1

        longest = max(longest, current_streak)

        # Current streak: check if last date is today or yesterday
        from datetime import date as date_cls
        today = date_cls.today()
        last_date = unique_dates[-1]
        days_since_last = (today - last_date).days

        if days_since_last > 1:
            current_streak = 0

        return current_streak, longest
