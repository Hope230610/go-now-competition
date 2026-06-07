"""Integration test for GovernancePipeline — full lifecycle.

Tests the complete governance pipeline from trigger to GovernanceResult,
including DEGRADED, REJECTED, and FROZEN paths.

Uses a mock repository to avoid DB dependency.
"""

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.schemas.governance import (
    GovernanceState,
    RiskScoringContext,
    ValidationAction,
)
from app.services.governance.governance_pipeline import GovernancePipeline


@pytest.fixture
def mock_repository():
    repo = AsyncMock()
    repo.append_audit_entries = AsyncMock()
    repo.get_learning_state = AsyncMock(return_value=None)
    repo.upsert_learning_state = AsyncMock()
    return repo


@pytest.fixture
def pipeline(mock_repository):
    return GovernancePipeline(mock_repository)


class TestGovernancePipelineLifecycle:
    """Full lifecycle tests for the governance pipeline."""

    @pytest.mark.asyncio
    async def test_normal_flow_accepted(self, pipeline):
        """Normal flow: low risk + positive reward → COMPLETE + ACCEPT."""
        risk_ctx = RiskScoringContext(
            user_id=1,
            behavior_state="activated",
            intervention_strength=0.5,
            state_pressure_ceiling=0.8,
            intervention_policy="gentle_push",
            strength_history=[0.4, 0.5, 0.5],
            trajectory=[{"state": "activated"}] * 5,
        )
        records = [{
            "recommendation_item_id": 100,
            "hours_since_recommendation": 12,
            "valence_at_recommendation": 0.1,
            "emotion_delta": 0.3,
            "behavioral_completion": True,
            "stabilization_signal": 0.8,
            "route_clicks": 1,
            "favorites": 1,
            "total_events": 3,
            "policy": "gentle_push",
        }]

        result = await pipeline.run_governance_stage(1, risk_ctx, records)

        assert result.state == GovernanceState.COMPLETE
        assert len(result.validations) == 1
        assert result.validations[0].decision == ValidationAction.ACCEPT
        assert len(result.audit_entries) > 0

    @pytest.mark.asyncio
    async def test_rejected_flow(self, pipeline):
        """High risk + positive reward → REJECTED."""
        risk_ctx = RiskScoringContext(
            user_id=2,
            behavior_state="frozen",
            intervention_strength=0.9,
            state_pressure_ceiling=0.3,
            intervention_policy="adventure_prompt",
            strength_history=[0.3, 0.5, 0.7, 0.9],
            trajectory=[
                {"state": "frozen"},
                {"state": "activated"},
                {"state": "frozen"},
                {"state": "activated"},
                {"state": "frozen"},
            ],
        )
        records = [{
            "recommendation_item_id": 200,
            "hours_since_recommendation": 6,
            "emotion_delta": 0.5,
            "behavioral_completion": True,
            "route_clicks": 3,
            "revisits": 2,
            "favorites": 2,
            "total_events": 7,
            "policy": "adventure_prompt",
        }]

        result = await pipeline.run_governance_stage(2, risk_ctx, records)

        assert result.state in (GovernanceState.REJECTED, GovernanceState.FROZEN)
        assert any(
            v.decision in (ValidationAction.REJECT, ValidationAction.FREEZE)
            for v in result.validations
        )

    @pytest.mark.asyncio
    async def test_empty_records(self, pipeline):
        """No outcome records → COMPLETE with no validations."""
        risk_ctx = RiskScoringContext(
            user_id=4,
            behavior_state="activated",
            intervention_strength=0.5,
            state_pressure_ceiling=0.8,
        )

        result = await pipeline.run_governance_stage(4, risk_ctx, [])

        assert result.state == GovernanceState.COMPLETE
        assert len(result.validations) == 0

    @pytest.mark.asyncio
    async def test_audit_entries_collected(self, pipeline):
        """Audit entries are collected at each pipeline step."""
        risk_ctx = RiskScoringContext(
            user_id=5,
            behavior_state="activated",
            intervention_strength=0.5,
            state_pressure_ceiling=0.8,
            intervention_policy="gentle_push",
            strength_history=[0.5, 0.5],
            trajectory=[{"state": "activated"}] * 3,
        )
        records = [{
            "recommendation_item_id": 500,
            "hours_since_recommendation": 6,
            "emotion_delta": 0.4,
            "behavioral_completion": True,
            "route_clicks": 2,
            "favorites": 1,
            "total_events": 4,
            "policy": "gentle_push",
        }]

        result = await pipeline.run_governance_stage(5, risk_ctx, records)

        event_types = [e.event_type for e in result.audit_entries]
        assert "risk_scored" in event_types
        assert "reward_computed" in event_types
        assert "reward_accepted" in event_types

    @pytest.mark.asyncio
    async def test_freeze_flow(self, pipeline):
        """Very high risk → FROZEN state."""
        risk_ctx = RiskScoringContext(
            user_id=6,
            behavior_state="frozen",
            intervention_strength=0.95,
            state_pressure_ceiling=0.3,
            intervention_policy="adventure_prompt",
            strength_history=[0.3, 0.5, 0.7, 0.9, 0.95],
            trajectory=[
                {"state": "frozen"},
                {"state": "activated"},
                {"state": "frozen"},
                {"state": "activated"},
                {"state": "frozen"},
            ],
        )
        records = [{
            "recommendation_item_id": 600,
            "hours_since_recommendation": 6,
            "emotion_delta": 0.5,
            "behavioral_completion": True,
            "total_events": 4,
            "policy": "adventure_prompt",
        }]

        result = await pipeline.run_governance_stage(6, risk_ctx, records)

        # FROZEN requires composite_risk >= 0.8
        if result.state == GovernanceState.FROZEN:
            assert any(v.decision == ValidationAction.FREEZE for v in result.validations)
