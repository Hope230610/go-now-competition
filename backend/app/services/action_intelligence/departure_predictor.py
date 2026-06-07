"""DeparturePredictor — predict probability of user taking action.

Strategy Pattern: abstract base + RuleBasedPredictor (V1).
Future ML implementations plug in by subclassing DeparturePredictor.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod

from app.services.action_intelligence.models import (
    ActionArchetype,
    PredictionContext,
)

logger = logging.getLogger(__name__)

# Default weights for rule-based predictor
_DEFAULT_WEIGHTS = {
    "user_accept_rate": 0.35,
    "emotion_scene_match": 0.25,
    "time_fitness": 0.20,
    "weather_factor": 0.10,
    "route_complexity_factor": 0.10,
}

# Archetype weight overrides
_ARCHETYPE_WEIGHT_OVERRIDES: dict[ActionArchetype, dict[str, float]] = {
    ActionArchetype.LOW_ACTION: {
        "user_accept_rate": 0.25,
        "emotion_scene_match": 0.35,
        "time_fitness": 0.20,
        "weather_factor": 0.10,
        "route_complexity_factor": 0.10,
    },
    ActionArchetype.HESITANT: {
        "user_accept_rate": 0.30,
        "emotion_scene_match": 0.25,
        "time_fitness": 0.20,
        "weather_factor": 0.10,
        "route_complexity_factor": 0.15,
    },
}

# Weather factor mapping
_WEATHER_FACTORS: dict[str, float] = {
    "sunny": 1.0,
    "clear": 1.0,
    "cloudy": 0.8,
    "overcast": 0.8,
    "light_rain": 0.5,
    "drizzle": 0.5,
    "heavy_rain": 0.2,
    "rain": 0.2,
    "storm": 0.1,
    "snow": 0.3,
}


class DeparturePredictor(ABC):
    """Abstract base for departure probability prediction."""

    @abstractmethod
    def predict(self, context: PredictionContext) -> float:
        """Return departure probability in [0.0, 1.0]."""
        ...


class RuleBasedPredictor(DeparturePredictor):
    """Five-factor rule-based departure probability predictor."""

    def predict(self, context: PredictionContext) -> float:
        """Compute departure probability from five weighted factors."""
        weights = self._get_weights(context)

        user_accept_rate = self._compute_user_accept_rate(context)
        emotion_scene_match = context.emotion_scene_match
        time_fitness = self._compute_time_fitness(context)
        weather_factor = self._compute_weather_factor(context)
        complexity_factor = self._compute_complexity_factor(context)

        probability = (
            user_accept_rate * weights["user_accept_rate"]
            + emotion_scene_match * weights["emotion_scene_match"]
            + time_fitness * weights["time_fitness"]
            + weather_factor * weights["weather_factor"]
            + complexity_factor * weights["route_complexity_factor"]
        )

        return max(0.0, min(1.0, round(probability, 4)))

    def _get_weights(self, context: PredictionContext) -> dict[str, float]:
        """Get weights, adjusted for user archetype if available."""
        archetype = None
        if context.historical_behavior:
            archetype = context.historical_behavior.archetype
        if archetype and archetype in _ARCHETYPE_WEIGHT_OVERRIDES:
            return _ARCHETYPE_WEIGHT_OVERRIDES[archetype]
        return _DEFAULT_WEIGHTS.copy()

    def _compute_user_accept_rate(self, context: PredictionContext) -> float:
        """User's historical accept rate, default 0.5 for cold start."""
        if context.historical_behavior:
            return context.historical_behavior.accept_rate
        return 0.5

    def _compute_time_fitness(self, context: PredictionContext) -> float:
        """Time-of-day fitness for going out."""
        if context.time_of_day is None:
            return 0.7
        hour = context.time_of_day.hour
        if 9 <= hour < 18:
            return 1.0
        if 18 <= hour < 21:
            return 0.8
        return 0.4

    def _compute_weather_factor(self, context: PredictionContext) -> float:
        """Weather fitness for going out."""
        if context.weather is None:
            return 0.7
        return _WEATHER_FACTORS.get(context.weather.lower(), 0.7)

    def _compute_complexity_factor(self, context: PredictionContext) -> float:
        """Route complexity penalty: more stops = less likely to start."""
        n = context.stop_count
        if n <= 3:
            return 1.0
        if n == 4:
            return 0.8
        return 0.6
