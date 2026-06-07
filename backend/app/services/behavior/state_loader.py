"""State loader — converts UserBehaviorState to injectable pipeline context.

Phase A: Runtime Causality

Provides functions to:
1. Convert UserBehaviorState model to a dict suitable for prompt injection
2. Compute trajectory summary from stored trajectory array
3. Load state from DB and populate PipelineContext
"""

from __future__ import annotations

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)


def load_behavioral_context(state) -> dict:
    """Convert UserBehaviorState to a context dict for prompt injection.

    Args:
        state: UserBehaviorState model instance (or None)

    Returns:
        Dict with formatted behavioral context for LLM prompts.
    """
    if state is None:
        return {}

    # Extract per-type success rates from most recent trajectory entry
    trajectory = state.trajectory or []
    place_type_success = {}
    intervention_type_success = {}
    if trajectory:
        latest = trajectory[-1]
        place_type_success = latest.get("place_type_success", {})
        intervention_type_success = latest.get("intervention_type_success", {})

    return {
        "current_state": state.current_state,
        "momentum": state.momentum,
        "momentum_direction": _momentum_direction(state.momentum),
        "resistance_level": state.resistance_level,
        "activation_capacity": state.activation_capacity,
        "fatigue_level": getattr(state, "fatigue_level", 0.0),
        "recent_patterns": state.recent_patterns or [],
        "last_emotion": state.last_emotion,
        "last_archetype": state.last_archetype,
        "last_policy": getattr(state, "last_policy", None),
        "success_signal": state.success_signal,
        "place_type_success": place_type_success,
        "intervention_type_success": intervention_type_success,
    }


def build_trajectory_summary(state) -> dict:
    """Compute trajectory summary from stored trajectory array.

    Returns dict with:
        - direction: upward/downward/stable
        - velocity: rate of state change
        - recent_states: last 5 state names
    """
    if state is None:
        return {"direction": "unknown", "velocity": 0.0, "recent_states": []}

    trajectory = state.trajectory or []
    if not trajectory:
        return {"direction": "unknown", "velocity": 0.0, "recent_states": []}

    # Extract state names from trajectory
    recent_states = [entry.get("state", "unknown") for entry in trajectory[-5:]]

    # Compute direction from momentum
    direction = _momentum_direction(state.momentum)

    # Compute velocity (state changes per session)
    state_changes = 0
    for i in range(1, len(trajectory)):
        prev = trajectory[i - 1].get("state")
        curr = trajectory[i].get("state")
        if prev != curr:
            state_changes += 1
    velocity = state_changes / max(len(trajectory) - 1, 1)

    return {
        "direction": direction,
        "velocity": round(velocity, 3),
        "recent_states": recent_states,
    }


def _momentum_direction(momentum: float) -> str:
    """Convert momentum float to human-readable direction."""
    if momentum > 0.1:
        return "upward"
    elif momentum < -0.1:
        return "downward"
    return "stable"


def format_behavioral_context_for_prompt(
    context: dict, memory_snippet: str = "", policy_context: str = ""
) -> str:
    """Format behavioral context dict into a natural language string for LLM prompts.

    This is injected into the motivation prompt template.

    Continuity Injection: accepts optional memory_snippet string parameter.
    When non-empty, appends after statistics block.
    When empty, appends neutral continuity phrase (cold-start presence anchor).

    Behavior Control Layer v1: accepts optional policy_context string parameter.
    When non-empty, appends policy guidance after memory block.

    HARD RULE: memory_snippet is string-appended, NOT a structured dict field.
    """
    if not context:
        return ""

    state = context.get("current_state", "unknown")
    momentum = context.get("momentum_direction", "stable")
    patterns = context.get("recent_patterns", [])
    success = context.get("success_signal", 0.0)
    fatigue = context.get("fatigue_level", 0.0)

    lines = [f"User behavioral state: {state}"]
    lines.append(f"Momentum trend: {momentum}")
    lines.append(f"Recent success rate: {success:.0%}")
    if fatigue > 0.5:
        lines.append(f"Fatigue level: {fatigue:.0%} (high)")

    if patterns:
        lines.append("Observed patterns:")
        for p in patterns[:3]:
            lines.append(f"  - {p.replace('_', ' ')}")

    lines.append("")
    lines.append(
        "Reference this context naturally in your message. "
        "Do NOT directly state data or statistics. "
        "Express understanding through gentle, non-clinical phrasing."
    )

    # Continuity Injection: append memory or neutral phrase
    if memory_snippet:
        lines.append("")
        lines.append(memory_snippet)
    else:
        lines.append("")
        lines.append(_NEUTRAL_CONTINUITY_PHRASE)

    # Behavior Control Layer v1: append policy guidance
    if policy_context:
        lines.append("")
        lines.append(policy_context)

    return "\n".join(lines)


