"""Spec-Enforced Validators — Validate AI outputs against Spec definitions.

Each pipeline step has a dedicated validator that checks the output
against the Spec-defined constraints.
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
class ValidationError:
    code: str
    message: str
    severity: str = "error"  # "error" | "warning"


@dataclass
class ValidationResult:
    passed: bool = True
    output: Any = None
    errors: list[ValidationError] = field(default_factory=list)
    warnings: list[ValidationError] = field(default_factory=list)

    def fail(self, code: str, message: str) -> ValidationResult:
        self.passed = False
        self.errors.append(ValidationError(code=code, message=message))
        return self

    def warn(self, code: str, message: str) -> ValidationResult:
        self.warnings.append(ValidationError(code=code, message=message, severity="warning"))
        return self


# ---------------------------------------------------------------------------
# Emotion Output Validator
# ---------------------------------------------------------------------------

class EmotionValidator:
    """Validates emotion analysis output against Emotion Taxonomy Spec."""

    def __init__(self, registry: SpecRegistry) -> None:
        self._registry = registry

    def validate(self, output: EmotionAnalysisOutput) -> ValidationResult:
        result = ValidationResult(output=output)
        valid_ids = self._registry.get_emotion_ids()

        # EMO-V01: primary_emotion in taxonomy
        if output.primary_emotion not in valid_ids:
            result.fail(
                "EMO-V01",
                f"Unknown emotion: '{output.primary_emotion}'. "
                f"Valid: {valid_ids}",
            )

        # EMO-V02: intensity range
        if not (1 <= output.intensity <= 10):
            result.fail("EMO-V02", f"Intensity {output.intensity} out of [1, 10]")
            output.intensity = max(1, min(10, output.intensity))

        # EMO-V06: intensity aligns with emotion category range
        if output.primary_emotion in valid_ids:
            min_i, max_i = self._registry.get_intensity_range(output.primary_emotion)
            if not (min_i <= output.intensity <= max_i):
                result.warn(
                    "EMO-V06",
                    f"Intensity {output.intensity} outside category range "
                    f"[{min_i}, {max_i}] for '{output.primary_emotion}'",
                )
                output.intensity = max(min_i, min(max_i, output.intensity))

        # EMO-V03: secondary_emotion if present
        if output.secondary_emotion is not None:
            if output.secondary_emotion not in valid_ids:
                result.warn(
                    "EMO-V03",
                    f"Unknown secondary emotion: '{output.secondary_emotion}'",
                )
                output.secondary_emotion = None

        # EMO-V05: raw_labels_matched non-empty
        if not output.raw_labels_matched:
            result.warn("EMO-V05", "raw_labels_matched is empty")
            output.raw_labels_matched = [output.primary_emotion]

        # EMO-V08: no contradictory emotions
        # (simplified: just check confidence makes sense)
        if output.confidence < 0.0 or output.confidence > 1.0:
            output.confidence = max(0.0, min(1.0, output.confidence))
            result.warn("EMO-V04", "Confidence clamped to [0, 1]")

        result.output = output
        return result


# ---------------------------------------------------------------------------
# Scenario Validator
# ---------------------------------------------------------------------------

class ScenarioValidator:
    """Validates scenario reasoning output against Scenario Rules Spec."""

    def __init__(self, registry: SpecRegistry) -> None:
        self._registry = registry

    def validate(self, output: ScenarioOutput) -> ValidationResult:
        result = ValidationResult(output=output)

        valid_types = [st.id for st in self._registry.scenario_rules.types]

        # SCHEMA-V01: scenario_type in valid types
        if output.scenario_type not in valid_types:
            result.fail(
                "SCENE-V01",
                f"Unknown scenario type: '{output.scenario_type}'. "
                f"Valid: {valid_types}",
            )

        # SCHEMA-V02: time_context valid
        valid_times = list(self._registry.get_time_rules().keys())
        if output.time_context not in valid_times:
            result.warn(
                "SCENE-V02",
                f"Unknown time_context: '{output.time_context}'. "
                f"Valid: {valid_times}",
            )

        # SCHEMA-V03: confidence range
        if not (0.0 <= output.confidence <= 1.0):
            output.confidence = max(0.0, min(1.0, output.confidence))
            result.warn("SCENE-V03", "Confidence clamped to [0, 1]")

        # SCHEMA-V04: matched_rules non-empty
        if not output.matched_rules:
            result.warn("SCENE-V04", "matched_rules is empty")

        result.output = output
        return result


# ---------------------------------------------------------------------------
# Recommendation Validator
# ---------------------------------------------------------------------------

_TIME_PATTERN = re.compile(r"^\d+[-~]\d+\s*(小时|分钟|个小时|个小时左右)$")

_ACTIVITY_TYPE_MAP: dict[str, str] = {
    "美食": "美食", "吃": "美食", "吃饭": "美食",
    "运动": "运动", "健身": "运动", "跑步": "运动",
    "户外": "户外", "散步": "户外", "爬山": "户外",
    "咖啡": "咖啡", "喝茶": "咖啡", "下午茶": "咖啡",
    "文化": "文化", "电影": "文化",
    "社交": "社交", "聚会": "社交",
    "手工": "手工", "画画": "手工",
    "展览": "展览", "看展": "展览",
    "漫步": "漫步", "逛街": "漫步",
    "阅读": "阅读", "看书": "阅读",
}


class RecommendationValidator:
    """Validates recommendation output against Recommendation Rules Spec."""

    def __init__(self, registry: SpecRegistry) -> None:
        self._registry = registry
        self._constraints = registry.get_recommendation_constraints()

    def validate(self, output: RecommendationOutput) -> ValidationResult:
        result = ValidationResult(output=output)
        c = self._constraints

        # REC-V01: count constraints
        if len(output.items) > c.max_items:
            output.items = output.items[: c.max_items]
            result.warn("REC-V01", f"Truncated to {c.max_items} items")

        if len(output.items) < c.min_items:
            result.fail("REC-V02", f"Too few items: {len(output.items)} < {c.min_items}")

        # Per-item validation
        seen_types: set[str] = set()
        for i, item in enumerate(output.items):
            # REC-V03-V06: length checks
            if len(item.title) > c.title_max_length:
                item.title = item.title[: c.title_max_length]
                result.warn(f"REC-V03-{i}", f"Item {i} title truncated")

            if len(item.description) > c.description_max_length:
                item.description = item.description[: c.description_max_length]
                result.warn(f"REC-V04-{i}", f"Item {i} description truncated")

            if len(item.reason) > c.reason_max_length:
                item.reason = item.reason[: c.reason_max_length]
                result.warn(f"REC-V05-{i}", f"Item {i} reason truncated")

            if len(item.motivation_message) > c.motivation_max_length:
                item.motivation_message = item.motivation_message[: c.motivation_max_length]
                result.warn(f"REC-V06-{i}", f"Item {i} motivation truncated")

            # REC-V07: activity_type in allowed types
            valid_types = self._registry.get_activity_types()
            if item.activity_type not in valid_types:
                mapped = _ACTIVITY_TYPE_MAP.get(item.activity_type)
                if mapped and mapped in valid_types:
                    item.activity_type = mapped
                    result.warn(
                        f"REC-V07-{i}",
                        f"Mapped activity_type '{item.activity_type}' → '{mapped}'",
                    )
                else:
                    result.fail(
                        f"REC-V07-{i}",
                        f"Invalid activity_type: '{item.activity_type}'",
                    )

            # REC-V08: estimated_time format
            if not _TIME_PATTERN.match(item.estimated_time):
                item.estimated_time = "1-2小时"
                result.warn(f"REC-V08-{i}", f"Item {i} time format invalid, using default")

            # REC-V09: distinct types
            if item.activity_type in seen_types:
                result.warn(f"REC-V09-{i}", f"Duplicate activity_type: '{item.activity_type}'")
            seen_types.add(item.activity_type)

        # REC-V09: enforce distinct types (remove duplicates)
        if c.must_be_distinct_types:
            deduped: list[RecommendationItemOutput] = []
            seen_dedup: set[str] = set()
            for item in output.items:
                if item.activity_type not in seen_dedup:
                    seen_dedup.add(item.activity_type)
                    deduped.append(item)
            if len(deduped) < len(output.items):
                output.items = deduped
                result.warn("REC-V09", "Deduplicated recommendation types")

        result.output = output
        return result


# ---------------------------------------------------------------------------
# Motivation Validator
# ---------------------------------------------------------------------------

# Coercion patterns (forbidden in motivation messages)
_COMMAND_PATTERNS = [
    r"出门吧",
    r"走[！!]",
    r"出发[！!]",
    r"别犹豫",
    r"快去",
    r"你必须",
    r"你应该",
]

# Cringe/over-therapeutic phrases
_FORBIDDEN_MOTIVATION_PHRASES = [
    "宝子", "姐妹", "绝绝子", "yyds", "冲鸭",
    "生活总是美好的", "明天会更好", "加油你是最棒的",
]


class MotivationValidator:
    """Validates motivation message output against AI Behavior Kernel Spec."""

    def __init__(self, registry: SpecRegistry) -> None:
        self._registry = registry

    def validate(self, output: MotivationMessageOutput) -> ValidationResult:
        result = ValidationResult(output=output)

        # Length check
        if len(output.message) > 60:
            output.message = output.message[:60]
            result.warn("MOT-V01", "Message truncated to 60 chars")

        # Coercion check
        for pattern in _COMMAND_PATTERNS:
            if re.search(pattern, output.message):
                result.fail(
                    "MOT-V02",
                    f"Coercion detected: pattern '{pattern}' in motivation",
                )
                break

        # Forbidden phrase check
        for phrase in _FORBIDDEN_MOTIVATION_PHRASES:
            if phrase in output.message:
                result.fail(
                    "MOT-V03",
                    f"Forbidden phrase '{phrase}' in motivation",
                )
                break

        result.output = output
        return result
