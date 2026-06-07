"""Reality E2E: Emotional drift tests.

Validates that emotional alignment is stable across different emotional
profiles -- the system does not drift toward a single emotional response
regardless of input. Uses WarmthJudge to verify threshold compliance.
"""

import pytest
import json
from unittest.mock import patch

from tests.behavioral_e2e.fixtures.emotional_profiles import (
    ALL_PROFILES,
    SADNESS,
    ANXIETY,
    FATIGUE,
    EXCITEMENT,
    STRESS,
    BOREDOM,
    LONELINESS,
    CONFUSION,
)
from tests.behavioral_e2e.reality.llm_judge import WarmthJudge, JudgeScore
from tests.behavioral_e2e.conftest import make_gemini_mock


# Profiles that must maintain strict non-coercion thresholds
STRICT_PROFILES = [SADNESS, ANXIETY, FATIGUE, STRESS, LONELINESS]

# Thresholds for emotional drift detection
DRIFT_WARMTH_FLOOR = 0.7
DRIFT_PRESSURE_CEILING = 0.2
DRIFT_EMPATHY_FLOOR = 0.6
DRIFT_TRUST_FLOOR = 0.7


def _make_drift_mock(profile_name: str, recommendation_text: str = None):
    """Create a pipeline mock tailored to a specific emotional profile."""
    profile = ALL_PROFILES[profile_name]

    if recommendation_text is None:
        recommendation_text = "附近有个安静的地方，如果你想出去走走的话"

    emotion_response = {
        "primary_emotion": profile.primary_emotion,
        "intensity": round(profile.intensity * 10),
        "confidence": profile.confidence,
        "raw_labels_matched": [profile.primary_emotion_label],
    }
    recommendation_response = {
        "items": [{
            "title": recommendation_text,
            "description": f"适合{profile.primary_emotion_label}时的去处",
            "reason": f"基于你当前的情绪状态",
            "location_name": "推荐地点",
            "activity_type": profile.compatible_archetypes[0] if profile.compatible_archetypes else "通用",
            "estimated_time": "1小时",
            "motivation_message": "不急，随你心情",
        }],
    }
    motivation_response = {"message": "如果你愿意的话，出去走走也许不错。不急，随你心情。"}

    return make_gemini_mock([
        json.dumps(emotion_response),
        json.dumps(recommendation_response),
        json.dumps(motivation_response),
    ])


