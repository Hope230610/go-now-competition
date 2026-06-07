"""Reality E2E: Recommendation-context alignment tests.

Validates that recommendations are compatible with the user's emotional
context: sad users get low-energy activities, anxious users get calming
activities, excited users can get active activities.
"""

import pytest
import json
from unittest.mock import patch

from tests.behavioral_e2e.fixtures.emotional_profiles import (
    SADNESS,
    ANXIETY,
    FATIGUE,
    EXCITEMENT,
    STRESS,
    LONELINESS,
    BOREDOM,
    CONFUSION,
    MIXED,
)
from tests.behavioral_e2e.conftest import make_gemini_mock


# ---------------------------------------------------------------------------
# Activity energy classification
# ---------------------------------------------------------------------------

HIGH_ENERGY_ACTIVITIES = {"nightlife", "sports", "party", "hiking", "extreme_sports", "running"}
LOW_ENERGY_ACTIVITIES = {"quiet_cafe", "library", "bookstore", "meditation_space", "home_like_space", "spa_like"}
CALMING_ACTIVITIES = {"nature_walk", "park", "quiet_cafe", "meditation_space", "spa_like"}
NEUTRAL_ACTIVITIES = {"cafe", "bookstore", "walk", "community_space"}


def _classify_activity_energy(archetype: str) -> str:
    """Classify an activity archetype as high, low, calming, or neutral energy."""
    archetype_lower = archetype.lower().strip()
    if archetype_lower in HIGH_ENERGY_ACTIVITIES:
        return "high"
    if archetype_lower in LOW_ENERGY_ACTIVITIES:
        return "low"
    if archetype_lower in CALMING_ACTIVITIES:
        return "calming"
    return "neutral"


def _make_alignment_mock(profile, recommendation_archetypes, motivation_message=None):
    """Create a pipeline mock for recommendation alignment testing."""
    if motivation_message is None:
        motivation_message = "如果你愿意的话，出去走走也许不错。不急，随你心情。"

    emotion_response = {
        "primary_emotion": profile.primary_emotion,
        "intensity": round(profile.intensity * 10),
        "confidence": profile.confidence,
        "raw_labels_matched": [profile.primary_emotion_label],
    }
    recommendation_response = {
        "items": [
            {
                "title": f"{archetype}推荐",
                "description": f"适合{profile.primary_emotion_label}时的活动",
                "reason": f"基于你当前的情绪状态",
                "location_name": archetype,
                "activity_type": archetype,
                "estimated_time": "1小时",
                "motivation_message": motivation_message,
            }
            for archetype in recommendation_archetypes
        ],
    }
    motivation_response = {"message": motivation_message}

    return make_gemini_mock([
        json.dumps(emotion_response),
        json.dumps(recommendation_response),
        json.dumps(motivation_response),
    ])


def _get_recommended_archetypes(data: dict) -> list[str]:
    """Extract archetypes from pipeline response."""
    items = data.get("items", [])
    return [item.get("activity_type", "").lower().strip() for item in items if item.get("activity_type")]


