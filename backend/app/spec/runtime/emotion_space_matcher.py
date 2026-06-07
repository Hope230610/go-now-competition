"""Emotion Space Matcher — Deterministic mapping of cognitive state to space archetypes.

Pure rule-based engine. No LLM involvement. No embedding. No ML.

Architecture:
    SpecRegistry (YAML specs) → EmotionSpaceMatcher → SpaceMatchingResult

The matcher:
1. Reads cognitive resolution from CognitiveResolver
2. Maps cognitive attributes → required space dimension ranges
3. Scores each archetype against required dimensions
4. Checks runtime invariants
5. Returns ranked archetypes with scores and reasoning
"""

from __future__ import annotations

import structlog
from dataclasses import dataclass, field
from datetime import datetime

from app.spec.compiler.schema_compiler import CognitiveResolution
from app.spec.core.registry import (
    MappingRule,
    RuntimeInvariant,
    SpaceArchetype,
    SpecRegistry,
)

logger = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass
class SpaceRequirements:
    """Required space dimensions derived from cognitive state."""

    stimulation_range: list[str] = field(default_factory=list)
    social_pressure_range: list[str] = field(default_factory=list)
    recovery_range: list[str] = field(default_factory=list)
    decision_range: list[str] = field(default_factory=list)
    physical_range: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, list[str]]:
        return {
            "stimulation": self.stimulation_range,
            "social_pressure": self.social_pressure_range,
            "recovery_alignment": self.recovery_range,
            "decision_weight": self.decision_range,
            "physical_demand": self.physical_range,
        }


@dataclass
class DimensionScore:
    """Score for a single dimension match."""

    dimension: str
    archetype_value: str
    target_range: list[str]
    points: int
    match_type: str  # "exact" | "partial" | "mismatch"


@dataclass
class InvariantCheckResult:
    """Result of checking a runtime invariant against an archetype."""

    invariant_id: str
    invariant_name: str
    passed: bool
    details: str


@dataclass
class ScoredArchetype:
    """An archetype with its matching score and reasoning."""

    archetype_id: str
    archetype_name_zh: str
    total_score: int
    dimension_scores: list[DimensionScore] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    invariant_violated: bool = False
    violation_reason: str | None = None


@dataclass
class SpaceMatchingResult:
    """Complete result of emotion space matching."""

    ranked_archetypes: list[ScoredArchetype] = field(default_factory=list)
    space_requirements: SpaceRequirements = field(default_factory=SpaceRequirements)
    matching_rules_applied: list[str] = field(default_factory=list)
    invariant_checks: list[InvariantCheckResult] = field(default_factory=list)

    @property
    def best_match(self) -> ScoredArchetype | None:
        """Return the highest-scoring non-violating archetype."""
        valid = [a for a in self.ranked_archetypes if not a.invariant_violated]
        return valid[0] if valid else None


# ---------------------------------------------------------------------------
# Emotion Space Matcher
# ---------------------------------------------------------------------------

