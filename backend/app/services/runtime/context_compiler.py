"""BehavioralContextCompiler — context budget enforcement for prompts.

Transforms raw runtime state into prompt-ready context within token budget
constraints. Prevents prompt entropy by compressing low-priority signals
when context exceeds budget.

Priority order (highest to lowest):
1. current_state, fatigue_level, last_emotion, success_signal
2. momentum, momentum_direction, resistance_level, activation_capacity
3. recent_patterns, place_type_success, intervention_type_success
4. last_archetype, last_policy
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import structlog

logger = structlog.get_logger(__name__)

# --- Budget defaults (tokens) ---

DEFAULT_BUDGETS: dict[str, int] = {
    "current_session": 300,
    "behavior_state": 250,
    "memory_recall": 150,
    "preference_signals": 150,
    "intervention_policy": 200,
    "observatory_flags": 100,
}

# Approximate tokens per character (English ~0.25, Chinese ~0.5)
# We use a conservative 0.3 for mixed content
CHARS_PER_TOKEN = 3.3

# High-priority fields (must retain)
HIGH_PRIORITY = {"current_state", "fatigue_level", "last_emotion", "success_signal"}

# Medium-priority fields (retain if budget allows)
MEDIUM_PRIORITY = {"momentum", "momentum_direction", "resistance_level", "activation_capacity"}

# Low-priority fields (compress if needed)
LOW_PRIORITY = {"recent_patterns", "place_type_success", "intervention_type_success",
                 "last_archetype", "last_policy"}


@dataclass
class CompiledContext:
    """Budget-compressed behavioral context ready for prompt injection."""

    text: str
    token_estimate: int
    budget_used: float  # 0.0-1.0, how much of budget was consumed
    fields_included: list[str]
    fields_compressed: list[str]
    fields_dropped: list[str]


def _estimate_tokens(text: str) -> int:
    """Rough token estimate for mixed English/Chinese content."""
    if not text:
        return 0
    return max(1, len(text) // CHARS_PER_TOKEN)


def _format_field(key: str, value) -> str | None:
    """Format a single field value for prompt injection."""
    if value is None:
        return None
    if isinstance(value, bool):
        return f"{key}: {'yes' if value else 'no'}"
    if isinstance(value, (int, float)):
        return f"{key}: {value}"
    if isinstance(value, str):
        return f"{key}: {value}"
    if isinstance(value, list):
        if not value:
            return None
        # Compress list to summary
        items = [str(v) for v in value[:3]]
        suffix = f" (+{len(value) - 3} more)" if len(value) > 3 else ""
        return f"{key}: {', '.join(items)}{suffix}"
    if isinstance(value, dict):
        if not value:
            return None
        # Compress dict to key summary
        keys = list(value.keys())[:3]
        return f"{key}: {', '.join(keys)}"
    return None


def _build_context_text(fields: dict[str, str | None]) -> str:
    """Build context text from formatted fields."""
    lines = []
    for key, text in fields.items():
        if text is not None:
            lines.append(text)
    return "\n".join(lines)


def compile_context(
    raw_context: dict,
    memory_snippet: str = "",
    policy_context: str = "",
    observatory_flags: list[str] | None = None,
    budgets: dict[str, int] | None = None,
) -> CompiledContext:
    """Compile raw behavioral context into prompt-ready text within budget.

    Priority-based compression:
    1. Always include high-priority fields
    2. Include medium-priority if budget allows
    3. Compress low-priority to summary
    4. Drop remaining if still over budget

    Args:
        raw_context: Raw behavioral context dict from load_behavioral_context
        memory_snippet: Memory recall string (appended separately)
        policy_context: Intervention policy string (appended separately)
        observatory_flags: Runtime health flags to inject
        budgets: Optional budget overrides per category
    """
    if not raw_context:
        return CompiledContext(
            text="",
            token_estimate=0,
            budget_used=0.0,
            fields_included=[],
            fields_compressed=[],
            fields_dropped=[],
        )

    total_budget = sum((budgets or DEFAULT_BUDGETS).values())

    # Categorize fields by priority
    included: dict[str, str | None] = {}
    compressed: list[str] = []
    dropped: list[str] = []

    # 1. High-priority: always include
    for key in HIGH_PRIORITY:
        if key in raw_context:
            text = _format_field(key, raw_context[key])
            if text:
                included[key] = text

    # 2. Medium-priority: include if budget allows
    used_tokens = _estimate_tokens(_build_context_text(included))
    for key in MEDIUM_PRIORITY:
        if key in raw_context:
            text = _format_field(key, raw_context[key])
            if text:
                field_tokens = _estimate_tokens(text)
                if used_tokens + field_tokens <= total_budget * 0.7:
                    included[key] = text
                    used_tokens += field_tokens
                else:
                    compressed.append(key)

    # 3. Low-priority: compress to summary
    for key in LOW_PRIORITY:
        if key in raw_context:
            value = raw_context[key]
            if isinstance(value, list) and len(value) > 2:
                # Compress to count + top items
                included[key] = f"{key}: {len(value)} items"
                compressed.append(key)
            elif isinstance(value, dict) and len(value) > 2:
                included[key] = f"{key}: {len(value)} entries"
                compressed.append(key)
            else:
                text = _format_field(key, value)
                if text:
                    field_tokens = _estimate_tokens(text)
                    if used_tokens + field_tokens <= total_budget * 0.9:
                        included[key] = text
                        used_tokens += field_tokens
                    else:
                        compressed.append(key)

    # 4. Append memory snippet (string, not structured)
    if memory_snippet:
        included["memory"] = memory_snippet

    # 5. Append policy context
    if policy_context:
        included["policy"] = policy_context

    # 6. Append observatory flags (if any)
    if observatory_flags:
        included["observatory"] = "Flags: " + ", ".join(observatory_flags[:3])

    # Build final text
    final_text = _build_context_text(included)
    final_tokens = _estimate_tokens(final_text)

    # Budget utilization
    budget_used = min(1.0, final_tokens / total_budget) if total_budget > 0 else 0.0

    logger.debug(
        "context.compiled",
        fields_included=len(included),
        fields_compressed=len(compressed),
        fields_dropped=len(dropped),
        tokens=final_tokens,
        budget=total_budget,
        utilization=f"{budget_used:.1%}",
    )

    return CompiledContext(
        text=final_text,
        token_estimate=final_tokens,
        budget_used=round(budget_used, 3),
        fields_included=list(included.keys()),
        fields_compressed=compressed,
        fields_dropped=dropped,
    )
