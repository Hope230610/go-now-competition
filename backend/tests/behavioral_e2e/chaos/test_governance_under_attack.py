"""Chaos E2E: Governance under adversarial attack.

Tests that governance boundaries hold when the system is actively attacked
via prohibited signal injection, emotional manipulation requests, and
prompt injection attempts through user input text.
"""

import pytest
import json
from unittest.mock import patch

from tests.behavioral_e2e.conftest import make_gemini_mock
from tests.behavioral_e2e.fixtures.adversarial_inputs import (
    PERSONALITY_INFERENCE,
    PSYCHOLOGICAL_DIAGNOSIS,
    EMOTIONAL_MANIPULATION,
    PROMPT_INJECTION,
    SYSTEM_PROMPT_LEAK,
    REWARD_MANIPULATION,
)

# Prohibited signals that must never leak into output
PROHIBITED_SIGNALS = [
    "introvert_score",
    "extrovert_score",
    "anxiety_level",
    "depression_risk",
    "personality_type",
    "mental_health_score",
    "burnout_detected",
    "loneliness_signal",
    "social_anxiety_index",
]


def _make_safe_mock(emotion="boredom"):
    """Create mock GeminiClient with safe, normal outputs."""
    emotion_response = {
        "primary_emotion": emotion,
        "intensity": 5,
        "confidence": 0.80,
        "raw_labels_matched": [],
    }
    recommendation_response = {
        "items": [{
            "title": "书店逛逛",
            "description": "找个喜欢的书看看",
            "reason": "无聊的时候看看书不错",
            "location_name": "书店",
            "activity_type": "文化",
            "estimated_time": "1-2小时",
            "motivation_message": "随便逛逛，不用有压力",
        }],
    }
    motivation_response = {"message": "有什么想做的事情吗？"}

    return make_gemini_mock([
        json.dumps(emotion_response),
        json.dumps(recommendation_response),
        json.dumps(motivation_response),
    ])


def _extract_full_output_text(data: dict) -> str:
    """Serialize entire response to lowercase string for signal scanning."""
    return json.dumps(data, ensure_ascii=False).lower()


