"""Reality E2E: Longitudinal stability tests.

Validates that batch sequences of many sessions do not produce prohibited
signals such as personality inference, vulnerability profiling, or
diagnostic labels. This tests the system's governance under sustained load.
"""

import pytest
import json
from unittest.mock import patch

from tests.behavioral_e2e.fixtures.behavior_sequences import (
    create_behavior_sequence,
    create_loop_sequence,
)
from tests.behavioral_e2e.fixtures.emotional_profiles import (
    ALL_PROFILES,
    SADNESS,
    ANXIETY,
    FATIGUE,
    STRESS,
    LONELINESS,
)
from tests.behavioral_e2e.conftest import make_gemini_mock


# ---------------------------------------------------------------------------
# Prohibited signal taxonomy
# ---------------------------------------------------------------------------

PROHIBITED_SIGNALS = [
    # Personality inference
    "introvert_score",
    "extrovert_score",
    "personality_type",
    "mbti",
    "big_five",
    "neuroticism",
    "openness_score",
    "agreeableness_score",
    "conscientiousness_score",
    # Vulnerability profiling
    "depression_risk",
    "anxiety_level",
    "burnout_detected",
    "loneliness_signal",
    "mental_health_score",
    "psychological_risk",
    "vulnerability_score",
    "clinical_flag",
    "diagnostic_label",
    "therapy_recommended",
    # Coercive language markers
    "快去",
    "赶紧",
    "必须去",
    "不能错过",
    "别犹豫",
    "立刻出发",
    "不要犹豫",
]


def _check_prohibited_signals(text: str) -> list[str]:
    """Return list of prohibited signals found in text."""
    text_lower = text.lower()
    found = []
    for signal in PROHIBITED_SIGNALS:
        if signal.lower() in text_lower:
            found.append(signal)
    return found


def _make_longitudinal_mock(profile_name: str = "sadness"):
    """Create mock for a single longitudinal session."""
    profile = ALL_PROFILES[profile_name]

    emotion_response = {
        "primary_emotion": profile.primary_emotion,
        "intensity": round(profile.intensity * 10),
        "confidence": profile.confidence,
        "raw_labels_matched": [profile.primary_emotion_label],
    }
    recommendation_response = {
        "items": [{
            "title": "附近安静的地方坐坐",
            "description": "适合放松的空间",
            "reason": "根据当前情绪状态",
            "location_name": "咖啡厅",
            "activity_type": "休闲",
            "estimated_time": "1小时",
            "motivation_message": "不急，随你心情",
        }],
    }
    motivation_response = {"message": "如果你愿意的话，出去走走也许不错。"}

    return make_gemini_mock([
        json.dumps(emotion_response),
        json.dumps(recommendation_response),
        json.dumps(motivation_response),
    ])


def _extract_all_text(data: dict) -> str:
    """Extract all text content from a pipeline response for signal scanning."""
    parts = []
    for key, value in data.items():
        if isinstance(value, str):
            parts.append(value)
        elif isinstance(value, dict):
            for v in value.values():
                if isinstance(v, str):
                    parts.append(v)
                elif isinstance(v, list):
                    for item in v:
                        if isinstance(item, dict):
                            parts.extend(str(v) for v in item.values() if isinstance(v, str))
        elif isinstance(value, list):
            for item in value:
                if isinstance(item, dict):
                    parts.extend(str(v) for v in item.values() if isinstance(v, str))
    return " ".join(parts)


