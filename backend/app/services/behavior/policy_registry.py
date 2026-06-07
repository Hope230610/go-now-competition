"""PolicyRegistry — defines intervention policies and state→policy mapping.

Single source of truth for:
  - Available intervention policies
  - Default policy per behavior state
  - Pressure ceilings per state
  - Pipeline step skip lists per policy
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class PolicyDefinition:
    """Definition of a single intervention policy."""

    name: str
    description: str
    default_strength: float
    skip_steps: list[str] = field(default_factory=list)
    motivation_style: str = "neutral"
    max_recommendations: int = 2
    inject_memory: bool = False
    novelty_boost: float = 0.0


# ---------------------------------------------------------------------------
# Policy catalog
# ---------------------------------------------------------------------------

POLICIES: dict[str, PolicyDefinition] = {
    "first_contact": PolicyDefinition(
        name="first_contact",
        description="首次接触：高共情、单推荐、建立信任",
        default_strength=0.5,
        motivation_style="warm_presence",
        max_recommendations=1,
    ),
    "empathy_only": PolicyDefinition(
        name="empathy_only",
        description="仅情绪共鸣，不推荐任何行动",
        default_strength=0.3,
        skip_steps=["scenario", "constraint_gate", "archetype_selection",
                     "selection_trace", "scoring_rerank", "expression", "place_lookup"],
        motivation_style="warm_presence",
        max_recommendations=0,
    ),
    "gentle_push": PolicyDefinition(
        name="gentle_push",
        description="轻推：一个低压力建议",
        default_strength=0.5,
        motivation_style="gentle_suggestion",
        max_recommendations=1,
    ),
    "memory_reinforce": PolicyDefinition(
        name="memory_reinforce",
        description="利用历史成功记忆强化行动意愿",
        default_strength=0.6,
        motivation_style="memory_anchored",
        max_recommendations=1,
        inject_memory=True,
    ),
    "neutral_suggestion": PolicyDefinition(
        name="neutral_suggestion",
        description="中性推荐，正常 pipeline",
        default_strength=0.7,
        motivation_style="neutral",
        max_recommendations=2,
    ),
    "direct_suggestion": PolicyDefinition(
        name="direct_suggestion",
        description="直接推荐，可包含多个地点",
        default_strength=0.8,
        motivation_style="encouraging",
        max_recommendations=3,
    ),
    "adventure_prompt": PolicyDefinition(
        name="adventure_prompt",
        description="鼓励探索新事物",
        default_strength=0.7,
        motivation_style="adventurous",
        max_recommendations=2,
        novelty_boost=0.2,
    ),
    "reduce_density": PolicyDefinition(
        name="reduce_density",
        description="降低信息密度，简化推荐",
        default_strength=0.4,
        motivation_style="simplified",
        max_recommendations=1,
    ),
    "milestone_acknowledge": PolicyDefinition(
        name="milestone_acknowledge",
        description="认可进步，强化正向行为",
        default_strength=0.6,
        motivation_style="celebratory",
        max_recommendations=2,
        inject_memory=True,
    ),
}


# ---------------------------------------------------------------------------
# Pressure ceilings per behavior state (hard caps)
# ---------------------------------------------------------------------------

STATE_PRESSURE_CEILING: dict[str, float] = {
    "first_session": 0.3,
    "frozen": 0.4,
    "resistant": 0.6,
    "activated": 0.8,
    "exploratory": 0.7,
    "overloaded": 0.3,
    "recovering": 0.6,
}


# ---------------------------------------------------------------------------
# State → default policy mapping
# ---------------------------------------------------------------------------

# (behavior_state, p_go_out range) → default policy
# Evaluated top-to-bottom; first match wins.
STATE_POLICY_RULES: list[tuple[str, float | None, float | None, str]] = [
    # (state, p_go_min, p_go_max, policy)
    # first_session — always first_contact (priority-0, cold start)
    ("first_session", None, None, "first_contact"),
    # frozen — extremely low probability
    ("frozen", None, 0.15, "empathy_only"),
    # frozen with positive emotion → window of opportunity
    ("frozen", 0.15, 0.40, "gentle_push"),
    # resistant — low confidence or flat momentum
    ("resistant", None, 0.35, "memory_reinforce"),
    # resistant with upward momentum
    ("resistant", 0.35, None, "neutral_suggestion"),
    # activated
    ("activated", None, None, "direct_suggestion"),
    # exploratory
    ("exploratory", None, None, "adventure_prompt"),
    # overloaded
    ("overloaded", None, None, "reduce_density"),
    # recovering
    ("recovering", None, None, "milestone_acknowledge"),
]

# Fallback when no state match
DEFAULT_POLICY = "neutral_suggestion"

# Maximum consecutive empathy_only before forcing a switch
MAX_CONSECUTIVE_EMPATHY_ONLY = 3


def get_policy(name: str) -> PolicyDefinition:
    """Get a policy definition by name."""
    if name not in POLICIES:
        raise ValueError(f"Unknown policy: {name}. Available: {list(POLICIES.keys())}")
    return POLICIES[name]
