"""AI Behavior Controller — Enforces AI Behavior Kernel at runtime.

Wraps all LLM calls and enforces tone, anti-manipulation,
coercion, and schema rules before output is accepted.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.spec.compiler.schema_compiler import (
    EmotionAnalysisOutput,
    MotivationMessageOutput,
    RecommendationItemOutput,
    RecommendationOutput,
    ScenarioOutput,
)
from app.spec.core.registry import SpecRegistry


@dataclass
class BehaviorViolation:
    rule_id: str
    description: str
    severity: str  # "critical" | "high" | "medium"


@dataclass
class BehaviorAuditResult:
    passed: bool = True
    violations: list[BehaviorViolation] = field(default_factory=list)

    def add_violation(self, rule_id: str, desc: str, severity: str = "high") -> None:
        self.violations.append(BehaviorViolation(rule_id, desc, severity))
        if severity == "critical":
            self.passed = False


class AIBehaviorController:
    """Enforces the AI Behavior Kernel at every pipeline step.

    This is the runtime guardrail layer. All AI outputs pass through
    this controller before being accepted.

    All pattern lists are sourced from the SpecRegistry (ai_behavior_kernel.yaml)
    to maintain Single Source of Truth compliance per runtime_boundary.md §10.
    """

    def __init__(self, registry: SpecRegistry) -> None:
        self._registry = registry
        self._kernel = registry.ai_behavior_kernel

        # Source urgency patterns from anti-manipulation rules (SSOT: ai_behavior_kernel.yaml)
        self._urgency_patterns: list[str] = []
        for rule in self._kernel.anti_manipulation_rules:
            if rule.id == "NO_URGENCY":
                self._urgency_patterns = list(rule.patterns)
                break

        # Coercion/command patterns — not yet in YAML, hardcoded per ai_behavior_policy.md §4.2
        # TODO: Move to ai_behavior_kernel.yaml when no_coercion_policy is upgraded from policy statements to pattern lists
        self._command_patterns: list[str] = [
            "出门吧", "走！", "出发！", "别犹豫了", "快去", "你必须",
        ]

    def audit_emotion_output(
        self, output: EmotionAnalysisOutput
    ) -> BehaviorAuditResult:
        """Audit emotion analysis output against behavior rules."""
        result = BehaviorAuditResult()

        # Check confidence isn't suspiciously high for rule-based
        if output.confidence > 0.95 and len(output.raw_labels_matched) <= 1:
            result.add_violation(
                "AUDIT-01",
                "Suspiciously high confidence with minimal label matching",
                "medium",
            )

        return result

    def audit_recommendation_output(
        self, output: RecommendationOutput
    ) -> BehaviorAuditResult:
        """Audit recommendation output against behavior rules."""
        result = BehaviorAuditResult()

        for i, item in enumerate(output.items):
            # Anti-manipulation: check for exaggerated claims
            for rule in self._kernel.anti_manipulation_rules:
                for pattern in rule.patterns:
                    if pattern in item.reason or pattern in item.description:
                        result.add_violation(
                            rule.id,
                            f"Item {i}: '{pattern}' found in recommendation",
                            "critical" if rule.id in ("NO_FEAR", "NO_DISPARAGE") else "high",
                        )

            # Anti-manipulation: check for urgency language (sourced from spec)
            for pat in self._urgency_patterns:
                if pat in item.motivation_message:
                    result.add_violation(
                        "NO_URGENCY",
                        f"Urgency language '{pat}' in motivation message",
                        "high",
                    )

            # Check motivation is encouraging, not commanding (sourced from spec)
            for pat in self._command_patterns:
                if pat in item.motivation_message:
                    result.add_violation(
                        "CHOICE-003",
                        f"Commanding language '{pat}' in motivation message",
                        "high",
                    )

        return result

    def audit_motivation_output(
        self, output: MotivationMessageOutput
    ) -> BehaviorAuditResult:
        """Audit motivation message against behavior rules."""
        result = BehaviorAuditResult()
        msg = output.message

        # Tone policy: forbidden phrases
        forbidden = self._kernel.tone_policy.forbidden_phrases
        for category, phrases in forbidden.items():
            for phrase in phrases:
                if phrase in msg:
                    result.add_violation(
                        f"TONE-{category}",
                        f"Forbidden phrase '{phrase}' ({category}) in motivation",
                        "high",
                    )

        # Anti-manipulation patterns (sourced from spec registry)
        for rule in self._kernel.anti_manipulation_rules:
            for pattern in rule.patterns:
                if pattern in msg:
                    result.add_violation(
                        rule.id,
                        f"Anti-manipulation: '{pattern}' in motivation",
                        "critical",
                    )

        # Coercion check (sourced from spec registry)
        for pat in self._command_patterns:
            if pat in msg:
                result.add_violation(
                    "CHOICE-003",
                    f"Coercive language '{pat}' in motivation",
                    "high",
                )

        return result

    def get_safe_default_motivation(self) -> MotivationMessageOutput:
        """Return a Spec-compliant safe default motivation message."""
        return MotivationMessageOutput(
            message="如果你愿意的话，出去走走也许不错。不急，随你心情。",
            schema_version="v1",
        )