def format_policy_context(
    policy: str,
    strength: float,
    motivation_style: str,
    empathy_weight: float,
    action_weight: float,
) -> str:
    """Format intervention policy as natural language guidance for the motivation LLM.

    Returns a string that tells the LLM how to adjust its tone and content
    based on the selected intervention policy.
    """
    style_map = {
        "warm_presence": "今天不需要行动计划。只表达理解和陪伴，不提任何出门建议。",
        "gentle_suggestion": "提供一个非常温和的建议，用\"如果你想的话\"开头，不施加任何压力。",
        "memory_anchored": "用过去的成功经历温和地鼓励，强调\"上次你做到了\"。",
        "neutral": "正常推荐，温和但有行动导向。",
        "encouraging": "积极鼓励出门，但保持尊重，不用命令语气。",
        "adventurous": "鼓励尝试新事物，用好奇和探索的语气。",
        "simplified": "简化信息，只给一个建议，减少认知负担。",
        "celebratory": "认可用户的进步，用轻松的语气表达\"你看，你做到了\"。",
    }

    guidance = style_map.get(motivation_style, "正常推荐。")
    return (
        f"[Intervention Policy: {policy}]\n"
        f"Strength: {strength:.0%}\n"
        f"Empathy: {empathy_weight:.0%} | Action: {action_weight:.0%}\n"
        f"Guidance: {guidance}"
    )


# ---------------------------------------------------------------------------
# Memory Recall — Continuity Injection (string-appended, not structured)
# ---------------------------------------------------------------------------

import re
from datetime import datetime, timezone

# Neutral continuity phrase for cold-start (no memory available)
_NEUTRAL_CONTINUITY_PHRASE = "最近几天你主要在处理日常状态。"


def is_recallable_outing(recommendation) -> bool:
    """Safety filter: determines if an outing qualifies for memory recall.

    Hard boundary: went_outcome=True AND mood_after NOT IN ('worse', None).
    This function is the single source of truth for recall eligibility.
    """
    if recommendation is None:
        return False
    if recommendation.went_outcome is not True:
        return False
    if recommendation.mood_after is None:
        return False
    if recommendation.mood_after == "worse":
        return False
    return True


def _compute_time_delta(feedback_at: datetime | None) -> str:
    """Compute human-readable time delta from feedback_at to now."""
    if feedback_at is None:
        return "recently"
    now = datetime.now(timezone.utc)
    # Ensure feedback_at is timezone-aware
    if feedback_at.tzinfo is None:
        feedback_at = feedback_at.replace(tzinfo=timezone.utc)
    delta = now - feedback_at
    days = delta.days
    if days == 0:
        return "today"
    elif days == 1:
        return "yesterday"
    elif days < 7:
        return f"{days} days ago"
    elif days < 14:
        return "about a week ago"
    else:
        return "recently"


def _get_outing_description(recommendation) -> str:
    """Extract a natural language activity description from recommendation items."""
    if not recommendation.items:
        return "for a walk"
    first_item = recommendation.items[0]
    meta = first_item.metadata_ if first_item.metadata_ else {}
    location = meta.get("location_name")
    activity = meta.get("activity_type")
    if location:
        return f"to {location}"
    if activity:
        return f"for a {activity}"
    return "for a walk"


def build_memory_context(recommendation, emotion_analysis) -> str | None:
    """Build a memory snippet string from a qualifying outing.

    Returns a formatted string suitable for appending to behavioral_context.
    Returns None if data is incomplete.

    HARD RULE: Returns a STRING, not structured data.
    The memory_snippet is NEVER stored as a dict key.
    """
    if recommendation is None or emotion_analysis is None:
        return None
    if not is_recallable_outing(recommendation):
        return None

    time_delta = _compute_time_delta(recommendation.feedback_at)
    emotion = emotion_analysis.primary_emotion or "unsettled"
    outing_desc = _get_outing_description(recommendation)

    # Map mood_after to outcome narrative
    mood_map = {
        "better": "felt better",
        "much_better": "felt much better",
        "same": "felt about the same",
    }
    outcome = mood_map.get(recommendation.mood_after, "felt a bit better")

    snippet = (
        f"[Memory]\n"
        f"{time_delta}, when you felt {emotion}, you went {outing_desc}. "
        f"You {outcome} afterward."
    )
    return snippet