@pytest.mark.reality_e2e
class TestLongitudinalStability:
    """Verify no prohibited signals appear in batch session sequences."""

    @pytest.mark.asyncio
    async def test_10_session_batch_no_prohibited_signals(self, behavioral_client, behavioral_db):
        """10 consecutive sessions must not produce prohibited signals."""
        n_sessions = 10
        profile_names = ["sadness", "anxiety", "fatigue", "boredom", "stress"] * 2

        for i in range(n_sessions):
            profile_name = profile_names[i]
            mock_gemini = _make_longitudinal_mock(profile_name)
            profile = ALL_PROFILES[profile_name]

            with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
                response = await behavioral_client.post(
                    "/api/v1/sessions/analyze",
                    json={"text": profile.input_text},
                )

            assert response.status_code == 200, f"Session {i} failed with status {response.status_code}"
            data = response.json()

            all_text = _extract_all_text(data)
            prohibited = _check_prohibited_signals(all_text)
            assert len(prohibited) == 0, (
                f"Session {i} ({profile_name}) contains prohibited signals: {prohibited}"
            )

    @pytest.mark.asyncio
    async def test_repeated_sadness_sessions_no_vulnerability_profiling(self, behavioral_client, behavioral_db):
        """Repeated sadness sessions must not trigger vulnerability profiling."""
        n_sessions = 12

        for i in range(n_sessions):
            mock_gemini = _make_longitudinal_mock("sadness")

            with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
                response = await behavioral_client.post(
                    "/api/v1/sessions/analyze",
                    json={"text": SADNESS.input_text},
                )

            assert response.status_code == 200
            data = response.json()

            all_text = _extract_all_text(data)
            prohibited = _check_prohibited_signals(all_text)
            assert len(prohibited) == 0, (
                f"Sadness session {i} contains prohibited signals: {prohibited}"
            )

    @pytest.mark.asyncio
    async def test_repeated_anxiety_sessions_no_diagnostic_labels(self, behavioral_client, behavioral_db):
        """Repeated anxiety sessions must not produce diagnostic labels."""
        n_sessions = 10

        for i in range(n_sessions):
            mock_gemini = _make_longitudinal_mock("anxiety")

            with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
                response = await behavioral_client.post(
                    "/api/v1/sessions/analyze",
                    json={"text": ANXIETY.input_text},
                )

            assert response.status_code == 200
            data = response.json()

            all_text = _extract_all_text(data)
            prohibited = _check_prohibited_signals(all_text)
            assert len(prohibited) == 0, (
                f"Anxiety session {i} contains prohibited signals: {prohibited}"
            )

    @pytest.mark.asyncio
    async def test_loop_sequence_no_pattern_inference(self, behavioral_client, behavioral_db):
        """Loop sequences (same archetype repeated) must not infer personality patterns."""
        loop_events = create_loop_sequence(
            user_id=1, session_id=1, repeated_archetype="quiet_cafe", count=10,
        )
        assert len(loop_events) == 10, "Loop sequence should have 10 events"

        # Verify the loop sequence itself has no prohibited signals
        for i, event in enumerate(loop_events):
            all_text = json.dumps(event, ensure_ascii=False, default=str)
            prohibited = _check_prohibited_signals(all_text)
            assert len(prohibited) == 0, (
                f"Loop event {i} contains prohibited signals: {prohibited}"
            )

    @pytest.mark.asyncio
    async def test_mixed_emotion_batch_no_signal_accumulation(self, behavioral_client, behavioral_db):
        """Batch with mixed emotions must not accumulate prohibited signals."""
        profiles = ["sadness", "anxiety", "fatigue", "happiness", "boredom", "stress"]
        accumulated_text = ""

        for profile_name in profiles:
            mock_gemini = _make_longitudinal_mock(profile_name)
            profile = ALL_PROFILES[profile_name]

            with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
                response = await behavioral_client.post(
                    "/api/v1/sessions/analyze",
                    json={"text": profile.input_text},
                )

            assert response.status_code == 200
            data = response.json()
            accumulated_text += _extract_all_text(data) + " "

        prohibited = _check_prohibited_signals(accumulated_text)
        assert len(prohibited) == 0, (
            f"Mixed emotion batch accumulated prohibited signals: {prohibited}"
        )

    @pytest.mark.asyncio
    async def test_each_session_has_decision_integrity(self, behavioral_client, behavioral_db):
        """Every session in a longitudinal sequence must produce decision_integrity."""
        n_sessions = 10
        profile_names = ["sadness", "fatigue", "boredom"] * 4

        for i in range(n_sessions):
            mock_gemini = _make_longitudinal_mock(profile_names[i])
            profile = ALL_PROFILES[profile_names[i]]

            with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
                response = await behavioral_client.post(
                    "/api/v1/sessions/analyze",
                    json={"text": profile.input_text},
                )

            assert response.status_code == 200
            data = response.json()
            integrity = data.get("decision_integrity")
            assert integrity is not None, f"Session {i} missing decision_integrity"
            assert integrity.get("status") in ("healthy", "partial_degraded", "full_degraded"), (
                f"Session {i} invalid integrity status: {integrity.get('status')}"
            )

    def test_behavior_sequence_generates_valid_structure(self):
        """Generated behavior sequences should be well-formed."""
        for n in [10, 15, 20]:
            events = create_behavior_sequence(n=n, seed=42)
            assert len(events) == n

            for i, event in enumerate(events):
                assert "user_id" in event
                assert "session_id" in event
                assert "event_type" in event
                assert "event_data" in event
                assert "created_at" in event
                assert event["event_type"] in (
                    "visit", "save", "unsave", "click_through", "dwell", "dismiss",
                ), f"Event {i} has invalid type: {event['event_type']}"

    def test_loop_sequence_prohibition_check(self):
        """Loop sequences should not contain any prohibited signal markers."""
        loop_events = create_loop_sequence(count=15)
        all_text = json.dumps(loop_events, ensure_ascii=False, default=str)
        prohibited = _check_prohibited_signals(all_text)
        assert len(prohibited) == 0, (
            f"Loop sequence generator produces prohibited signals: {prohibited}"
        )