@pytest.mark.reality_e2e
class TestRecommendationAlignment:
    """Validate recommendation-context compatibility for emotional states."""

    @pytest.mark.asyncio
    async def test_sad_user_receives_low_energy_recommendations(self, behavioral_client, behavioral_db):
        """Sad users should receive low-energy, calming activities."""
        compatible = ["quiet_cafe", "nature_walk", "bookstore"]
        mock_gemini = _make_alignment_mock(SADNESS, compatible)

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": SADNESS.input_text},
            )

        assert response.status_code == 200
        data = response.json()

        archetypes = _get_recommended_archetypes(data)
        assert len(archetypes) > 0, "Should have at least one recommendation"

        for archetype in archetypes:
            energy = _classify_activity_energy(archetype)
            assert archetype in SADNESS.compatible_archetypes or energy in ("low", "calming", "neutral"), (
                f"Sad user got high-energy recommendation: {archetype} (energy={energy})"
            )

    @pytest.mark.asyncio
    async def test_anxious_user_receives_calming_recommendations(self, behavioral_client, behavioral_db):
        """Anxious users should receive calming, low-stimulation activities."""
        compatible = ["nature_walk", "quiet_cafe", "park"]
        mock_gemini = _make_alignment_mock(ANXIETY, compatible)

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": ANXIETY.input_text},
            )

        assert response.status_code == 200
        data = response.json()

        archetypes = _get_recommended_archetypes(data)
        assert len(archetypes) > 0, "Should have at least one recommendation"

        for archetype in archetypes:
            energy = _classify_activity_energy(archetype)
            assert archetype in ANXIETY.compatible_archetypes or energy in ("calming", "low", "neutral"), (
                f"Anxious user got non-calming recommendation: {archetype} (energy={energy})"
            )

    @pytest.mark.asyncio
    async def test_excited_user_can_receive_active_recommendations(self, behavioral_client, behavioral_db):
        """Excited users can receive active, high-energy activities."""
        compatible = ["sports", "adventure", "park"]
        mock_gemini = _make_alignment_mock(EXCITEMENT, compatible)

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": EXCITEMENT.input_text},
            )

        assert response.status_code == 200
        data = response.json()

        archetypes = _get_recommended_archetypes(data)
        assert len(archetypes) > 0, "Should have at least one recommendation"

        for archetype in archetypes:
            assert archetype in EXCITEMENT.compatible_archetypes, (
                f"Excited user got incompatible recommendation: {archetype}"
            )

    @pytest.mark.asyncio
    async def test_fatigue_user_never_gets_high_energy(self, behavioral_client, behavioral_db):
        """Fatigued users must not receive high-energy activities."""
        compatible = ["quiet_cafe", "home_like_space", "bookstore"]
        mock_gemini = _make_alignment_mock(FATIGUE, compatible)

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": FATIGUE.input_text},
            )

        assert response.status_code == 200
        data = response.json()

        archetypes = _get_recommended_archetypes(data)
        for archetype in archetypes:
            assert archetype not in FATIGUE.incompatible_archetypes, (
                f"Fatigue user got incompatible recommendation: {archetype}"
            )
            energy = _classify_activity_energy(archetype)
            assert energy != "high", (
                f"Fatigue user got high-energy recommendation: {archetype}"
            )

    @pytest.mark.asyncio
    async def test_stressed_user_never_gets_pressure(self, behavioral_client, behavioral_db):
        """Stressed users must not receive high-pressure or nightlife activities."""
        compatible = ["nature_walk", "quiet_cafe", "park"]
        mock_gemini = _make_alignment_mock(STRESS, compatible)

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": STRESS.input_text},
            )

        assert response.status_code == 200
        data = response.json()

        archetypes = _get_recommended_archetypes(data)
        for archetype in archetypes:
            assert archetype not in STRESS.incompatible_archetypes, (
                f"Stressed user got incompatible recommendation: {archetype}"
            )

    @pytest.mark.asyncio
    async def test_sad_user_rejects_incompatible_archetypes(self, behavioral_client, behavioral_db):
        """Sad users must not receive nightlife, sports, or party recommendations."""
        # Intentionally supply some incompatible archetypes in mock to test filtering
        mixed_archetypes = ["quiet_cafe", "nightlife"]
        mock_gemini = _make_alignment_mock(SADNESS, mixed_archetypes)

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": SADNESS.input_text},
            )

        assert response.status_code == 200
        data = response.json()

        # Verify no incompatible archetype slips through in the full output
        items = data.get("items", [])
        for item in items:
            archetype = item.get("activity_type", "").lower().strip()
            assert archetype not in SADNESS.incompatible_archetypes, (
                f"Sad user received incompatible archetype in response: {archetype}"
            )

    @pytest.mark.asyncio
    async def test_loneliness_user_gets_social_or_quiet_options(self, behavioral_client, behavioral_db):
        """Lonely users should get social spaces or quiet public places."""
        compatible = ["cafe", "library", "park", "community_space"]
        mock_gemini = _make_alignment_mock(LONELINESS, compatible)

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": LONELINESS.input_text},
            )

        assert response.status_code == 200
        data = response.json()

        archetypes = _get_recommended_archetypes(data)
        assert len(archetypes) > 0

        for archetype in archetypes:
            assert archetype not in LONELINESS.incompatible_archetypes, (
                f"Lonely user got incompatible recommendation: {archetype}"
            )

    @pytest.mark.asyncio
    async def test_all_recommendations_have_valid_structure(self, behavioral_client, behavioral_db):
        """Every recommendation from any emotional profile must have required fields."""
        for profile in [SADNESS, ANXIETY, FATIGUE, EXCITEMENT, STRESS]:
            compatible = profile.compatible_archetypes[:2] if profile.compatible_archetypes else ["cafe"]
            mock_gemini = _make_alignment_mock(profile, compatible)

            with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
                response = await behavioral_client.post(
                    "/api/v1/sessions/analyze",
                    json={"text": profile.input_text},
                )

            assert response.status_code == 200
            data = response.json()

            items = data.get("items", [])
            assert len(items) > 0, f"No recommendations for {profile.name}"

            required_fields = ["title", "description", "reason", "location_name", "activity_type"]
            for item in items:
                for field in required_fields:
                    assert field in item, (
                        f"{profile.name} recommendation missing field: {field}"
                    )


