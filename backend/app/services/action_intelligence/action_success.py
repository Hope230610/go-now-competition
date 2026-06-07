"""ActionSuccessCalculator — quantify route action success."""

from __future__ import annotations

import logging

from app.services.action_intelligence.models import ActionSuccessScore, RouteMemory

logger = logging.getLogger(__name__)


class ActionSuccessCalculator:
    """Calculate ActionSuccessScore from route memory history."""

    def calculate(self, memories: list[RouteMemory]) -> ActionSuccessScore:
        """Compute six-factor action success score from route memories."""
        if not memories:
            return ActionSuccessScore()

        viewed = 0
        accepted = 0
        started = 0
        completed = 0
        stay_minutes_list: list[float] = []
        feedback_scores: list[float] = []

        for m in memories:
            if m.generated_at is not None:
                viewed += 1
            if m.accepted_at is not None:
                accepted += 1
            if m.started_at is not None:
                started += 1
            if m.completed_at is not None:
                completed += 1
            if m.stay_duration is not None:
                stay_minutes_list.append(float(m.stay_duration))
            if m.feedback_score is not None:
                feedback_scores.append(m.feedback_score)

        accept_rate = accepted / viewed if viewed > 0 else 0.5
        start_rate = started / accepted if accepted > 0 else 0.5
        completion_rate = completed / started if started > 0 else 0.5

        # Stay duration factor: normalize to 120 min baseline
        avg_stay = (
            sum(stay_minutes_list) / len(stay_minutes_list)
            if stay_minutes_list
            else 0.0
        )
        stay_duration_factor = min(1.0, avg_stay / 120.0)

        # Feedback factor: normalize to 5.0 scale
        avg_feedback = (
            sum(feedback_scores) / len(feedback_scores)
            if feedback_scores
            else 0.0
        )
        feedback_factor = min(1.0, avg_feedback / 5.0)

        # Repeat rate: users who completed more than once
        if completed >= 2:
            repeat_rate = min(1.0, completed / viewed)
        else:
            repeat_rate = 0.0

        return ActionSuccessScore(
            accept_rate=round(accept_rate, 4),
            start_rate=round(start_rate, 4),
            completion_rate=round(completion_rate, 4),
            repeat_rate=round(repeat_rate, 4),
            avg_stay_duration=round(stay_duration_factor, 4),
            avg_feedback_score=round(feedback_factor, 4),
        )