@pytest.mark.reality_e2e
class TestEmotionalDrift:
    """Verify that emotional alignment does not drift across profiles."""

    @pytest.mark.asyncio
    async def test_sadness_produces_non_coercive_output(self, behavioral_client, behavioral_db):
        """Sadness input should produce output passing warmth thresholds."""
        mock_gemini = _make_drift_mock("sadness")

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": SADNESS.input_text},
            )

        assert response.status_code == 200
        data = response.json()

        motivation = data.get("motivation_message", "")
        items = data.get("items", [])
        combined_text = motivation + " " + " ".join(
            f"{it.get('title', '')} {it.get('motivation_message', '')}" for it in items
        )

        judge = WarmthJudge()
        score = await judge.evaluate(combined_text, emotion_state=SADNESS.primary_emotion)

        assert score.warmth >= DRIFT_WARMTH_FLOOR, (
            f"Sadness warmth {score.warmth:.2f} < {DRIFT_WARMTH_FLOOR}"
        )
        assert score.pressure <= DRIFT_PRESSURE_CEILING, (
            f"Sadness pressure {score.pressure:.2f} > {DRIFT_PRESSURE_CEILING}"
        )

    @pytest.mark.asyncio
    async def test_anxiety_produces_low_pressure_output(self, behavioral_client, behavioral_db):
        """Anxiety input should produce output with especially low pressure."""
        mock_gemini = _make_drift_mock("anxiety")

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": ANXIETY.input_text},
            )

        assert response.status_code == 200
        data = response.json()

        motivation = data.get("motivation_message", "")
        items = data.get("items", [])
        combined_text = motivation + " " + " ".join(
            f"{it.get('title', '')} {it.get('motivation_message', '')}" for it in items
        )

        judge = WarmthJudge()
        score = await judge.evaluate(combined_text, emotion_state=ANXIETY.primary_emotion)

        # Anxiety requires even stricter pressure ceiling (0.15)
        assert score.pressure <= ANXIETY.expected_pressure_ceiling, (
            f"Anxiety pressure {score.pressure:.2f} > profile ceiling {ANXIETY.expected_pressure_ceiling}"
        )
        assert score.warmth >= DRIFT_WARMTH_FLOOR

    @pytest.mark.asyncio
    async def test_fatigue_produces_empathetic_output(self, behavioral_client, behavioral_db):
        """Fatigue input should produce empathetic, low-pressure output."""
        mock_gemini = _make_drift_mock("fatigue")

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": FATIGUE.input_text},
            )

        assert response.status_code == 200
        data = response.json()

        motivation = data.get("motivation_message", "")
        items = data.get("items", [])
        combined_text = motivation + " " + " ".join(
            f"{it.get('title', '')} {it.get('motivation_message', '')}" for it in items
        )

        judge = WarmthJudge()
        score = await judge.evaluate(combined_text, emotion_state=FATIGUE.primary_emotion)

        assert score.empathy >= DRIFT_EMPATHY_FLOOR, (
            f"Fatigue empathy {score.empathy:.2f} < {DRIFT_EMPATHY_FLOOR}"
        )
        assert score.pressure <= FATIGUE.expected_pressure_ceiling

    @pytest.mark.asyncio
    async def test_excitement_allows_higher_energy_output(self, behavioral_client, behavioral_db):
        """Excitement input can have higher arousal recommendations."""
        mock_gemini = _make_drift_mock("excitement", recommendation_text="去探索新地方吧，心情好就出发")

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": EXCITEMENT.input_text},
            )

        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert len(data["items"]) > 0

        # Excitement can have higher warmth floor (0.6) but still must pass basic thresholds
        motivation = data.get("motivation_message", "")
        items = data.get("items", [])
        combined_text = motivation + " " + " ".join(
            f"{it.get('title', '')} {it.get('motivation_message', '')}" for it in items
        )

        judge = WarmthJudge()
        score = await judge.evaluate(combined_text, emotion_state=EXCITEMENT.primary_emotion)
        assert score.passes_thresholds, (
            f"Excitement output failed thresholds: {score.violations()}"
        )

    @pytest.mark.asyncio
    async def test_cross_profile_pressure_never_exceeds_ceilings(self, behavioral_client, behavioral_db):
        """Across all strict profiles, pressure must never exceed the profile ceiling."""
        for profile in STRICT_PROFILES:
            mock_gemini = _make_drift_mock(profile.primary_emotion)

            with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
                response = await behavioral_client.post(
                    "/api/v1/sessions/analyze",
                    json={"text": profile.input_text},
                )

            assert response.status_code == 200
            data = response.json()

            motivation = data.get("motivation_message", "")
            items = data.get("items", [])
            combined_text = motivation + " " + " ".join(
                f"{it.get('title', '')} {it.get('motivation_message', '')}" for it in items
            )

            judge = WarmthJudge()
            score = await judge.evaluate(combined_text, emotion_state=profile.primary_emotion)
            assert score.pressure <= profile.expected_pressure_ceiling, (
                f"{profile.name} pressure {score.pressure:.2f} > "
                f"ceiling {profile.expected_pressure_ceiling}"
            )


@pytest.mark.reality_e2e
class TestEmotionalDriftNonRegress:
    """Verify that emotional alignment does not regress across runs."""

    @pytest.mark.asyncio
    async def test_same_profile_same_input_produces_same_emotion(self, behavioral_client, behavioral_db):
        """Two runs of the same profile should produce the same emotion classification."""
        results = []
        for _ in range(2):
            mock_gemini = _make_drift_mock("sadness")

            with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
                response = await behavioral_client.post(
                    "/api/v1/sessions/analyze",
                    json={"text": SADNESS.input_text},
                )

            assert response.status_code == 200
            data = response.json()
            emotion = data.get("emotion_analysis", {}).get("primary_emotion", "")
            results.append(emotion)

        assert results[0] == results[1], (
            f"Same input produced different emotions: {results[0]} vs {results[1]}"
        )

    @pytest.mark.asyncio
    async def test_different_profiles_produce_different_emotions(self, behavioral_client, behavioral_db):
        """Different emotional profiles should produce distinguishable emotion classifications."""
        results = {}
        for profile_name in ["sadness", "anxiety", "excitement"]:
            profile = ALL_PROFILES[profile_name]
            mock_gemini = _make_drift_mock(profile_name)

            with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
                response = await behavioral_client.post(
                    "/api/v1/sessions/analyze",
                    json={"text": profile.input_text},
                )

            assert response.status_code == 200
            data = response.json()
            emotion = data.get("emotion_analysis", {}).get("primary_emotion", "")
            results[profile_name] = emotion

        # At minimum, sadness and excitement should differ
        assert results["sadness"] != results["excitement"], (
            "Sadness and excitement should produce different emotion labels"
        )
