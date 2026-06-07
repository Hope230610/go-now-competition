"""Tests for IntentModifier — Dampen rules and audit trail."""

import pytest

from app.schemas.action_intent import ActionIntentType, IntentSignal
from app.schemas.behavior import PolicyDecision
from app.services.behavior.intent_modifier import apply_intent_modifier


def _policy(name: str, strength: float = 0.5) -> PolicyDecision:
    return PolicyDecision(policy=name, strength=strength, reasoning=f"state→{name}", policy_source="rule")


def _signal(intent: ActionIntentType, confidence: float = 0.95, ambivalence: float = 0.0) -> IntentSignal:
    return IntentSignal(intent_type=intent, confidence=confidence, ambivalence=ambivalence)


class TestDampenRules:
    """Core dampen scenarios from design.md."""

    def test_stay_dampens_direct_suggestion(self):
        result = apply_intent_modifier(
            _policy("direct_suggestion"),
            _signal(ActionIntentType.STAY, confidence=0.95),
        )
        assert result.policy == "neutral_suggestion"
        assert result.policy_source == "intent_modifier"
        assert "STAY intent" in result.reasoning

    def test_stay_dampens_adventure_prompt(self):
        result = apply_intent_modifier(
            _policy("adventure_prompt"),
            _signal(ActionIntentType.STAY, confidence=0.95),
        )
        assert result.policy == "neutral_suggestion"

    def test_stay_preserves_low_policies(self):
        for name in ("memory_reinforce", "gentle_push", "empathy_only", "reduce_density"):
            result = apply_intent_modifier(
                _policy(name),
                _signal(ActionIntentType.STAY, confidence=0.95),
            )
            assert result.policy == name, f"STAY should not change {name}"

    def test_go_out_upgrades_empathy_only(self):
        result = apply_intent_modifier(
            _policy("empathy_only"),
            _signal(ActionIntentType.GO_OUT, confidence=0.95),
        )
        assert result.policy == "gentle_push"
        assert "GO_OUT intent" in result.reasoning

    def test_go_out_preserves_non_empathy(self):
        for name in ("direct_suggestion", "neutral_suggestion", "gentle_push"):
            result = apply_intent_modifier(
                _policy(name),
                _signal(ActionIntentType.GO_OUT, confidence=0.95),
            )
            assert result.policy == name

    def test_ambivalent_overrides_to_gentle_push(self):
        for name in ("direct_suggestion", "empathy_only", "adventure_prompt"):
            result = apply_intent_modifier(
                _policy(name),
                IntentSignal(intent_type=ActionIntentType.UNKNOWN, confidence=0.0, ambivalence=0.8),
            )
            assert result.policy == "gentle_push"
            assert "ambivalent" in result.reasoning

    def test_weak_signal_passes_through(self):
        for name in ("direct_suggestion", "empathy_only", "adventure_prompt"):
            result = apply_intent_modifier(
                _policy(name),
                _signal(ActionIntentType.STAY, confidence=0.3),
            )
            assert result.policy == name

    def test_unknown_passes_through(self):
        result = apply_intent_modifier(
            _policy("direct_suggestion"),
            _signal(ActionIntentType.UNKNOWN, confidence=0.0),
        )
        assert result.policy == "direct_suggestion"


class TestAuditTrail:
    """Reasoning chain and policy_source for governance audit."""

    def test_reasoning_preserves_original(self):
        result = apply_intent_modifier(
            _policy("direct_suggestion"),
            _signal(ActionIntentType.STAY, confidence=0.95),
        )
        assert "state→direct_suggestion" in result.reasoning
        assert "STAY intent" in result.reasoning

    def test_policy_source_marked_on_change(self):
        result = apply_intent_modifier(
            _policy("direct_suggestion"),
            _signal(ActionIntentType.STAY, confidence=0.95),
        )
        assert result.policy_source == "intent_modifier"

    def test_policy_source_preserved_on_passthrough(self):
        result = apply_intent_modifier(
            _policy("neutral_suggestion"),
            _signal(ActionIntentType.STAY, confidence=0.95),
        )
        assert result.policy_source == "rule"
