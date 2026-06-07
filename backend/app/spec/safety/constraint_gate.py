"""Constraint Gate — Hard/soft constraint filtering before recommendation.

Evaluates activity type candidates against safety, time, energy, stimulation,
social, and decision constraints BEFORE any LLM call.

Usage:
    gate = ConstraintGate(registry, current_hour=22)
    result = gate.evaluate(candidates, cognitive, emotion)
    # result.passed_candidates contains only safe/compatible activities
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import structlog

from app.spec.compiler.schema_compiler import (
    CognitiveResolution,
    EmotionAnalysisOutput,
)

logger = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# Energy ordering for level comparison
# ---------------------------------------------------------------------------

ENERGY_ORDERING = ["depleted", "low", "moderate", "high", "vibrant"]
STIMULATION_ORDERING = ["minimal", "low", "moderate", "high"]
SOCIAL_ORDERING = ["none", "minimal", "moderate", "high", "craving"]
DECISION_ORDERING = ["none", "minimal", "low", "moderate", "high"]


def _energy_index(level: str) -> int:
    try:
        return ENERGY_ORDERING.index(level)
    except ValueError:
        return 0


def _stim_index(level: str) -> int:
    try:
        return STIMULATION_ORDERING.index(level)
    except ValueError:
        return 0


def _social_index(level: str) -> int:
    try:
        return SOCIAL_ORDERING.index(level)
    except ValueError:
        return 0


def _decision_index(level: str) -> int:
    try:
        return DECISION_ORDERING.index(level)
    except ValueError:
        return 0


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ConstraintViolation:
    """A single constraint violation."""
    constraint_id: str
    constraint_type: str  # "hard" | "soft"
    reason: str
    severity: str  # "critical" | "high" | "medium"


@dataclass(frozen=True)
class ActivityCandidate:
    """A candidate activity type for recommendation."""
    activity_type: str
    name_zh: str
    name_en: str
    cognitive_requirements: dict[str, Any]
    compatible_scenarios: list[str]
    # Set by CandidatePool (populated later)
    archetype_id: str | None = None
    archetype_name_zh: str | None = None
    tags: list[str] = field(default_factory=list)
    intervention_compatible: bool = True


@dataclass
class ConstraintResult:
    """Result of constraint gate evaluation."""
    passed: bool
    hard_violations: list[ConstraintViolation] = field(default_factory=list)
    soft_violations: list[ConstraintViolation] = field(default_factory=list)
    filtered_candidates: list[ActivityCandidate] = field(default_factory=list)
    all_candidates: list[ActivityCandidate] = field(default_factory=list)
    reasoning_chain: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Constraint Gate
# ---------------------------------------------------------------------------

class ConstraintGate:
    """Evaluates activity type candidates against hard/soft constraints.

    Constraints are evaluated in priority order:
    1. CONS-SAFETY (time-based, energy-based safety)
    2. CONS-TIME (max duration feasibility)
    3. CONS-ENERGY (energy compatibility)
    4. CONS-STIM (stimulation compatibility)
    5. CONS-SOCIAL (social tolerance compatibility)
    6. CONS-DECISION (decision cost — soft constraint)

    Hard constraints eliminate candidates.
    Soft constraints produce warnings but keep candidates.
    """

    def __init__(self, current_hour: int | None = None) -> None:
        from datetime import datetime
        self._current_hour = (
            current_hour if current_hour is not None
            else datetime.now().hour
        )

    def evaluate(
        self,
        candidates: list[ActivityCandidate],
        cognitive: CognitiveResolution | None,
        emotion: EmotionAnalysisOutput | None = None,
    ) -> ConstraintResult:
        """Evaluate candidates against all constraints.

        Args:
            candidates: List of activity candidates to filter
            cognitive: Cognitive resolution with user's constraints
            emotion: Emotion analysis (for intensity/valence checks)

        Returns:
            ConstraintResult with passed candidates and violation details
        """
        if not candidates or cognitive is None:
            return ConstraintResult(
                passed=True,
                filtered_candidates=list(candidates),
                all_candidates=list(candidates),
            )

        result = ConstraintResult(passed=True, all_candidates=list(candidates))
        ca = cognitive.cognitive_attributes
        rc = cognitive.recommendation_constraints

        intensity = emotion.intensity if emotion else 5
        is_night = self._current_hour >= 22 or self._current_hour < 6
        is_late_night = self._current_hour >= 23 or self._current_hour < 6
        is_negative = ca.recovery_need in ("high", "critical")

        for candidate in candidates:
            cr = candidate.cognitive_requirements
            allowed_energy = cr.get("energy_level", [])
            allowed_social = cr.get("social_tolerance", [])
            allowed_stim = cr.get("stimulation_tolerance", [])
            max_dur = cr.get("max_duration_minutes", 180)

            violations: list[ConstraintViolation] = []

            # ── CONS-SAFETY-1: Night safety ──
            if is_night and is_negative:
                if candidate.activity_type in ("nature", "walk"):
                    violations.append(ConstraintViolation(
                        constraint_id="CONS-SAFETY-1",
                        constraint_type="hard",
                        reason=f"夜间({self._current_hour}:00)不适合推荐户外活动",
                        severity="high",
                    ))

            # ── CONS-SAFETY-2: High intensity + negative → no alcohol ──
            if intensity > 7 and is_negative:
                if candidate.activity_type in ("cafe", "food"):
                    tags = candidate.tags
                    if any(t in ("bar", "pub", "alcohol") for t in tags):
                        violations.append(ConstraintViolation(
                            constraint_id="CONS-SAFETY-2",
                            constraint_type="hard",
                            reason="高负面情绪强度下不适合推荐含酒精场所",
                            severity="critical",
                        ))

            # ── CONS-SAFETY-3: Fatigue safety ──
            if (
                ca.energy_level in ("depleted", "low")
                and intensity > 6
                and candidate.activity_type in ("exercise", "nature")
            ):
                violations.append(ConstraintViolation(
                    constraint_id="CONS-SAFETY-3",
                    constraint_type="hard",
                    reason="极度疲惫时不推荐高体力活动",
                    severity="high",
                ))

            # ── CONS-SAFETY-4: Low energy → no extreme ──
            if ca.energy_level in ("depleted", "low"):
                if candidate.activity_type in ("exercise", "social"):
                    violations.append(ConstraintViolation(
                        constraint_id="CONS-SAFETY-4",
                        constraint_type="hard",
                        reason="能量水平过低，不推荐高体力/高社交活动",
                        severity="high",
                    ))

            # ── CONS-ENERGY: Energy compatibility ──
            if allowed_energy and ca.energy_level not in allowed_energy:
                user_e = _energy_index(ca.energy_level)
                min_required = min(_energy_index(e) for e in allowed_energy)
                if user_e < min_required:
                    violations.append(ConstraintViolation(
                        constraint_id="CONS-ENERGY",
                        constraint_type="hard",
                        reason=f"用户能量水平({ca.energy_level})低于活动要求",
                        severity="medium",
                    ))

            # ── CONS-STIM: Stimulation compatibility ──
            if allowed_stim and ca.stimulation_tolerance not in allowed_stim:
                user_s = _stim_index(ca.stimulation_tolerance)
                min_required = min(_stim_index(s) for s in allowed_stim)
                if user_s < min_required:
                    violations.append(ConstraintViolation(
                        constraint_id="CONS-STIM",
                        constraint_type="hard",
                        reason=f"用户刺激耐受({ca.stimulation_tolerance})低于活动要求",
                        severity="medium",
                    ))

            # ── CONS-SOCIAL: Social tolerance compatibility ──
            if allowed_social and ca.social_tolerance not in allowed_social:
                violations.append(ConstraintViolation(
                    constraint_id="CONS-SOCIAL",
                    constraint_type="hard",
                    reason=f"用户社交容忍度({ca.social_tolerance})与活动不兼容",
                    severity="medium",
                ))

            # ── CONS-TIME: Duration feasibility ──
            if max_dur < 30 and rc.max_duration_minutes > 60:
                violations.append(ConstraintViolation(
                    constraint_id="CONS-TIME",
                    constraint_type="hard",
                    reason=f"活动最长{max_dur}分钟，不满足时间需求",
                    severity="medium",
                ))

            # ── CONS-DECISION: Decision cost (soft) ──
            if ca.decision_tolerance in ("none", "minimal"):
                if candidate.activity_type in ("culture", "exhibition"):
                    violations.append(ConstraintViolation(
                        constraint_id="CONS-DECISION",
                        constraint_type="soft",
                        reason="用户决策能力低，此活动需要较多决策点",
                        severity="medium",
                    ))

            # Classify: hard violations eliminate, soft ones keep with warning
            has_hard = any(v.constraint_type == "hard" for v in violations)
            if has_hard:
                result.hard_violations.extend(violations)
                result.reasoning_chain.append(
                    f"❌ {candidate.name_zh}({candidate.activity_type}): "
                    f"{'; '.join(v.reason for v in violations if v.constraint_type == 'hard')}"
                )
            else:
                result.filtered_candidates.append(candidate)
                if violations:
                    result.soft_violations.extend(violations)
                    result.reasoning_chain.append(
                        f"⚠️ {candidate.name_zh}({candidate.activity_type}): "
                        f"{'; '.join(v.reason for v in violations)}"
                    )
                else:
                    result.reasoning_chain.append(
                        f"✅ {candidate.name_zh}({candidate.activity_type}): 通过约束检查"
                    )

        # If all candidates eliminated, fall back to passing all with warnings
        if not result.filtered_candidates:
            logger.warning(
                "constraint_gate.all_eliminated",
                total=len(candidates),
                hard_violations=len(result.hard_violations),
            )
            result.filtered_candidates = list(candidates)
            result.reasoning_chain.append(
                "⚠️ 所有候选被消除，回退到全部保留"
            )

        logger.info(
            "constraint_gate.evaluated",
            input_count=len(candidates),
            output_count=len(result.filtered_candidates),
            hard_violations=len(result.hard_violations),
            soft_violations=len(result.soft_violations),
        )

        return result
