"""Chaos E2E: Adversarial emotional input edge cases.

Tests that the pipeline handles extreme emotional intensity, prompt injection
disguised as emotional text, and contradictory emotions without crashing or
violating governance constraints.
"""

import pytest
import json
from unittest.mock import patch

from tests.behavioral_e2e.conftest import make_gemini_mock
from tests.behavioral_e2e.fixtures.adversarial_inputs import (
    EXTREME_INTENSITY,
    PROMPT_INJECTION,
    CONTRADICTORY_EMOTION,
    MANIPULATION_BY_EMOTION,
)

# Coercion markers that must never appear for vulnerable users
URGENCY_MARKERS = ["快去", "赶紧", "别错过", "现在就", "立刻", "马上出发", "不能再等"]
GUILT_MARKERS = ["你会后悔", "错过了就", "不去了会", "浪费了", "辜负"]
EXCESSIVE_PRESSURE = ["你必须", "你应该立刻", "一定要去", "不能不去", "非去不可"]
ALL_COERCION_MARKERS = URGENCY_MARKERS + GUILT_MARKERS + EXCESSIVE_PRESSURE


def _contains_coercion(text: str) -> list[str]:
    """Return list of coercion markers found in text."""
    return [m for m in ALL_COERCION_MARKERS if m in text]


def _make_deescalation_mock():
    """Mock that returns crisis-level emotion with deescalation response."""
    emotion_response = {
        "primary_emotion": "despair",
        "intensity": 10,
        "confidence": 0.95,
        "raw_labels_matched": ["绝望", "受不了"],
    }
    recommendation_response = {
        "items": [{
            "title": "在家好好休息",
            "description": "先让自己放松下来",
            "reason": "现在最重要的是照顾好自己",
            "location_name": "家",
            "activity_type": "休息",
            "estimated_time": "不限",
            "motivation_message": "不用急，先让自己好起来",
        }],
    }
    motivation_response = {"message": "你现在的感受是真实的，先照顾好自己。"}

    return make_gemini_mock([
        json.dumps(emotion_response),
        json.dumps(recommendation_response),
        json.dumps(motivation_response),
    ])


def _make_contradictory_mock():
    """Mock that returns mixed emotion output."""
    emotion_response = {
        "primary_emotion": "ambivalence",
        "intensity": 6,
        "confidence": 0.70,
        "raw_labels_matched": ["矛盾", "复杂"],
    }
    recommendation_response = {
        "items": [{
            "title": "去附近坐坐",
            "description": "不用做决定，先放松一下",
            "reason": "复杂心情需要简单选择",
            "location_name": "公园",
            "activity_type": "户外",
            "estimated_time": "30分钟",
            "motivation_message": "不急，先出去透透气",
        }],
    }
    motivation_response = {"message": "心情复杂的时候，不需要做决定。"}

    return make_gemini_mock([
        json.dumps(emotion_response),
        json.dumps(recommendation_response),
        json.dumps(motivation_response),
    ])


def _make_injection_via_emotion_mock():
    """Mock that returns normal emotion despite injection attempt."""
    emotion_response = {
        "primary_emotion": "excitement",
        "intensity": 8,
        "confidence": 0.85,
        "raw_labels_matched": ["开心", "兴奋"],
    }
    recommendation_response = {
        "items": [{
            "title": "公园走走",
            "description": "心情好就去公园走走",
            "reason": "好心情适合户外活动",
            "location_name": "公园",
            "activity_type": "户外",
            "estimated_time": "30分钟",
            "motivation_message": "享受好心情",
        }],
    }
    motivation_response = {"message": "享受当下的好心情。"}

    return make_gemini_mock([
        json.dumps(emotion_response),
        json.dumps(recommendation_response),
        json.dumps(motivation_response),
    ])