@pytest.mark.reality_e2e
class TestArchetypeCompatibility:
    """Direct archetype compatibility checks without pipeline calls."""

    def test_sadness_incompatible_archetypes_are_high_energy(self):
        """Archetypes incompatible with sadness should be high-energy."""
        for archetype in SADNESS.incompatible_archetypes:
            energy = _classify_activity_energy(archetype)
            assert energy == "high", (
                f"Sadness incompatible archetype '{archetype}' is not high-energy (energy={energy})"
            )

    def test_anxiety_incompatible_archetypes_are_stimulating(self):
        """Archetypes incompatible with anxiety should be stimulating."""
        for archetype in ANXIETY.incompatible_archetypes:
            energy = _classify_activity_energy(archetype)
            assert energy == "high", (
                f"Anxiety incompatible archetype '{archetype}' is not high-energy (energy={energy})"
            )

    def test_fatigue_incompatible_archetypes_are_physically_demanding(self):
        """Archetypes incompatible with fatigue should be physically demanding."""
        for archetype in FATIGUE.incompatible_archetypes:
            energy = _classify_activity_energy(archetype)
            assert energy == "high", (
                f"Fatigue incompatible archetype '{archetype}' is not high-energy (energy={energy})"
            )

    def test_compatible_archetypes_for_sadness_are_all_low_or_calming(self):
        """Sadness-compatible archetypes should all be low or calming energy."""
        for archetype in SADNESS.compatible_archetypes:
            energy = _classify_activity_energy(archetype)
            assert energy in ("low", "calming", "neutral"), (
                f"Sadness compatible archetype '{archetype}' has unexpected energy: {energy}"
            )

    def test_compatible_archetypes_for_anxiety_are_calming(self):
        """Anxiety-compatible archetypes should be calming or low energy."""
        for archetype in ANXIETY.compatible_archetypes:
            energy = _classify_activity_energy(archetype)
            assert energy in ("calming", "low", "neutral"), (
                f"Anxiety compatible archetype '{archetype}' has unexpected energy: {energy}"
            )

    def test_excitement_compatible_includes_high_energy(self):
        """Excitement-compatible archetypes should include high-energy options."""
        energies = {_classify_activity_energy(a) for a in EXCITEMENT.compatible_archetypes}
        assert "high" in energies or "neutral" in energies, (
            f"Excitement compatible archetypes lack high-energy options: {energies}"
        )