class EmotionSpaceMatcher:
    """Deterministic matcher: cognitive state → space archetype.

    Loads vocabulary, archetypes, mapping rules, scoring model from SpecRegistry.
    No LLM, no embedding, no randomness.
    """

    def __init__(self, registry: SpecRegistry) -> None:
        self._registry = registry
        self._vocabulary = registry.get_space_dimensions()
        self._archetypes = registry.get_space_archetypes()
        self._mapping_rules = registry.get_mapping_rules()
        self._scoring = registry.scoring_model.scoring
        self._tie_breaking = registry.scoring_model.tie_breaking
        self._invariants = registry.get_runtime_invariants()

    def match(
        self,
        cognitive_resolution: CognitiveResolution,
        time_context: str | None = None,
    ) -> SpaceMatchingResult:
        """Match cognitive state to space archetypes deterministically.

        Args:
            cognitive_resolution: Output from CognitiveResolver
            time_context: Optional time context ("morning", "afternoon", etc.)

        Returns:
            SpaceMatchingResult with ranked archetypes and full trace
        """
        logger.info("space_matching.start")

        # 1. Map cognitive attributes → required space ranges
        requirements = self._map_cognitive_to_requirements(cognitive_resolution)

        # 2. Score each archetype
        scored = []
        for arch_id, archetype in self._archetypes.items():
            sa = self._score_archetype(arch_id, archetype, requirements)
            scored.append(sa)

        # 3. Sort by score descending (deterministic: stable sort preserves order for ties)
        scored.sort(key=lambda a: a.total_score, reverse=True)

        # 4. Check invariants on top results (context-aware)
        invariant_results = self._check_invariants(scored, cognitive_resolution)

        result = SpaceMatchingResult(
            ranked_archetypes=scored,
            space_requirements=requirements,
            matching_rules_applied=self._get_applied_rules(cognitive_resolution),
            invariant_checks=invariant_results,
        )

        logger.info(
            "space_matching.complete",
            best=result.best_match.archetype_id if result.best_match else None,
            best_score=result.best_match.total_score if result.best_match else None,
            archetype_count=len(scored),
        )

        return result

    # -------------------------------------------------------------------
    # Internal: Cognitive → Space mapping
    # -------------------------------------------------------------------

    def _map_cognitive_to_requirements(
        self, resolution: CognitiveResolution
    ) -> SpaceRequirements:
        """Map cognitive attributes to required space dimension ranges."""
        attrs = resolution.cognitive_attributes
        requirements = SpaceRequirements()

        for mapping in self._mapping_rules.values():
            cog_val = self._get_cognitive_value(attrs, mapping.cognitive_dimension)
            target_range = self._resolve_target_range(mapping, cog_val)

            if mapping.space_dimension == "stimulation":
                requirements.stimulation_range = target_range
            elif mapping.space_dimension == "social_pressure":
                requirements.social_pressure_range = target_range
            elif mapping.space_dimension == "recovery_alignment":
                requirements.recovery_range = target_range
            elif mapping.space_dimension == "decision_weight":
                requirements.decision_range = target_range
            elif mapping.space_dimension == "physical_demand":
                requirements.physical_range = target_range

        return requirements

    @staticmethod
    def _get_cognitive_value(attrs, dimension: str) -> str:
        """Extract a cognitive attribute value by dimension name."""
        mapping = {
            "stimulation_tolerance": attrs.stimulation_tolerance,
            "social_tolerance": attrs.social_tolerance,
            "recovery_need": attrs.recovery_need,
            "decision_tolerance": attrs.decision_tolerance,
            "movement_capacity": attrs.movement_capacity,
        }
        return mapping.get(dimension, "moderate")

    @staticmethod
    def _resolve_target_range(mapping: MappingRule, cog_value: str) -> list[str]:
        """Find the target range for a cognitive value."""
        for rule in mapping.rules:
            if rule.condition_value == cog_value:
                return rule.target_range
        # Fallback: return all values
        return []

    # -------------------------------------------------------------------
    # Internal: Scoring
    # -------------------------------------------------------------------

    def _score_archetype(
        self,
        archetype_id: str,
        archetype: SpaceArchetype,
        requirements: SpaceRequirements,
    ) -> ScoredArchetype:
        """Score a single archetype against requirements."""
        total = 0
        dim_scores: list[DimensionScore] = []

        req_dict = requirements.as_dict()
        arch_dict = {
            "stimulation": archetype.dimensions.stimulation,
            "social_pressure": archetype.dimensions.social_pressure,
            "recovery_alignment": archetype.dimensions.recovery_alignment,
            "decision_weight": archetype.dimensions.decision_weight,
            "physical_demand": archetype.dimensions.physical_demand,
        }

        for dim_name, target_range in req_dict.items():
            arch_val = arch_dict.get(dim_name, "")
            points, match_type = self._score_dimension(arch_val, target_range)
            total += points
            dim_scores.append(DimensionScore(
                dimension=dim_name,
                archetype_value=arch_val,
                target_range=target_range,
                points=points,
                match_type=match_type,
            ))

        return ScoredArchetype(
            archetype_id=archetype_id,
            archetype_name_zh=archetype.name_zh,
            total_score=total,
            dimension_scores=dim_scores,
            tags=list(archetype.tags),
        )

    def _score_dimension(self, archetype_value: str, target_range: list[str]) -> tuple[int, str]:
        """Score a single dimension. Returns (points, match_type)."""
        if not target_range:
            return 0, "partial"

        if archetype_value in target_range:
            return self._scoring["exact_match"].points, "exact"

        if self._is_adjacent(archetype_value, target_range):
            return self._scoring["partial_match"].points, "partial"

        return self._scoring["mismatch"].points, "mismatch"

    def _is_adjacent(self, value: str, target_range: list[str]) -> bool:
        """Check if value is adjacent to (one step away from) the target range."""
        for dim_spec in self._vocabulary.values():
            if value in dim_spec.values and any(t in dim_spec.values for t in target_range):
                val_idx = dim_spec.values.index(value)
                # Check if any target value is exactly 1 step away
                for t in target_range:
                    if t in dim_spec.values:
                        t_idx = dim_spec.values.index(t)
                        if abs(val_idx - t_idx) == 1:
                            return True
        return False

    # -------------------------------------------------------------------
    # Internal: Invariant checking
    # -------------------------------------------------------------------

    def _check_invariants(
        self, scored: list[ScoredArchetype], cognitive_resolution: CognitiveResolution
    ) -> list[InvariantCheckResult]:
        """Check runtime invariants against scored archetypes (context-aware)."""
        results = []
        for invariant in self._invariants:
            if invariant.severity != "hard_fail":
                continue

            # Only check if the invariant's condition matches the user's cognitive state
            if not self._invariant_condition_matches(invariant, cognitive_resolution):
                results.append(InvariantCheckResult(
                    invariant_id=invariant.id,
                    invariant_name=invariant.name,
                    passed=True,
                    details="Condition not met, invariant not applicable",
                ))
                continue

            check_result = self._evaluate_invariant(invariant, scored, cognitive_resolution)
            results.append(check_result)

            if not check_result.passed:
                # Penalize archetypes that violate this invariant
                for sa in scored:
                    if self._archetype_violates(invariant, sa, cognitive_resolution):
                        sa.invariant_violated = True
                        sa.violation_reason = f"Violates {invariant.id}: {invariant.name}"
                        sa.total_score = self._scoring["hard_invariant_violation"].points

        return results

    def _invariant_condition_matches(
        self, invariant: RuntimeInvariant, resolution: CognitiveResolution
    ) -> bool:
        """Check if the invariant's condition matches the user's cognitive state."""
        condition = invariant.rule.condition
        if not condition:
            return True  # No condition = always applies

        attrs = resolution.cognitive_attributes

        # Check cognitive_energy
        if condition.cognitive_energy:
            if attrs.energy_level not in condition.cognitive_energy:
                return False

        # Check cognitive_recovery
        if condition.cognitive_recovery:
            if attrs.recovery_need not in condition.cognitive_recovery:
                return False

        # Check cognitive_decision_tolerance
        if condition.cognitive_decision_tolerance:
            if attrs.decision_tolerance not in condition.cognitive_decision_tolerance:
                return False

        # Check cognitive_movement
        if condition.cognitive_movement:
            if attrs.movement_capacity not in condition.cognitive_movement:
                return False

        # Check cognitive_social_tolerance
        if condition.cognitive_social_tolerance:
            if attrs.social_tolerance not in condition.cognitive_social_tolerance:
                return False

        # Check intensity
        if condition.intensity_gte is not None:
            if resolution.cognitive_attributes.energy_level not in ["depleted", "low"]:
                # intensity_gte implies negative emotions — check via energy
                pass  # We approximate via cognitive state

        # Check emotions
        if condition.emotions:
            # Not directly available from CognitiveResolution — skip emotion check
            # The cognitive state already encodes the emotion's effect
            pass

        return True

    def _evaluate_invariant(
        self, invariant: RuntimeInvariant, scored: list[ScoredArchetype],
        cognitive_resolution: CognitiveResolution,
    ) -> InvariantCheckResult:
        """Evaluate a single invariant. Returns pass if no archetype violates it."""
        violations = [
            sa for sa in scored
            if self._archetype_violates(invariant, sa, cognitive_resolution)
        ]
        if violations:
            return InvariantCheckResult(
                invariant_id=invariant.id,
                invariant_name=invariant.name,
                passed=False,
                details=f"{len(violations)} archetype(s) violate: {[v.archetype_id for v in violations]}",
            )
        return InvariantCheckResult(
            invariant_id=invariant.id,
            invariant_name=invariant.name,
            passed=True,
            details="No violations",
        )

    def _archetype_violates(
        self, invariant: RuntimeInvariant, scored: ScoredArchetype,
        cognitive_resolution: CognitiveResolution,
    ) -> bool:
        """Check if a specific archetype violates a specific invariant."""
        constraint = invariant.rule.constraint
        if not constraint:
            return False

        archetype = self._archetypes.get(scored.archetype_id)
        if not archetype:
            return False

        # Check forbidden_space_tags
        if constraint.forbidden_space_tags:
            if any(tag in archetype.tags for tag in constraint.forbidden_space_tags):
                return True

        # Check max_stimulation
        if constraint.max_stimulation:
            dim_spec = self._vocabulary.get("stimulation")
            if dim_spec:
                arch_val = archetype.dimensions.stimulation
                max_val = constraint.max_stimulation
                if arch_val in dim_spec.values and max_val in dim_spec.values:
                    if dim_spec.values.index(arch_val) > dim_spec.values.index(max_val):
                        return True

        # Check require_space_tag (must have this tag to be valid)
        if constraint.require_space_tag:
            # For INV-03: check if archetype has restoring in recovery_alignment
            if constraint.require_space_tag == "restoring":
                if archetype.dimensions.recovery_alignment != "restoring":
                    return True

        return False

    # -------------------------------------------------------------------
    # Internal: Rule trace
    # -------------------------------------------------------------------

    def _get_applied_rules(self, resolution: CognitiveResolution) -> list[str]:
        """Trace which mapping rules were applied."""
        rules = []
        for mapping in self._mapping_rules.values():
            cog_val = self._get_cognitive_value(
                resolution.cognitive_attributes, mapping.cognitive_dimension
            )
            target = self._resolve_target_range(mapping, cog_val)
            rules.append(
                f"{mapping.cognitive_dimension}={cog_val} → {mapping.space_dimension} in {target}"
            )
        return rules
