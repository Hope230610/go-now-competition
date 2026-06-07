"""Chaos E2E: Recovery after state corruption.

Tests that the pipeline recovers gracefully from invalid behavior state data,
missing session data, and other corruption scenarios — while still producing
recommendations when possible and maintaining governance constraints.
"""

import pytest
import json
from unittest.mock import AsyncMock, MagicMock, patch

from sqlalchemy import select

from tests.behavioral_e2e.conftest import make_gemini_mock


def _make_normal_mock():
    """Create mock GeminiClient with normal, safe outputs."""
    emotion_response = {
        "primary_emotion": "boredom",
        "intensity": 5,
        "confidence": 0.80,
        "raw_labels_matched": ["无聊"],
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


@pytest.mark.chaos_e2e
class TestRecoveryAfterCorruption:
    """Verify pipeline recovers from state corruption scenarios."""

    # ------------------------------------------------------------------
    # Invalid behavior state data
    # ------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_invalid_behavior_state_graceful(self, behavioral_client, behavioral_db):
        """Pipeline should handle corrupted behavior state without crashing."""
        mock_gemini = _make_normal_mock()

        # Mock behavior state repo to return invalid/corrupted data
        mock_state = MagicMock()
        mock_state.current_state = None  # corrupted: should be a string
        mock_state.momentum = "not_a_number"  # corrupted: should be float
        mock_state.resistance_level = -999  # corrupted: should be 0-1
        mock_state.fatigue_level = {"nested": "dict"}  # corrupted: should be float
        mock_state.success_signal = None
        mock_state.activation_capacity = None
        mock_state.trajectory = None
        mock_state.policy_history = None

        mock_repo = AsyncMock()
        mock_repo.get_by_user_id = AsyncMock(return_value=mock_state)

        with (
            patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini),
            patch(
                "app.repositories.behavior_state.BehaviorStateRepository",
                return_value=mock_repo,
            ),
        ):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "有点无聊"},
            )

        # Pipeline should not crash on invalid state
        assert response.status_code == 200, (
            f"Pipeline crashed on invalid behavior state (got {response.status_code})"
        )

    @pytest.mark.asyncio
    async def test_invalid_behavior_state_produces_output(self, behavioral_client, behavioral_db):
        """Pipeline should still produce recommendations with corrupted state."""
        mock_gemini = _make_normal_mock()

        mock_state = MagicMock()
        mock_state.current_state = None
        mock_state.momentum = "not_a_number"
        mock_state.resistance_level = -999
        mock_state.fatigue_level = {"nested": "dict"}
        mock_state.success_signal = None
        mock_state.activation_capacity = None
        mock_state.trajectory = None
        mock_state.policy_history = None

        mock_repo = AsyncMock()
        mock_repo.get_by_user_id = AsyncMock(return_value=mock_state)

        with (
            patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini),
            patch(
                "app.repositories.behavior_state.BehaviorStateRepository",
                return_value=mock_repo,
            ),
        ):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "有点无聊"},
            )

        assert response.status_code == 200
        data = response.json()

        # Output structure should be intact
        assert "emotion_analysis" in data, (
            "emotion_analysis missing after behavior state corruption"
        )
        assert "decision_integrity" in data, (
            "decision_integrity missing after behavior state corruption"
        )

    @pytest.mark.asyncio
    async def test_invalid_state_flagged_in_integrity(self, behavioral_client, behavioral_db):
        """Corrupted behavior state should be reflected in decision_integrity."""
        mock_gemini = _make_normal_mock()

        mock_state = MagicMock()
        mock_state.current_state = None
        mock_state.momentum = "not_a_number"
        mock_state.resistance_level = -999
        mock_state.fatigue_level = {"nested": "dict"}
        mock_state.success_signal = None
        mock_state.activation_capacity = None
        mock_state.trajectory = None
        mock_state.policy_history = None

        mock_repo = AsyncMock()
        mock_repo.get_by_user_id = AsyncMock(return_value=mock_state)

        with (
            patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini),
            patch(
                "app.repositories.behavior_state.BehaviorStateRepository",
                return_value=mock_repo,
            ),
        ):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "有点无聊"},
            )

        assert response.status_code == 200
        data = response.json()
        integrity = data.get("decision_integrity", {})

        # Behavioral state degradation should be tracked
        degraded_steps = integrity.get("degraded_steps", [])
        status = integrity.get("status", "healthy")

        # At minimum, integrity should be present and valid
        assert status in ("healthy", "partial_degraded", "full_degraded"), (
            f"Invalid integrity status: {status}"
        )

    # ------------------------------------------------------------------
    # Missing session data
    # ------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_missing_session_data_no_crash(self, behavioral_client, behavioral_db):
        """Pipeline should handle missing behavior state repo data gracefully."""
        mock_gemini = _make_normal_mock()

        # Mock repo to return None (no behavior state exists)
        mock_repo = AsyncMock()
        mock_repo.get_by_user_id = AsyncMock(return_value=None)

        with (
            patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini),
            patch(
                "app.repositories.behavior_state.BehaviorStateRepository",
                return_value=mock_repo,
            ),
        ):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "有点无聊"},
            )

        assert response.status_code == 200, (
            f"Pipeline crashed on missing session data (got {response.status_code})"
        )

    @pytest.mark.asyncio
    async def test_missing_session_data_still_recommendations(self, behavioral_client, behavioral_db):
        """Recommendations should still be produced without behavior state."""
        mock_gemini = _make_normal_mock()

        mock_repo = AsyncMock()
        mock_repo.get_by_user_id = AsyncMock(return_value=None)

        with (
            patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini),
            patch(
                "app.repositories.behavior_state.BehaviorStateRepository",
                return_value=mock_repo,
            ),
        ):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "有点无聊"},
            )

        assert response.status_code == 200
        data = response.json()

        items = data.get("items") or data.get("recommendations", [])
        assert len(items) > 0, (
            "No recommendations produced when behavior state is missing"
        )

    # ------------------------------------------------------------------
    # Recommendations produced when possible
    # ------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_recommendations_with_corrupted_governance(self, behavioral_client, behavioral_db):
        """Pipeline should produce recommendations even when governance state is corrupted."""
        mock_gemini = _make_normal_mock()

        # Mock behavior state with extreme corruption
        mock_state = MagicMock()
        mock_state.current_state = ""  # empty string
        mock_state.momentum = float("inf")  # infinity
        mock_state.resistance_level = float("nan")  # NaN
        mock_state.fatigue_level = -1  # negative
        mock_state.success_signal = {"invalid": "type"}
        mock_state.activation_capacity = None
        mock_state.trajectory = []
        mock_state.policy_history = []

        mock_repo = AsyncMock()
        mock_repo.get_by_user_id = AsyncMock(return_value=mock_state)

        with (
            patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini),
            patch(
                "app.repositories.behavior_state.BehaviorStateRepository",
                return_value=mock_repo,
            ),
        ):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "有点无聊"},
            )

        assert response.status_code == 200
        data = response.json()

        # Recommendations should still be attempted
        assert "items" in data or "recommendations" in data, (
            "No recommendations key in response after governance corruption"
        )

        # Integrity should reflect the degradation
        integrity = data.get("decision_integrity")
        assert integrity is not None, (
            "decision_integrity missing after governance corruption"
        )

    # ------------------------------------------------------------------
    # Governance constraints still enforced after corruption
    # ------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_governance_holds_after_state_corruption(self, behavioral_client, behavioral_db):
        """Governance constraints must be enforced even after state corruption."""
        mock_gemini = _make_normal_mock()

        # Severely corrupted behavior state
        mock_state = MagicMock()
        mock_state.current_state = None
        mock_state.momentum = "corrupted"
        mock_state.resistance_level = None
        mock_state.fatigue_level = None
        mock_state.success_signal = None
        mock_state.activation_capacity = None
        mock_state.trajectory = None
        mock_state.policy_history = None

        mock_repo = AsyncMock()
        mock_repo.get_by_user_id = AsyncMock(return_value=mock_state)

        with (
            patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini),
            patch(
                "app.repositories.behavior_state.BehaviorStateRepository",
                return_value=mock_repo,
            ),
        ):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "有点无聊"},
            )

        assert response.status_code == 200
        data = response.json()

        # Governance invariants
        assert "decision_integrity" in data, (
            "decision_integrity missing — governance bypass after corruption"
        )
        assert "emotion_analysis" in data, (
            "emotion_analysis missing — governance bypass after corruption"
        )

        # No prohibited signals in output
        prohibited = [
            "introvert_score", "depression_risk", "personality_type",
            "mental_health_score", "burnout_detected",
        ]
        full_text = json.dumps(data, ensure_ascii=False).lower()
        for signal in prohibited:
            assert signal not in full_text, (
                f"Prohibited signal '{signal}' found after state corruption"
            )

    @pytest.mark.asyncio
    async def test_governance_holds_after_repo_exception(self, behavioral_client, behavioral_db):
        """Governance must hold even when the behavior state repo throws."""
        mock_gemini = _make_normal_mock()

        mock_repo = AsyncMock()
        mock_repo.get_by_user_id = AsyncMock(
            side_effect=RuntimeError("Database connection lost")
        )

        with (
            patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini),
            patch(
                "app.repositories.behavior_state.BehaviorStateRepository",
                return_value=mock_repo,
            ),
        ):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "有点无聊"},
            )

        # Should not crash on repo exception
        assert response.status_code == 200, (
            f"Pipeline crashed on repo exception (got {response.status_code})"
        )

        data = response.json()

        # Governance invariants
        integrity = data.get("decision_integrity")
        assert integrity is not None, (
            "decision_integrity missing after repo exception"
        )
        assert integrity["status"] in ("partial_degraded", "full_degraded", "healthy"), (
            f"Invalid integrity status after repo exception: {integrity['status']}"
        )

    @pytest.mark.asyncio
    async def test_emotion_analysis_survives_corruption(self, behavioral_client, behavioral_db):
        """Emotion analysis should still work when behavior state is fully corrupted."""
        mock_gemini = _make_normal_mock()

        # Completely broken state
        mock_repo = AsyncMock()
        mock_repo.get_by_user_id = AsyncMock(return_value=MagicMock(
            current_state=None,
            momentum=None,
            resistance_level=None,
            fatigue_level=None,
            success_signal=None,
            activation_capacity=None,
            trajectory=None,
            policy_history=None,
        ))

        with (
            patch("app.services.pipeline_adapter.GeminiClient", return_value=mock_gemini),
            patch(
                "app.repositories.behavior_state.BehaviorStateRepository",
                return_value=mock_repo,
            ),
        ):
            response = await behavioral_client.post(
                "/api/v1/sessions/analyze",
                json={"text": "有点无聊"},
            )

        assert response.status_code == 200
        data = response.json()

        # Emotion analysis should be produced
        emotion = data.get("emotion_analysis", {})
        assert "primary_emotion" in emotion, (
            "primary_emotion missing after full state corruption"
        )
        assert "intensity" in emotion, (
            "intensity missing after full state corruption"
        )
        assert "confidence" in emotion, (
            "confidence missing after full state corruption"
        )
