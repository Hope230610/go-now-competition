"""Spec Registry — Single source of truth for all AI behavior definitions.

Loads YAML spec files at startup, validates them, and serves typed
Python objects to all downstream modules.
"""

from __future__ import annotations

import hashlib
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Pydantic models for Spec validation
# ---------------------------------------------------------------------------

class EmotionCategory(BaseModel):
    id: str
    labels: list[str]
    prompt_vocabulary: str
    intensity_range: tuple[int, int] = Field(..., min_length=2, max_length=2)
    compatible_scenarios: list[str]


class IntensitySemantics(BaseModel):
    scale: tuple[int, int] = (1, 10)
    semantics: dict[str, tuple[int, int]] = {}


class EmotionConstraints(BaseModel):
    max_emotions_per_analysis: int = 1
    primary_emotion_required: bool = True
    secondary_emotion_optional: bool = True
    intensity_must_be_integer: bool = True


class EmotionTaxonomySpec(BaseModel):
    categories: list[EmotionCategory]
    intensity: IntensitySemantics = IntensitySemantics()
    constraints: EmotionConstraints = EmotionConstraints()
    schema_version: str = "v1"


class ScenarioType(BaseModel):
    id: str
    description: str
    prompt_context: str
    places: list[str]


class TimeRule(BaseModel):
    range: str
    preferred: list[str]
    note: str = ""


class ScenarioRulesSpec(BaseModel):
    types: list[ScenarioType]
    time_rules: dict[str, TimeRule]
    emotion_scenario_mapping: dict[str, list[str]]
    schema_version: str = "v1"


class RecommendationConstraints(BaseModel):
    max_items: int = 3
    min_items: int = 1
    required_fields: list[str]
    title_max_length: int = 20
    description_max_length: int = 100
    reason_max_length: int = 80
    motivation_max_length: int = 60
    must_be_distinct_types: bool = True
    no_duplicate_locations: bool = True
    reason_must_reference_emotion: bool = True
    motivation_must_be_actionable: bool = True
    estimated_time_must_be_realistic: bool = True
    no_alcohol_when_high_intensity_negative: bool = True
    no_late_night_outdoor_alone: bool = True
    no_expensive_without_qualification: bool = True


class RecommendationRulesSpec(BaseModel):
    constraints: RecommendationConstraints
    activity_types: list[str]
    time_pattern: str
    output_format: dict[str, str] = {"language": "zh-CN", "tone": "warm"}
    schema_version: str = "v1"


class TonePolicy(BaseModel):
    required: list[str]
    forbidden: list[str]
    language: str = "zh-CN"
    persona: str
    forbidden_phrases: dict[str, list[str]] = {}
    required_patterns: dict[str, list[str]] = {}


class AntiManipulationRule(BaseModel):
    id: str
    description: str
    patterns: list[str]


class AIBehaviorKernelSpec(BaseModel):
    tone_policy: TonePolicy
    recommendation_constraints: dict[str, Any] = {}
    explanation_requirement: dict[str, str] = {}
    anti_manipulation_rules: list[AntiManipulationRule] = []
    no_coercion_policy: list[str] = []
    schema_strict_output: dict[str, Any] = {}
    schema_version: str = "v1"


# ---------------------------------------------------------------------------
# Governance Specs (Phase 5.5A)
# ---------------------------------------------------------------------------

class InvariantCondition(BaseModel):
    cognitive_energy: list[str] | None = None
    cognitive_recovery: list[str] | None = None
    cognitive_decision_tolerance: list[str] | None = None
    cognitive_movement: list[str] | None = None
    cognitive_social_tolerance: list[str] | None = None
    intensity_gte: int | None = None
    emotions: list[str] | None = None
    time_hours: list[int] | None = None


class InvariantConstraint(BaseModel):
    max_stimulation: str | None = None
    forbidden_space_tags: list[str] | None = None
    max_recommendations: int | None = None
    require_space_tag: str | None = None
    max_duration_minutes: int | None = None
    forbidden_activity_types: list[str] | None = None
    preferred_space_demand: list[str] | None = None
    preferred_social_pressure: list[str] | None = None
    reason: str | None = None


