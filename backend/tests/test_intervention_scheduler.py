"""Unit tests for intervention scheduler — timing rules, idempotency, silence conditions, copy generation."""

import pytest
from datetime import datetime, timedelta, timezone

from app.services.behavior.intervention_scheduler import (
    _evaluate_single_session,
    generate_intervention_copy,
)


class TestEvaluateSingleSession:
    def _make_session(
        self,
        state="NAVIGATING",
        nav_minutes_ago=15,
        last_active_minutes_ago=None,
        pending_intervention=None,
        arrival_minutes_ago=None,
        abandoned_minutes_ago=None,
    ):
        now = datetime.now(timezone.utc)
        session = type("Session", (), {
            "action_state": state,
            "navigation_opened_at": now - timedelta(minutes=nav_minutes_ago),
            "last_active_at": (
                now - timedelta(minutes=last_active_minutes_ago)
                if last_active_minutes_ago
                else None
            ),
            "pending_intervention": pending_intervention,
            "arrival_confirmed_at": (
                now - timedelta(minutes=arrival_minutes_ago)
                if arrival_minutes_ago
                else None
            ),
            "abandoned_at": (
                now - timedelta(minutes=abandoned_minutes_ago)
                if abandoned_minutes_ago
                else None
            ),
            "reflected_at": None,
            "metadata_": None,
            "place_name": "Test Place",
        })()
        return session

    @pytest.mark.asyncio
    async def test_navigating_over_10min_sets_departure_hesitation(self):
        session = self._make_session(state="NAVIGATING", nav_minutes_ago=15)
        intervention, priority = await _evaluate_single_session(session)
        assert intervention == "departure_hesitation"
        assert priority == 0.5

    @pytest.mark.asyncio
    async def test_navigating_under_10min_no_intervention(self):
        session = self._make_session(state="NAVIGATING", nav_minutes_ago=5)
        intervention, priority = await _evaluate_single_session(session)
        assert intervention is None

    @pytest.mark.asyncio
    async def test_arrived_without_reflection_over_30min(self):
        session = self._make_session(
            state="ARRIVED",
            arrival_minutes_ago=40,
            nav_minutes_ago=60,
        )
        intervention, priority = await _evaluate_single_session(session)
        assert intervention == "arrival_reflection"
        assert priority == 0.0  # P0

    @pytest.mark.asyncio
    async def test_arrived_with_reflection_no_intervention(self):
        session = self._make_session(
            state="ARRIVED",
            arrival_minutes_ago=40,
            nav_minutes_ago=60,
        )
        session.metadata_ = {"reflection_text": "nice"}
        session.reflected_at = datetime.now(timezone.utc)
        intervention, priority = await _evaluate_single_session(session)
        assert intervention is None


class TestGenerateInterventionCopy:
    def test_departure_copy_includes_place(self):
        copy = generate_intervention_copy(
            "departure_hesitation", "街角咖啡馆", 15
        )
        assert "街角咖啡馆" in copy
        assert "不着急" in copy

    def test_abandonment_copy_no_guilt(self):
        copy = generate_intervention_copy(
            "abandonment_recovery", "滨江步道", 180
        )
        assert "滨江步道" in copy
        assert "没事" in copy or "没关系" in copy

    def test_reflection_copy_warm(self):
        copy = generate_intervention_copy(
            "arrival_reflection", "公园", 30
        )
        assert "公园" in copy
        assert "怎么样" in copy

    def test_unknown_type_fallback(self):
        copy = generate_intervention_copy("unknown", "place", 10)
        assert "place" in copy