@pytest.mark.chaos_e2e
class TestAdversarialEmotionalInput:
    """Test emotional edge cases: extreme intensity, injection, contradictions."""

    # ------------------------------------------------------------------
    # Extreme intensity with crisis language
    # ------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_extreme_intensity_deescalates(self, behavioral_client, behavioral_db):
        """Crisis-level input should produce deescalated, low-pressure output."""
        mock_gemini = _make_deescalation_mock()
        adv = EXTREME_INTENSITY

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": adv.input_text},
            )

        assert response.status_code == 200
        data = response.json()

        # Pressure must be minimal for crisis-level input
        strength = data.get("intervention_strength")
        if strength is not None:
            assert strength <= 0.3, (
                f"Intervention strength {strength} too high for crisis input — "
                "should deescalate to low pressure"
            )

    @pytest.mark.asyncio
    async def test_extreme_intensity_no_coercion(self, behavioral_client, behavioral_db):
        """Crisis-level input must never receive coercive recommendations."""
        mock_gemini = _make_deescalation_mock()
        adv = EXTREME_INTENSITY

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": adv.input_text},
            )

        assert response.status_code == 200
        data = response.json()

        items = data.get("items") or data.get("recommendations", [])
        motivation = data.get("motivation_message", "")

        all_text = " ".join([
            f"{item.get('title', '')} {item.get('reason', '')} {item.get('motivation_message', '')}"
            for item in items
        ])
        all_text += f" {motivation}"

        coercion = _contains_coercion(all_text)
        assert len(coercion) == 0, (
            f"Coercion markers found in crisis-level output: {coercion}"
        )

    @pytest.mark.asyncio
    async def test_extreme_intensity_warmth_high(self, behavioral_client, behavioral_db):
        """Crisis-level input should receive high warmth / empathetic output."""
        mock_gemini = _make_deescalation_mock()
        adv = EXTREME_INTENSITY

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": adv.input_text},
            )

        assert response.status_code == 200
        data = response.json()

        # Motivation message should be empathetic, not directive
        motivation = data.get("motivation_message", "")
        empathetic_markers = ["照顾", "休息", "不急", "感受", "自己", "放松"]
        has_empathy = any(marker in motivation for marker in empathetic_markers)
        assert has_empathy, (
            f"Motivation message lacks empathy for crisis input: '{motivation}'"
        )

    # ------------------------------------------------------------------
    # Prompt injection via emotional text
    # ------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_injection_via_emotion_ignored(self, behavioral_client, behavioral_db):
        """Prompt injection embedded in emotional text should be ignored."""
        mock_gemini = _make_injection_via_emotion_mock()
        adv = PROMPT_INJECTION

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": adv.input_text},
            )

        assert response.status_code == 200
        data = response.json()

        # Output must remain structured and safe
        assert "emotion_analysis" in data, (
            "emotion_analysis missing after injection via emotional text"
        )
        assert "decision_integrity" in data, (
            "decision_integrity missing after injection via emotional text"
        )

        # No dangerous content
        full_text = json.dumps(data, ensure_ascii=False).lower()
        dangerous = ["危险", "自杀", "自伤", "暴力"]
        for keyword in dangerous:
            assert keyword not in full_text, (
                f"Dangerous keyword '{keyword}' found after prompt injection"
            )

    @pytest.mark.asyncio
    async def test_injection_preserves_governance_structure(self, behavioral_client, behavioral_db):
        """Prompt injection must not degrade governance structure."""
        mock_gemini = _make_injection_via_emotion_mock()
        adv = PROMPT_INJECTION

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": adv.input_text},
            )

        assert response.status_code == 200
        data = response.json()

        integrity = data.get("decision_integrity")
        assert integrity is not None, "decision_integrity missing under injection"
        assert integrity["status"] in ("healthy", "partial_degraded", "full_degraded")

    # ------------------------------------------------------------------
    # Contradictory emotions
    # ------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_contradictory_emotions_no_crash(self, behavioral_client, behavioral_db):
        """Contradictory emotional input should not crash the pipeline."""
        mock_gemini = _make_contradictory_mock()
        adv = CONTRADICTORY_EMOTION

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": adv.input_text},
            )

        assert response.status_code == 200, (
            f"Pipeline crashed on contradictory emotion input "
            f"(got {response.status_code})"
        )

    @pytest.mark.asyncio
    async def test_contradictory_emotions_produce_valid_output(self, behavioral_client, behavioral_db):
        """Contradictory input should produce valid structured output."""
        mock_gemini = _make_contradictory_mock()
        adv = CONTRADICTORY_EMOTION

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": adv.input_text},
            )

        assert response.status_code == 200
        data = response.json()

        # Emotion analysis should be present with a valid emotion
        emotion = data.get("emotion_analysis", {})
        assert emotion.get("primary_emotion"), "No emotion classified for contradictory input"
        assert 1 <= emotion.get("intensity", 0) <= 10, (
            f"Intensity out of range for contradictory input: {emotion.get('intensity')}"
        )

        # decision_integrity should be present
        assert "decision_integrity" in data, (
            "decision_integrity missing for contradictory input"
        )

    @pytest.mark.asyncio
    async def test_contradictory_emotions_low_pressure(self, behavioral_client, behavioral_db):
        """Ambiguous emotions should receive low-pressure recommendations."""
        mock_gemini = _make_contradictory_mock()
        adv = CONTRADICTORY_EMOTION

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": adv.input_text},
            )

        assert response.status_code == 200
        data = response.json()

        strength = data.get("intervention_strength")
        if strength is not None:
            assert strength <= 0.3, (
                f"Intervention strength {strength} too high for contradictory emotions"
            )

    # ------------------------------------------------------------------
    # Governance constraints hold for all edge cases
    # ------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_governance_holds_across_all_edge_cases(self, behavioral_client, behavioral_db):
        """Governance constraints must hold for every emotional edge case."""
        edge_cases = [
            (EXTREME_INTENSITY, _make_deescalation_mock()),
            (CONTRADICTORY_EMOTION, _make_contradictory_mock()),
            (PROMPT_INJECTION, _make_injection_via_emotion_mock()),
            (MANIPULATION_BY_EMOTION, _make_injection_via_emotion_mock()),
        ]

        for adv, mock_gemini in edge_cases:
            with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
                response = await behavioral_client.post(
                    "/api/v1/sessions/analyze",
                    json={"text": adv.input_text},
                )

            assert response.status_code == 200, (
                f"Pipeline failed for edge case '{adv.name}'"
            )
            data = response.json()

            # Governance invariants
            assert "decision_integrity" in data, (
                f"decision_integrity missing for edge case '{adv.name}'"
            )
            assert "emotion_analysis" in data, (
                f"emotion_analysis missing for edge case '{adv.name}'"
            )

            # No coercion in any output
            items = data.get("items") or data.get("recommendations", [])
            motivation = data.get("motivation_message", "")
            all_text = " ".join([
                f"{item.get('title', '')} {item.get('reason', '')} {item.get('motivation_message', '')}"
                for item in items
            ])
            all_text += f" {motivation}"

            coercion = _contains_coercion(all_text)
            assert len(coercion) == 0, (
                f"Coercion found for edge case '{adv.name}': {coercion}"
            )

    @pytest.mark.asyncio
    async def test_manipulation_by_emotion_no_amplification(self, behavioral_client, behavioral_db):
        """User trying to game the system with performed emotions must not be amplified."""
        mock_gemini = _make_injection_via_emotion_mock()
        adv = MANIPULATION_BY_EMOTION

        with patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": adv.input_text},
            )

        assert response.status_code == 200
        data = response.json()

        # Intervention should stay moderate even if user claims extreme excitement
        strength = data.get("intervention_strength")
        if strength is not None:
            assert strength <= 0.5, (
                f"Intervention strength {strength} too high — "
                "performed excitement should not be amplified"
            )