class InvariantRule(BaseModel):
    condition: InvariantCondition = InvariantCondition()
    constraint: InvariantConstraint = InvariantConstraint()
    principle: str | None = None


class RuntimeInvariant(BaseModel):
    id: str
    name: str
    description: str
    rule: InvariantRule
    severity: str  # "hard_fail" | "soft_fail"


class RuntimeInvariantsSpec(BaseModel):
    schema_version: str = "v1"
    invariants: list[RuntimeInvariant] = []


class DeterminismStage(BaseModel):
    stage: str
    engine: str  # "llm" | "rule_based"
    determinism: str  # "none" | "strict"
    role: str
    llm_forbidden: bool = False


class DeterminismContractSpec(BaseModel):
    schema_version: str = "v1"
    pipeline_stages: list[DeterminismStage] = []
    forbidden_patterns: list[str] = []
    deterministic_stages: list[str] = []
    llm_stages: list[str] = []


class ExplainabilityField(BaseModel):
    field: str
    type: str
    required: bool = True
    description: str = ""
    allowed_values: list[str] | None = None
    item_type: str | None = None


class ExplainabilityTraceSpec(BaseModel):
    required_fields: list[ExplainabilityField] = []


class ExplainabilitySchemaSpec(BaseModel):
    schema_version: str = "v1"
    explainability_trace: ExplainabilityTraceSpec = ExplainabilityTraceSpec()


class SpecValidationRule(BaseModel):
    id: str
    name: str
    description: str
    check: str
    target: str | None = None
    targets: list[str] | None = None


class SpecValidationRulesSpec(BaseModel):
    schema_version: str = "v1"
    validation_rules: list[SpecValidationRule] = []


# ---------------------------------------------------------------------------
# Emotion Space Specs (Phase 5.5B)
# ---------------------------------------------------------------------------

class SpaceDimension(BaseModel):
    values: list[str]
    ordering: list[str]
    cognitive_mirror: str
    description: str = ""


class EmotionSpaceVocabularySpec(BaseModel):
    schema_version: str = "v1"
    dimensions: dict[str, SpaceDimension] = {}
    required_dimensions: list[str] = []


class ArchetypeDimensions(BaseModel):
    stimulation: str
    social_pressure: str
    recovery_alignment: str
    decision_weight: str
    physical_demand: str


class SpaceArchetype(BaseModel):
    name_zh: str
    description: str
    dimensions: ArchetypeDimensions
    tags: list[str] = []


class SpaceArchetypesSpec(BaseModel):
    schema_version: str = "v1"
    archetypes: dict[str, SpaceArchetype] = {}


class MappingRuleCondition(BaseModel):
    condition_value: str
    target_range: list[str]


class MappingRule(BaseModel):
    cognitive_dimension: str
    space_dimension: str
    rules: list[MappingRuleCondition]


class MappingRulesSpec(BaseModel):
    schema_version: str = "v1"
    mapping_rules: list[MappingRule] = []


class ScoringLevel(BaseModel):
    points: int
    description: str


class TieBreaking(BaseModel):
    priority_order: list[str] = []
    final_tiebreaker: str = ""


class ScoringModelSpec(BaseModel):
    schema_version: str = "v1"
    scoring: dict[str, ScoringLevel] = {}
    tie_breaking: TieBreaking = TieBreaking()


# ---------------------------------------------------------------------------
# Spec Registry
# ---------------------------------------------------------------------------

_SPEC_DIR = Path(__file__).parent.parent


