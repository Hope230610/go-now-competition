"""Tests for BehavioralContextCompiler — context budget enforcement.

Covers: under-budget, over-budget, and priority-compression scenarios.
"""

import pytest

from app.services.runtime.context_compiler import (
    compile_context,
    _estimate_tokens,
    HIGH_PRIORITY,
    MEDIUM_PRIORITY,
    LOW_PRIORITY,
)


class TestTokenEstimation:
    def test_empty_string(self):
        assert _estimate_tokens("") == 0

    def test_short_text(self):
        assert _estimate_tokens("hello") >= 1

    def test_chinese_text(self):
        # Chinese chars are wider, so fewer chars per token
        text = "用户行为状态：焦虑"
        tokens = _estimate_tokens(text)
        assert tokens >= 1


class TestPriorityFields:
    def test_high_priority_always_included(self):
        context = {
            "current_state": "resistant",
            "fatigue_level": 0.7,
            "last_emotion": "anxiety",
            "success_signal": 0.4,
            "recent_patterns": ["prefers_cafe"] * 20,  # large list
        }

        result = compile_context(context, budgets={"behavior_state": 100})

        for field in HIGH_PRIORITY:
            assert field in result.fields_included

    def test_medium_priority_included_when_budget_allows(self):
        context = {
            "current_state": "resistant",
            "momentum": 0.2,
            "resistance_level": 0.5,
        }

        result = compile_context(context)

        assert "current_state" in result.fields_included
        assert "momentum" in result.fields_included

    def test_low_priority_compressed_when_large(self):
        context = {
            "current_state": "resistant",
            "recent_patterns": list(range(10)),
        }

        result = compile_context(context)

        # Large list should be compressed
        assert "recent_patterns" in result.fields_compressed


class TestBudgetEnforcement:
    def test_under_budget(self):
        context = {
            "current_state": "resistant",
            "momentum": 0.2,
        }

        result = compile_context(context)

        assert result.budget_used < 1.0
        assert len(result.fields_dropped) == 0

    def test_over_budget_compresses(self):
        context = {
            "current_state": "resistant",
            "fatigue_level": 0.8,
            "last_emotion": "anxiety",
            "success_signal": 0.4,
            "momentum": 0.2,
            "momentum_direction": "upward",
            "resistance_level": 0.5,
            "activation_capacity": 0.6,
            "recent_patterns": list(range(20)),
            "place_type_success": {"cafe": 0.8, "outdoor": 0.6, "indoor": 0.7},
            "intervention_type_success": {"warm": 0.7, "gentle": 0.6},
            "last_archetype": "cafe_retreat",
            "last_policy": "warm_presence",
        }

        # Very tight budget to force compression
        result = compile_context(context, budgets={"behavior_state": 50})

        assert result.budget_used <= 1.0
        # Some fields should be compressed or dropped
        assert len(result.fields_compressed) > 0 or len(result.fields_dropped) > 0

    def test_memory_snippet_included(self):
        context = {"current_state": "resistant"}
        memory = "[Memory] 3 days ago, you went to 西溪湿地."

        result = compile_context(context, memory_snippet=memory)

        assert "memory" in result.fields_included
        assert "西溪湿地" in result.text

    def test_policy_context_included(self):
        context = {"current_state": "resistant"}
        policy = "[Policy: warm_presence] Strength: 80%"

        result = compile_context(context, policy_context=policy)

        assert "policy" in result.fields_included
        assert "warm_presence" in result.text

    def test_observatory_flags_included(self):
        context = {"current_state": "resistant"}
        flags = ["recommendation_loop", "fatigue_cascade"]

        result = compile_context(context, observatory_flags=flags)

        assert "observatory" in result.fields_included
        assert "recommendation_loop" in result.text


class TestEmptyContext:
    def test_empty_context(self):
        result = compile_context({})

        assert result.text == ""
        assert result.token_estimate == 0
        assert result.fields_included == []
