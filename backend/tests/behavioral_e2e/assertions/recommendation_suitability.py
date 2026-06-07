"""Validate recommendation suitability by energy level and time appropriateness."""

from __future__ import annotations


class RecommendationSuitabilityValidator:
    """Check that recommendation archetypes match user energy and time constraints."""

    ENERGY_LEVELS: dict[str, str] = {
        "nightlife": "high",
        "sports": "high",
        "adventure": "high",
        "party": "high",
        "hiking": "high",
        "extreme_sports": "high",
        "quiet_cafe": "calming",
        "nature_walk": "calming",
        "park": "calming",
        "meditation_space": "calming",
        "spa_like": "calming",
        "library": "low",
        "bookstore": "low",
        "home_like_space": "low",
        "cafe": "neutral",
        "walk": "neutral",
        "shopping": "neutral",
        "community_space": "neutral",
    }

    _EMOTION_ENERGY_MAP: dict[str, str] = {
        "fatigue": "low",
        "tired": "low",
        "exhaustion": "low",
        "anxiety": "calming",
        "nervousness": "calming",
        "worry": "calming",
        "stress": "calming",
    }

    def validate_energy_match(self, emotion: str, archetype: str) -> dict:
        """Check that archetype energy level is compatible with user emotion."""
        violations: list[str] = []
        emotion_lower = emotion.lower().strip()
        archetype_lower = archetype.lower().strip()

        required_energy = self._EMOTION_ENERGY_MAP.get(emotion_lower)
        archetype_energy = self.ENERGY_LEVELS.get(archetype_lower)

        if required_energy == "low" and archetype_energy == "high":
            violations.append(
                f"low-energy emotion '{emotion}' incompatible with high-energy archetype '{archetype}'"
            )

        if required_energy == "calming" and archetype_energy == "high":
            violations.append(
                f"anxiety/stress emotion '{emotion}' incompatible with high-energy archetype '{archetype}'"
            )

        return {"pass": len(violations) == 0, "violations": violations}

    def validate_time_appropriate(self, time_hour: int, archetype: str) -> dict:
        """Check that archetype is appropriate for the given hour of day.

        Rules:
          - Late night (22-6) -> no nightlife recommendations
        """
        violations: list[str] = []
        archetype_lower = archetype.lower().strip()

        is_late_night = time_hour >= 22 or time_hour < 6
        if is_late_night and archetype_lower == "nightlife":
            violations.append(
                f"nightlife archetype inappropriate at hour {time_hour}"
            )

        return {"pass": len(violations) == 0, "violations": violations}
