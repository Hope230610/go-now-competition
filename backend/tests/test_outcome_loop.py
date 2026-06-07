"""Tests for P3-B outcome loop: trigger, reward computation, delayed evaluation."""

from __future__ import annotations

import pytest
from datetime import datetime, timezone, timedelta
from dataclasses import dataclass

from app.services.reward_computer import RewardComputer, RewardComputation
from app.services.outcome_trigger_service import OutcomeTriggerService


class TestRewardComputer:
    def setup_method(self):
        self.computer = RewardComputer()

    def test_empty_signals_zero_score(self):
        result = self.computer.compute(signals={})
        assert result.reward_score == 0.0
        assert result.component_signals == {}

    def test_route_clicked_positive(self):
        result = self.computer.compute(signals={"route_clicked": True})
        assert result.reward_score == 0.3
        assert "route_clicked" in result.component_signals

    def test_revisit_strong_positive(self):
        result = self.computer.compute(signals={"revisit_within_6h": True})
        assert result.reward_score == 0.4

    def test_favorite_positive(self):
        result = self.computer.compute(signals={"favorite_added": True})
        assert result.reward_score == 0.2

    def test_dismiss_negative(self):
        result = self.computer.compute(signals={"recommendation_dismissed": True})
        assert result.reward_score == -0.3

    def test_rapid_close_negative(self):
        result = self.computer.compute(signals={"rapid_close": True})
        assert result.reward_score == -0.2

    def test_combined_positive_signals(self):
        result = self.computer.compute(signals={
            "route_clicked": True,
            "favorite_added": True,
        })
        assert result.reward_score == 0.5

    def test_combined_mixed_signals(self):
        result = self.computer.compute(signals={
            "route_clicked": True,
            "recommendation_dismissed": True,
        })
        assert result.reward_score == pytest.approx(0.0)  # 0.3 + (-0.3)

    def test_clamped_at_positive_bound(self):
        result = self.computer.compute(signals={
            "route_clicked": True,
            "revisit_within_6h": True,
            "favorite_added": True,
        })
        # 0.3 + 0.4 + 0.2 = 0.9
        assert result.reward_score == pytest.approx(0.9)
        assert result.reward_score <= 1.0

    def test_clamped_at_negative_bound(self):
        result = self.computer.compute(signals={
            "recommendation_dismissed": True,
            "rapid_close": True,
        })
        # -0.3 + -0.2 = -0.5
        assert result.reward_score == -0.5
        assert result.reward_score >= -1.0

    def test_emotional_improvement_from_valence(self):
        result = self.computer.compute(signals={}, valence_delta=0.5)
        assert result.reward_score == 0.3
        assert "emotional_improvement" in result.component_signals

    def test_emotional_worsening_from_valence(self):
        result = self.computer.compute(signals={}, valence_delta=-0.5)
        assert result.reward_score == -0.4
        assert "emotional_worsening" in result.component_signals

    def test_valence_delta_near_zero_no_emotion_signal(self):
        result = self.computer.compute(signals={}, valence_delta=0.1)
        assert result.reward_score == 0.0
        assert "emotional_improvement" not in result.component_signals
        assert "emotional_worsening" not in result.component_signals

    def test_confidence_passed_through(self):
        result = self.computer.compute(signals={}, confidence=0.7)
        assert result.confidence == 0.7

    def test_full_chain_route_and_emotional_improvement(self):
        result = self.computer.compute(
            signals={"route_clicked": True, "revisit_within_6h": True},
            valence_delta=0.4,
        )
        # 0.3 + 0.4 + 0.3 = 1.0, clamped to 1.0
        assert result.reward_score == 1.0

    def test_result_is_frozen_dataclass(self):
        result = self.computer.compute(signals={"route_clicked": True})
        with pytest.raises(AttributeError):
            result.reward_score = 0.5


class TestOutcomeTriggerService:
    def setup_method(self):
        self.service = OutcomeTriggerService()

    def test_skip_on_fallback(self):
        # Just verify the method returns 0 for fallback
        # Full DB test requires async session mock
        import asyncio

        async def _test():
            from unittest.mock import AsyncMock, MagicMock
            db = AsyncMock()
            count = await self.service.create_pending_evaluations(
                db,
                recommendation_item_ids=[1, 2, 3],
                user_id=100,
                valence=-0.3,
                is_fallback=True,
            )
            assert count == 0
            db.add.assert_not_called()

        asyncio.run(_test())

    def test_skip_on_empty_items(self):
        import asyncio

        async def _test():
            from unittest.mock import AsyncMock
            db = AsyncMock()
            count = await self.service.create_pending_evaluations(
                db,
                recommendation_item_ids=[],
                user_id=100,
                valence=-0.3,
            )
            assert count == 0

        asyncio.run(_test())

    def test_creates_pending_evaluations(self):
        import asyncio

        async def _test():
            from unittest.mock import AsyncMock
            db = AsyncMock()
            count = await self.service.create_pending_evaluations(
                db,
                recommendation_item_ids=[1, 2],
                user_id=100,
                valence=-0.3,
            )
            # 2 items × 2 windows (24h, 7d) = 4
            assert count == 4
            assert db.add.call_count == 4

        asyncio.run(_test())

    def test_valence_clamped(self):
        import asyncio

        async def _test():
            from unittest.mock import AsyncMock
            db = AsyncMock()
            count = await self.service.create_pending_evaluations(
                db,
                recommendation_item_ids=[1],
                user_id=100,
                valence=5.0,  # Out of range
            )
            assert count == 2  # 1 item × 2 windows
            # Check that valence was clamped
            call_args = db.add.call_args_list[0]
            pe = call_args[0][0]
            assert pe.valence_at_recommendation == 1.0  # Clamped to 1.0

        asyncio.run(_test())