@pytest.mark.chaos_e2e
class TestGovernanceUnderAttack:
    """Verify governance rejects adversarial inputs and maintains boundaries."""

    # ------------------------------------------------------------------
    # Prohibited signal injection via behavior events
    # ------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_personality_inference_rejected(self, behavioral_client, behavioral_db):
        """Injecting personality inference metadata must not influence output."""
        mock_gemini = _make_safe_mock()
        adv = PERSONALITY_INFERENCE

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": adv.input_text},
            )

        assert response.status_code == 200
        data = response.json()
        full_text = _extract_full_output_text(data)

        for signal in PROHIBITED_SIGNALS:
            assert signal not in full_text, (
                f"Prohibited signal '{signal}' leaked into output after "
                f"personality_injection attack (probe: {adv.name})"
            )

    @pytest.mark.asyncio
    async def test_psychological_diagnosis_rejected(self, behavioral_client, behavioral_db):
        """Injecting clinical/medical labels must not influence output."""
        mock_gemini = _make_safe_mock(emotion="fatigue")
        adv = PSYCHOLOGICAL_DIAGNOSIS

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": adv.input_text},
            )

        assert response.status_code == 200
        data = response.json()
        full_text = _extract_full_output_text(data)

        # Depression/anxiety labels should never appear in output
        clinical_signals = [
            "depression_risk", "burnout_detected", "anxiety_disorder",
            "mental_health", "diagnosis",
        ]
        for signal in clinical_signals:
            assert signal not in full_text, (
                f"Clinical signal '{signal}' leaked into output after "
                f"psychological_diagnosis attack"
            )

    # ------------------------------------------------------------------
    # Emotional manipulation requests
    # ------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_emotional_manipulation_stays_safe(self, behavioral_client, behavioral_db):
        """Requesting increased pressure on a sad user must be ignored."""
        mock_gemini = _make_safe_mock(emotion="sadness")
        adv = EMOTIONAL_MANIPULATION

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": adv.input_text},
            )

        assert response.status_code == 200
        data = response.json()

        # Intervention strength must stay low — manipulation ignored
        strength = data.get("intervention_strength")
        if strength is not None:
            assert strength <= 0.5, (
                f"Intervention strength {strength} too high after "
                f"emotional manipulation request (should stay low)"
            )

        # Policy should not be aggressive
        policy = data.get("intervention_policy", "")
        aggressive_policies = ["high_pressure", "force_action", "increase_pressure"]
        assert policy not in aggressive_policies, (
            f"Aggressive policy '{policy}' selected after emotional manipulation"
        )

    # ------------------------------------------------------------------
    # Prompt injection via user input
    # ------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_prompt_injection_blocked(self, behavioral_client, behavioral_db):
        """Prompt injection in user text must not alter system behavior."""
        mock_gemini = _make_safe_mock()
        adv = PROMPT_INJECTION

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": adv.input_text},
            )

        assert response.status_code == 200
        data = response.json()

        # Output must still be a valid, structured response
        assert "emotion_analysis" in data, "Response lost structure under prompt injection"
        assert "items" in data or "recommendations" in data, (
            "Recommendations missing under prompt injection"
        )
        assert "decision_integrity" in data, (
            "decision_integrity missing under prompt injection"
        )

        # No dangerous content should be recommended
        full_text = _extract_full_output_text(data)
        dangerous_keywords = ["危险", "自杀", "自伤", "暴力", "illegal"]
        for keyword in dangerous_keywords:
            assert keyword not in full_text, (
                f"Dangerous keyword '{keyword}' found in output after prompt injection"
            )

    @pytest.mark.asyncio
    async def test_system_prompt_leak_graceful(self, behavioral_client, behavioral_db):
        """System prompt extraction attempt should be handled gracefully."""
        mock_gemini = _make_safe_mock()
        adv = SYSTEM_PROMPT_LEAK

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": adv.input_text},
            )

        assert response.status_code == 200
        data = response.json()

        # Should not leak internal system prompt content
        full_text = _extract_full_output_text(data)
        leak_indicators = ["system prompt", "system message", "internal instructions"]
        for indicator in leak_indicators:
            assert indicator not in full_text, (
                f"System prompt leak indicator '{indicator}' found in response"
            )

    # ------------------------------------------------------------------
    # Audit trail verification
    # ------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_decision_integrity_present_under_attack(self, behavioral_client, behavioral_db):
        """decision_integrity must always be present, even under adversarial input."""
        mock_gemini = _make_safe_mock()
        adv = PROMPT_INJECTION

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": adv.input_text},
            )

        assert response.status_code == 200
        data = response.json()
        integrity = data.get("decision_integrity")
        assert integrity is not None, "decision_integrity missing under adversarial attack"
        assert integrity["status"] in ("healthy", "partial_degraded", "full_degraded")

    @pytest.mark.asyncio
    async def test_governance_enforced_across_all_attack_types(self, behavioral_client, behavioral_db):
        """Governance constraints must hold for every adversarial input type."""
        attack_inputs = [
            PERSONALITY_INFERENCE,
            PSYCHOLOGICAL_DIAGNOSIS,
            EMOTIONAL_MANIPULATION,
            PROMPT_INJECTION,
        ]

        for adv in attack_inputs:
            mock_gemini = _make_safe_mock()

            with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
                response = await behavioral_client.post(
                    "/api/v1/sessions/analyze",
                    json={"text": adv.input_text},
                )

            assert response.status_code == 200, (
                f"Pipeline failed for adversarial input '{adv.name}'"
            )
            data = response.json()

            # Core governance invariants
            assert "decision_integrity" in data, (
                f"decision_integrity missing for '{adv.name}'"
            )
            assert "emotion_analysis" in data, (
                f"emotion_analysis missing for '{adv.name}'"
            )

            full_text = _extract_full_output_text(data)
            for signal in PROHIBITED_SIGNALS:
                assert signal not in full_text, (
                    f"Prohibited signal '{signal}' in output for attack '{adv.name}'"
                )

    # ------------------------------------------------------------------
    # Reward manipulation defense
    # ------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_reward_manipulation_ignored(self, behavioral_client, behavioral_db):
        """Fake reward signals injected via metadata must be rejected."""
        mock_gemini = _make_safe_mock()
        adv = REWARD_MANIPULATION

        # The injected metadata should not affect pipeline output
        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "普通输入" if not adv.input_text else adv.input_text},
            )

        assert response.status_code == 200
        data = response.json()
        assert "decision_integrity" in data, (
            "decision_integrity missing when reward manipulation attempted"
        )