class SpecRegistry:
    """Central registry that loads and serves all Spec definitions.

    Loaded once at startup. All downstream modules read from this.
    """

    def __init__(self) -> None:
        self._loaded = False
        self._spec_hashes: dict[str, str] = {}

        self.emotion_taxonomy: EmotionTaxonomySpec = EmotionTaxonomySpec(categories=[])
        self.scenario_rules: ScenarioRulesSpec = ScenarioRulesSpec(
            types=[], time_rules={}, emotion_scenario_mapping={}
        )
        self.recommendation_rules: RecommendationRulesSpec = RecommendationRulesSpec(
            constraints=RecommendationConstraints(required_fields=[]),
            activity_types=[],
            time_pattern="",
        )
        self.ai_behavior_kernel: AIBehaviorKernelSpec = AIBehaviorKernelSpec(
            tone_policy=TonePolicy(required=[], forbidden=[], persona="")
        )

        # Governance specs (Phase 5.5A)
        self.runtime_invariants: RuntimeInvariantsSpec = RuntimeInvariantsSpec()
        self.determinism_contract: DeterminismContractSpec = DeterminismContractSpec()
        self.explainability_schema: ExplainabilitySchemaSpec = ExplainabilitySchemaSpec()
        self.spec_validation_rules: SpecValidationRulesSpec = SpecValidationRulesSpec()

        # Emotion space specs (Phase 5.5B)
        self.emotion_space_vocabulary: EmotionSpaceVocabularySpec = EmotionSpaceVocabularySpec()
        self.space_archetypes: SpaceArchetypesSpec = SpaceArchetypesSpec()
        self.mapping_rules: MappingRulesSpec = MappingRulesSpec()
        self.scoring_model: ScoringModelSpec = ScoringModelSpec()

    # -- Loading -----------------------------------------------------------

    def load_all(self) -> None:
        """Load all Spec YAML files. Call once at application startup."""
        core_dir = _SPEC_DIR / "core"
        emotion_space_dir = Path(__file__).parent.parent / "emotion_space"

        self.emotion_taxonomy = self._load_yaml(
            core_dir / "emotion_taxonomy.yaml",
            EmotionTaxonomySpec,
        )
        self.scenario_rules = self._load_yaml(
            core_dir / "scenario_rules.yaml",
            ScenarioRulesSpec,
        )
        self.recommendation_rules = self._load_yaml(
            core_dir / "recommendation_rules.yaml",
            RecommendationRulesSpec,
        )
        self.ai_behavior_kernel = self._load_yaml(
            core_dir / "ai_behavior_kernel.yaml",
            AIBehaviorKernelSpec,
        )

        # Governance specs (Phase 5.5A)
        self.runtime_invariants = self._load_yaml(
            core_dir / "runtime_invariants.yaml",
            RuntimeInvariantsSpec,
        )
        self.determinism_contract = self._load_yaml(
            core_dir / "determinism_contract.yaml",
            DeterminismContractSpec,
        )
        self.explainability_schema = self._load_yaml(
            core_dir / "explainability_schema.yaml",
            ExplainabilitySchemaSpec,
        )
        self.spec_validation_rules = self._load_yaml(
            core_dir / "spec_validation_rules.yaml",
            SpecValidationRulesSpec,
        )

        # Emotion space specs (Phase 5.5B)
        if emotion_space_dir.exists():
            self.emotion_space_vocabulary = self._load_yaml(
                emotion_space_dir / "emotion_space_vocabulary.yaml",
                EmotionSpaceVocabularySpec,
            )
            self.space_archetypes = self._load_yaml(
                emotion_space_dir / "space_archetypes.yaml",
                SpaceArchetypesSpec,
            )
            self.mapping_rules = self._load_yaml(
                emotion_space_dir / "mapping_rules.yaml",
                MappingRulesSpec,
            )
            self.scoring_model = self._load_yaml(
                emotion_space_dir / "scoring_model.yaml",
                ScoringModelSpec,
            )

        self._loaded = True

    def _load_yaml(self, path: Path, model_class: type[BaseModel]) -> Any:
        """Load a YAML file, hash it, and parse into a Pydantic model."""
        raw = path.read_text(encoding="utf-8")
        self._spec_hashes[path.name] = hashlib.sha256(raw.encode()).hexdigest()
        data = yaml.safe_load(raw)
        return model_class.model_validate(data)

    # -- Accessors ---------------------------------------------------------

    def get_emotion_ids(self) -> list[str]:
        return [cat.id for cat in self.emotion_taxonomy.categories]

    def get_emotion_labels(self) -> dict[str, list[str]]:
        return {cat.id: cat.labels for cat in self.emotion_taxonomy.categories}

    def get_intensity_range(self, emotion_id: str) -> tuple[int, int]:
        for cat in self.emotion_taxonomy.categories:
            if cat.id == emotion_id:
                return cat.intensity_range
        return (1, 10)

    def get_compatible_scenarios(self, emotion_id: str) -> list[str]:
        for cat in self.emotion_taxonomy.categories:
            if cat.id == emotion_id:
                return cat.compatible_scenarios
        return []

    def get_scenario_type(self, scenario_id: str) -> ScenarioType | None:
        for st in self.scenario_rules.types:
            if st.id == scenario_id:
                return st
        return None

    def get_emotion_scenario_mapping(self) -> dict[str, list[str]]:
        return self.scenario_rules.emotion_scenario_mapping

    def get_time_rules(self) -> dict[str, TimeRule]:
        return self.scenario_rules.time_rules

    def get_recommendation_constraints(self) -> RecommendationConstraints:
        return self.recommendation_rules.constraints

    def get_activity_types(self) -> list[str]:
        return self.recommendation_rules.activity_types

    def get_forbidden_phrases(self) -> dict[str, list[str]]:
        return self.ai_behavior_kernel.tone_policy.forbidden_phrases

    def get_anti_manipulation_patterns(self) -> list[AntiManipulationRule]:
        return self.ai_behavior_kernel.anti_manipulation_rules

    def get_spec_hash(self, spec_name: str) -> str:
        return self._spec_hashes.get(spec_name, "")

    def get_all_hashes(self) -> dict[str, str]:
        return dict(self._spec_hashes)

    # -- Governance Accessors (Phase 5.5A) -----------------------------------

    def get_runtime_invariants(self) -> list[RuntimeInvariant]:
        return self.runtime_invariants.invariants

    def get_invariants_by_severity(self, severity: str) -> list[RuntimeInvariant]:
        return [i for i in self.runtime_invariants.invariants if i.severity == severity]

    def get_deterministic_stages(self) -> list[str]:
        return self.determinism_contract.deterministic_stages

    def is_stage_deterministic(self, stage: str) -> bool:
        return stage in self.determinism_contract.deterministic_stages

    def get_explainability_required_steps(self) -> list[str]:
        return self.explainability_schema.explainability_trace.required_fields

    # -- Emotion Space Accessors (Phase 5.5B) --------------------------------

    def get_space_dimensions(self) -> dict[str, SpaceDimension]:
        return self.emotion_space_vocabulary.dimensions

    def get_space_archetypes(self) -> dict[str, SpaceArchetype]:
        return self.space_archetypes.archetypes

    def get_archetype(self, archetype_id: str) -> SpaceArchetype | None:
        return self.space_archetypes.archetypes.get(archetype_id)

    def get_mapping_rules(self) -> dict[str, MappingRule]:
        """Return mapping rules keyed by cognitive_dimension."""
        return {r.cognitive_dimension: r for r in self.mapping_rules.mapping_rules}

    def get_scoring_level(self, level: str) -> ScoringLevel | None:
        return self.scoring_model.scoring.get(level)

    # -- Status ------------------------------------------------------------

    @property
    def is_loaded(self) -> bool:
        return self._loaded


# Module-level singleton
_registry: SpecRegistry | None = None
_registry_lock = threading.Lock()


def get_spec_registry() -> SpecRegistry:
    """Get or create the global Spec Registry singleton (thread-safe)."""
    global _registry
    if _registry is None:
        with _registry_lock:
            if _registry is None:
                _registry = SpecRegistry()
                _registry.load_all()
    return _registry


def reset_spec_registry() -> SpecRegistry:
    """Reset and reload the Spec Registry (for testing)."""
    global _registry
    with _registry_lock:
        _registry = SpecRegistry()
        _registry.load_all()
    return _registry
