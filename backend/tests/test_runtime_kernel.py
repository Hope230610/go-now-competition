"""Unit tests for BehaviorRuntimeKernel, BehavioralPhase, and runtime components."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.behavior.action_session import ActionState
from app.services.behavior.runtime.kernel import BehaviorRuntimeKernel, RuntimeStage
from app.services.behavior.runtime.events import RuntimeEvent
from app.services.behavior.runtime.behavioral_phase import (
    BehavioralPhase,
    PhaseEngine,
    COOLDOWN_MINUTES,
    TRANSITION_RULES,
)
from app.services.behavior.runtime.governance_gate import InterventionGate
from app.services.behavior.runtime.adapter import RuntimeAdapter


# ---------------------------------------------------------------------------
# Mock objects
# ---------------------------------------------------------------------------


@dataclass
class MockActionSession:
    id: int = 1
    user_id: int = 100
    public_id: str = "test-session-1"
    action_state: str = ActionState.NAVIGATING.value
    place_id: int | None = None
    metadata_: dict | None = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    navigation_opened_at: datetime | None = None
    departure_confirmed_at: datetime | None = None
    arrival_confirmed_at: datetime | None = None
    abandoned_at: datetime | None = None
    reflected_at: datetime | None = None
    last_active_at: datetime | None = None


class MockStage:
    """Spy stage that records execution calls."""

    def __init__(self, name: str = "mock_stage") -> None:
        self.name = name
        self.executed: list[dict] = []

    async def execute(
        self,
        session: Any,
        db: Any,
        context: dict[str, Any],
    ) -> None:
        self.executed.append({
            "session_id": session.id,
            "context_keys": list(context.keys()),
        })


# ---------------------------------------------------------------------------
# 1. Kernel Initialization & Stage Resolution
# ---------------------------------------------------------------------------


class TestKernelInit:
    def test_kernel_starts_uninitialized(self):
        kernel = BehaviorRuntimeKernel()
        assert kernel.is_initialized is False

    def test_kernel_initializes(self):
        kernel = BehaviorRuntimeKernel()
        kernel.initialize()
        assert kernel.is_initialized is True

    def test_resolve_stages_navigation_to_departed(self):
        kernel = BehaviorRuntimeKernel()
        kernel.initialize()
        stages = kernel.resolve_stages(ActionState.NAVIGATING, ActionState.DEPARTED)
        assert len(stages) == 1
        assert stages[0].name == "signal_collection"

    def test_resolve_stages_arrived_to_reflected(self):
        kernel = BehaviorRuntimeKernel()
        kernel.initialize()
        stages = kernel.resolve_stages(ActionState.ARRIVED, ActionState.REFLECTED)
        assert len(stages) == 4
        names = [s.name for s in stages]
        assert names == ["signal_collection", "rrs_scoring", "behavioral_classification", "outcome_evaluation"]

    def test_resolve_stages_unknown_transition_returns_empty(self):
        kernel = BehaviorRuntimeKernel()
        kernel.initialize()
        stages = kernel.resolve_stages(ActionState.REFLECTED, ActionState.NAVIGATING)
        assert stages == []

    def test_register_custom_stage(self):
        kernel = BehaviorRuntimeKernel()
        custom = MockStage("custom")
        kernel.register_stage(ActionState.NAVIGATING, ActionState.DEPARTED, custom)
        stages = kernel.resolve_stages(ActionState.NAVIGATING, ActionState.DEPARTED)
        assert len(stages) == 1
        assert stages[0].name == "custom"


# ---------------------------------------------------------------------------
# 2. Kernel Stage Execution
# ---------------------------------------------------------------------------


class TestKernelExecution:
    @pytest.mark.asyncio
    async def test_on_state_change_executes_stages(self):
        kernel = BehaviorRuntimeKernel()
        stage_a = MockStage("a")
        stage_b = MockStage("b")
        kernel.register_stage(ActionState.NAVIGATING, ActionState.DEPARTED, stage_a)
        kernel.register_stage(ActionState.NAVIGATING, ActionState.DEPARTED, stage_b)

        session = MockActionSession()
        ctx = await kernel.on_state_change(
            session, ActionState.NAVIGATING, ActionState.DEPARTED, db=None
        )

        assert len(stage_a.executed) == 1
        assert len(stage_b.executed) == 1
        assert ctx["action_session_id"] == 1
        assert ctx["old_state"] == "NAVIGATING"
        assert ctx["new_state"] == "DEPARTED"

    @pytest.mark.asyncio
    async def test_on_state_change_no_stages_returns_empty(self):
        kernel = BehaviorRuntimeKernel()
        session = MockActionSession()
        ctx = await kernel.on_state_change(
            session, ActionState.REFLECTED, ActionState.NAVIGATING, db=None
        )
        assert ctx == {}

    @pytest.mark.asyncio
    async def test_on_state_change_continues_on_stage_failure(self):
        kernel = BehaviorRuntimeKernel()

        class FailingStage:
            name = "failing"

            async def execute(self, session, db, context):
                raise RuntimeError("boom")

        good_stage = MockStage("good")
        kernel.register_stage(
            ActionState.NAVIGATING, ActionState.DEPARTED, FailingStage()
        )
        kernel.register_stage(
            ActionState.NAVIGATING, ActionState.DEPARTED, good_stage
        )

        session = MockActionSession()
        ctx = await kernel.on_state_change(
            session, ActionState.NAVIGATING, ActionState.DEPARTED, db=None
        )

        # good stage still executed despite failing stage
        assert len(good_stage.executed) == 1

    @pytest.mark.asyncio
    async def test_context_passing_between_stages(self):
        kernel = BehaviorRuntimeKernel()

        class WriterStage:
            name = "writer"

            async def execute(self, session, db, context):
                context["written_value"] = 42

        class ReaderStage:
            name = "reader"
            read_value: int | None = None

            async def execute(self, session, db, context):
                self.__class__.read_value = context.get("written_value")

        writer = WriterStage()
        reader = ReaderStage()
        kernel.register_stage(ActionState.NAVIGATING, ActionState.DEPARTED, writer)
        kernel.register_stage(ActionState.NAVIGATING, ActionState.DEPARTED, reader)

        session = MockActionSession()
        await kernel.on_state_change(
            session, ActionState.NAVIGATING, ActionState.DEPARTED, db=None
        )

        assert ReaderStage.read_value == 42


# ---------------------------------------------------------------------------
# 3. RuntimeEvent
# ---------------------------------------------------------------------------


class TestRuntimeEvent:
    def test_event_creation(self):
        event = RuntimeEvent(
            event_type="hesitation_detected",
            user_id=100,
            action_session_id="abc-123",
        )
        assert event.event_type == "hesitation_detected"
        assert event.user_id == 100
        assert event.source == "kernel"

    def test_event_default_source(self):
        event = RuntimeEvent(event_type="test", user_id=1)
        assert event.source == "kernel"

    def test_event_custom_source(self):
        event = RuntimeEvent(event_type="test", user_id=1, source="scheduler")
        assert event.source == "scheduler"

    def test_event_invalid_source_rejected(self):
        with pytest.raises(Exception):
            RuntimeEvent(event_type="test", user_id=1, source="invalid")


# ---------------------------------------------------------------------------
# 4. Event Dispatch
# ---------------------------------------------------------------------------


class TestEventDispatch:
    @pytest.mark.asyncio
    async def test_dispatch_calls_handler(self):
        kernel = BehaviorRuntimeKernel()
        handled = []

        async def handler(event):
            handled.append(event.event_type)

        kernel.register_event_handler("test_event", handler)
        event = RuntimeEvent(event_type="test_event", user_id=1)

        await kernel.dispatch(event)
        await asyncio.sleep(0.05)  # let the task run

        assert "test_event" in handled

    @pytest.mark.asyncio
    async def test_dispatch_unhandled_event_no_error(self):
        kernel = BehaviorRuntimeKernel()
        event = RuntimeEvent(event_type="unknown_event", user_id=1)
        # Should not raise
        await kernel.dispatch(event)

    @pytest.mark.asyncio
    async def test_dispatch_non_blocking(self):
        kernel = BehaviorRuntimeKernel()

        async def slow_handler(event):
            await asyncio.sleep(1.0)

        kernel.register_event_handler("slow", slow_handler)
        event = RuntimeEvent(event_type="slow", user_id=1)

        # Should return immediately, not wait 1 second
        start = asyncio.get_event_loop().time()
        await kernel.dispatch(event)
        elapsed = asyncio.get_event_loop().time() - start
        assert elapsed < 0.1


# ---------------------------------------------------------------------------
# 5. BehavioralPhase
# ---------------------------------------------------------------------------


class TestBehavioralPhase:
    def test_phase_enum_values(self):
        assert BehavioralPhase.EXPLORING.value == "EXPLORING"
        assert BehavioralPhase.HESITATING.value == "HESITATING"
        assert BehavioralPhase.REENTRY.value == "REENTRY"
        assert BehavioralPhase.DISENGAGED.value == "DISENGAGED"
        assert BehavioralPhase.RECOVERING.value == "RECOVERING"

    def test_phase_is_string_enum(self):
        assert isinstance(BehavioralPhase.EXPLORING, str)


# ---------------------------------------------------------------------------
# 6. Phase Transition Rules
# ---------------------------------------------------------------------------


class TestPhaseTransitionRules:
    def test_hesitation_rule_triggers_on_2_abandons(self):
        now = datetime.now(timezone.utc)
        session = MockActionSession(action_state=ActionState.NAVIGATING.value)
        history = [
            MockActionSession(
                action_state=ActionState.ABANDONED.value,
                created_at=now - timedelta(days=1),
            ),
            MockActionSession(
                action_state=ActionState.ABANDONED.value,
                created_at=now - timedelta(days=2),
            ),
        ]
        from app.services.behavior.runtime.behavioral_phase import _check_hesitation

        assert _check_hesitation(session, history, {}) is True

    def test_hesitation_rule_no_trigger_on_1_abandon(self):
        now = datetime.now(timezone.utc)
        session = MockActionSession(action_state=ActionState.NAVIGATING.value)
        history = [
            MockActionSession(
                action_state=ActionState.ABANDONED.value,
                created_at=now - timedelta(days=1),
            ),
        ]
        from app.services.behavior.runtime.behavioral_phase import _check_hesitation

        assert _check_hesitation(session, history, {}) is False

    def test_reentry_rule_triggers_from_hesitating(self):
        session = MockActionSession(action_state=ActionState.NAVIGATING.value)
        from app.services.behavior.runtime.behavioral_phase import _check_reentry

        assert _check_reentry(session, [], {"current_phase": BehavioralPhase.HESITATING.value}) is True

    def test_reentry_rule_no_trigger_from_exploring(self):
        session = MockActionSession(action_state=ActionState.NAVIGATING.value)
        from app.services.behavior.runtime.behavioral_phase import _check_reentry

        assert _check_reentry(session, [], {"current_phase": BehavioralPhase.EXPLORING.value}) is False

    def test_recovering_rule_triggers_on_positive_delta(self):
        session = MockActionSession(action_state=ActionState.ARRIVED.value)
        from app.services.behavior.runtime.behavioral_phase import _check_recovering

        assert _check_recovering(session, [], {"emotion_delta": 0.3}) is True

    def test_recovering_rule_no_trigger_on_negative_delta(self):
        session = MockActionSession(action_state=ActionState.ARRIVED.value)
        from app.services.behavior.runtime.behavioral_phase import _check_recovering

        assert _check_recovering(session, [], {"emotion_delta": -0.1}) is False

    def test_disengaged_rule_triggers_on_timeout(self):
        now = datetime.now(timezone.utc)
        session = MockActionSession(
            action_state=ActionState.NAVIGATING.value,
            last_active_at=now - timedelta(minutes=35),
        )
        from app.services.behavior.runtime.behavioral_phase import _check_disengaged

        assert _check_disengaged(session, [], {}) is True

    def test_disengaged_rule_no_trigger_on_active_session(self):
        now = datetime.now(timezone.utc)
        session = MockActionSession(
            action_state=ActionState.NAVIGATING.value,
            last_active_at=now - timedelta(minutes=5),
        )
        from app.services.behavior.runtime.behavioral_phase import _check_disengaged

        assert _check_disengaged(session, [], {}) is False


# ---------------------------------------------------------------------------
# 7. Phase Cooldown
# ---------------------------------------------------------------------------


class TestPhaseCooldown:
    def test_cooldown_allows_first_transition(self):
        session = MockActionSession(metadata_={})
        engine = PhaseEngine.__new__(PhaseEngine)
        assert engine._check_cooldown(session) is True

    def test_cooldown_blocks_rapid_transition(self):
        now = datetime.now(timezone.utc)
        session = MockActionSession(
            metadata_={"last_phase_transition_at": (now - timedelta(minutes=5)).isoformat()}
        )
        engine = PhaseEngine.__new__(PhaseEngine)
        assert engine._check_cooldown(session) is False

    def test_cooldown_allows_after_period(self):
        now = datetime.now(timezone.utc)
        session = MockActionSession(
            metadata_={"last_phase_transition_at": (now - timedelta(minutes=20)).isoformat()}
        )
        engine = PhaseEngine.__new__(PhaseEngine)
        assert engine._check_cooldown(session) is True

    def test_cooldown_bypassed_by_governance_override(self):
        now = datetime.now(timezone.utc)
        session = MockActionSession(
            metadata_={"last_phase_transition_at": (now - timedelta(minutes=1)).isoformat()}
        )
        engine = PhaseEngine.__new__(PhaseEngine)
        assert engine._check_cooldown(session, governance_override=True) is True


# ---------------------------------------------------------------------------
# 8. Phase History
# ---------------------------------------------------------------------------


class TestPhaseHistory:
    def test_apply_transition_sets_phase(self):
        engine = PhaseEngine.__new__(PhaseEngine)
        session = MockActionSession(metadata_={})
        engine.apply_transition(session, BehavioralPhase.HESITATING, "test")

        assert session.metadata_["behavioral_phase"] == "HESITATING"
        assert "last_phase_transition_at" in session.metadata_
        assert len(session.metadata_["phase_history"]) == 1
        assert session.metadata_["phase_history"][0]["from_phase"] == "EXPLORING"
        assert session.metadata_["phase_history"][0]["to_phase"] == "HESITATING"

    def test_apply_transition_appends_to_history(self):
        engine = PhaseEngine.__new__(PhaseEngine)
        session = MockActionSession(
            metadata_={
                "behavioral_phase": "HESITATING",
                "phase_history": [{"from_phase": "EXPLORING", "to_phase": "HESITATING"}],
            }
        )
        engine.apply_transition(session, BehavioralPhase.REENTRY, "returned")

        assert len(session.metadata_["phase_history"]) == 2
        assert session.metadata_["phase_history"][1]["to_phase"] == "REENTRY"


# ---------------------------------------------------------------------------
# 9. Governance Gate
# ---------------------------------------------------------------------------


class TestGovernanceGate:
    @pytest.mark.asyncio
    async def test_non_governed_intervention_passes(self):
        gate = InterventionGate.__new__(InterventionGate)
        gate._db = None
        gate._enforcer = MagicMock()
        session = MockActionSession()

        result = await gate.check("custom_intervention", session)
        assert result is True

    @pytest.mark.asyncio
    async def test_governed_intervention_validated(self):
        from app.services.behavior.governance_v2_enforcer import GovernanceV2Enforcer

        gate = InterventionGate.__new__(InterventionGate)
        gate._db = None
        gate._enforcer = GovernanceV2Enforcer()
        session = MockActionSession()

        # reentry_prompt is governed but not a signal key - uses intervention_type as key
        # "reentry_prompt" is not in PERMITTED_DIMENSIONS, so it should be rejected
        result = await gate.check("reentry_prompt", session)
        assert result is False


# ---------------------------------------------------------------------------
# 10. RuntimeAdapter
# ---------------------------------------------------------------------------


class TestRuntimeAdapter:
    @pytest.mark.asyncio
    async def test_adapter_fallback_when_kernel_not_active(self):
        adapter = RuntimeAdapter(kernel=None)
        assert adapter.kernel_active is False

    @pytest.mark.asyncio
    async def test_adapter_fallback_runs_inline(self):
        adapter = RuntimeAdapter(kernel=None)
        session = MockActionSession()

        with patch(
            "app.services.behavior.pseudo_reality_collector.collect_on_transition",
            new_callable=AsyncMock,
        ):
            ctx = await adapter.handle_transition(
                session, ActionState.NAVIGATING, ActionState.DEPARTED, db=MagicMock()
            )
            # Fallback runs without error for intermediate transitions
            assert isinstance(ctx, dict)
