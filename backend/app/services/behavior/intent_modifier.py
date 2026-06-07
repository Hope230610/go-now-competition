"""IntentModifier — applies intent-aware adjustments to policy decisions.

Sits between select_policy() and calibrate() in the pipeline.
Dampen strategy: adjusts policy strength, does not override behavior.

Design: Intent = WANT, Behavior = CAN, Policy = WANT × CAN.
"""

from __future__ import annotations

import structlog

from app.schemas.action_intent import ActionIntentType, IntentSignal
from app.schemas.behavior import PolicyDecision
from app.services.behavior.policy_registry import get_policy

logger = structlog.get_logger(__name__)

# Aggressive policies that STAY intent should dampen
_AGGRESSIVE_POLICIES = {"direct_suggestion", "adventure_prompt"}


def apply_intent_modifier(
    policy: PolicyDecision,
    intent: IntentSignal,
) -> PolicyDecision:
    """Adjust PolicyDecision based on IntentSignal.

    Dampen strategy:
      - STAY (strong) + aggressive policy → downgrade to neutral_suggestion
      - GO_OUT (strong) + empathy_only → upgrade to gentle_push
      - Ambivalent → gentle_push (safe middle ground)
      - Weak signal → pass through (behavior dominates)
      - UNKNOWN → pass through

    Pure function — no side effects, no DB, < 1ms.
    """
    # Ambivalent: override to gentle_push regardless of policy
    if intent.is_ambivalent:
        return _make_decision(
            "gentle_push",
            original=policy,
            reason=f"ambivalent intent ({intent.ambivalence:.1f}) → gentle_push",
        )

    # Weak signal: behavior dominates, pass through
    if intent.is_weak:
        return policy

    # Strong STAY + aggressive policy → dampen to neutral_suggestion
    if (
        intent.intent_type == ActionIntentType.STAY
        and intent.is_strong
        and policy.policy in _AGGRESSIVE_POLICIES
    ):
        return _make_decision(
            "neutral_suggestion",
            original=policy,
            reason=f"STAY intent (conf={intent.confidence:.2f}) dampens {policy.policy} → neutral_suggestion",
        )

    # Strong GO_OUT + empathy_only → upgrade to gentle_push
    if (
        intent.intent_type == ActionIntentType.GO_OUT
        and intent.is_strong
        and policy.policy == "empathy_only"
    ):
        return _make_decision(
            "gentle_push",
            original=policy,
            reason=f"GO_OUT intent (conf={intent.confidence:.2f}) upgrades empathy_only → gentle_push",
        )

    # All other cases: pass through
    return policy


def _make_decision(
    new_policy_name: str,
    *,
    original: PolicyDecision,
    reason: str,
) -> PolicyDecision:
    """Build a new PolicyDecision with audit trail."""
    policy_def = get_policy(new_policy_name)
    new_reasoning = f"{original.reasoning}; {reason}" if original.reasoning else reason

    logger.info(
        "intent_modifier.applied",
        original_policy=original.policy,
        new_policy=new_policy_name,
        reason=reason,
    )

    return PolicyDecision(
        policy=new_policy_name,
        strength=policy_def.default_strength,
        reasoning=new_reasoning,
        policy_source="intent_modifier",
    )
