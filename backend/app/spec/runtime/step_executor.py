"""Step Executor — Executes individual pipeline steps with Spec validation.

Each step receives Spec-validated input, executes via the appropriate
engine (LLM or rule-based), and returns Spec-validated output.
Records timing and trace data into PipelineContext for observability.
Supports both legacy pipeline and new cognitive architecture.
"""

from __future__ import annotations

import structlog
import time
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

from app.spec.compiler.schema_compiler import (
    CognitiveResolution,
    EmotionAnalysisOutput,
    MotivationMessageOutput,
    RecommendationOutput,
    ScenarioOutput,
)
from app.spec.core.registry import SpecRegistry
from app.spec.enforcement.fallback_manager import FallbackManager
from app.spec.enforcement.schema_enforcer import SchemaEnforcer
from app.spec.enforcement.validators import (
    EmotionValidator,
    MotivationValidator,
    RecommendationValidator,
    ScenarioValidator,
    ValidationResult,
)
from app.spec.runtime.ai_behavior_controller import AIBehaviorController


@dataclass
class StepResult:
    """Result of executing a single pipeline step."""

    step_name: str
    success: bool
    output: Any = None
    validation_result: ValidationResult | None = None
    behavior_audit: Any = None
    fallback_used: bool = False
    latency_ms: int = 0
    error: str | None = None


logger = structlog.get_logger(__name__)


class StepExecutor:
    """Executes individual AI pipeline steps with Spec-enforced validation.

    Each step:
    1. Receives validated input
    2. Executes (LLM call or rule engine)
    3. Validates output against Spec schema
    4. Audits output against AI Behavior Kernel
    5. Falls back if validation fails

    When a PipelineContext is provided, timing and trace data are recorded.
    """

    def __init__(
        self,
        registry: SpecRegistry,
        schema_enforcer: SchemaEnforcer,
        behavior_controller: AIBehaviorController,
        fallback_manager: FallbackManager,
    ) -> None:
        self._registry = registry
        self._schema_enforcer = schema_enforcer
        self._behavior_controller = behavior_controller
        self._fallback_manager = fallback_manager

        # Validators
        self._emotion_validator = EmotionValidator(registry)
        self._scenario_validator = ScenarioValidator(registry)
        self._recommendation_validator = RecommendationValidator(registry)
        self._motivation_validator = MotivationValidator(registry)

    def _audit_fallback(self, step_name: str, output: Any) -> None:
        """Validate fallback output and log warnings. Never blocks — fallback is last resort.

        Per fallback_governance.md: fallback validation is audit-only.
        A failing fallback cannot trigger another fallback (infinite regression).
        """
        try:
            if step_name == "emotion_analysis" and isinstance(output, EmotionAnalysisOutput):
                vr = self._emotion_validator.validate(output)
                if not vr.passed:
                    logger.warning(
                        "fallback.validation.failed",
                        step=step_name,
                        errors=[e.message for e in vr.errors],
                    )
            elif step_name == "recommendation" and isinstance(output, RecommendationOutput):
                vr = self._recommendation_validator.validate(output)
                if not vr.passed:
                    logger.warning(
                        "fallback.validation.failed",
                        step=step_name,
                        errors=[e.message for e in vr.errors],
                    )
            elif step_name == "motivation" and isinstance(output, MotivationMessageOutput):
                vr = self._motivation_validator.validate(output)
                if not vr.passed:
                    logger.warning(
                        "fallback.validation.failed",
                        step=step_name,
                        errors=[e.message for e in vr.errors],
                    )
        except Exception as e:
            logger.warning("fallback.audit.error", step=step_name, error=str(e))

    async def execute_emotion_step(
        self,
        user_text: str,
        llm_call: Callable[[], Awaitable[str]] | None = None,
        context: PipelineContext | None = None,
    ) -> StepResult:
        """Execute the emotion analysis step."""
        from app.spec.runtime.context import PipelineContext

        result = StepResult(step_name="emotion_analysis", success=False)

        # Try LLM path
        if llm_call is not None:
            start: float | None = None
            try:
                start = time.perf_counter()
                raw_output = await llm_call()
                elapsed_ms = int((time.perf_counter() - start) * 1000)

                # Record trace data
                if isinstance(context, PipelineContext):
                    context.raw_outputs["emotion_analysis"] = raw_output
                    context.step_latencies_ms["emotion_analysis"] = elapsed_ms
                result.latency_ms = elapsed_ms

                validated = self._schema_enforcer.enforce("emotion_analysis", raw_output)

                # Validate against Emotion Taxonomy
                vr = self._emotion_validator.validate(validated)
                if isinstance(context, PipelineContext):
                    context.validation_results["emotion_analysis"] = vr

                if not vr.passed:
                    result.error = "; ".join(e.message for e in vr.errors)
                    result.validation_result = vr
                    if isinstance(context, PipelineContext):
                        context.fallback_used["emotion_analysis"] = True
                else:
                    # Audit against behavior rules
                    audit = self._behavior_controller.audit_emotion_output(vr.output)
                    result.output = vr.output
                    result.validation_result = vr
                    result.behavior_audit = audit
                    result.success = True
                    if isinstance(context, PipelineContext):
                        context.fallback_used["emotion_analysis"] = False
                    return result

            except Exception as e:
                result.error = str(e)
                if isinstance(context, PipelineContext):
                    context.fallback_used["emotion_analysis"] = True
                    context.step_latencies_ms.setdefault(
                        "emotion_analysis",
                        int((time.perf_counter() - start) * 1000) if start is not None else 0,
                    )

        # Fallback
        fallback = self._fallback_manager.get_emotion_fallback(user_text)
        self._audit_fallback("emotion_analysis", fallback)
        result.output = fallback
        result.fallback_used = True
        result.success = True
        if isinstance(context, PipelineContext):
            context.fallback_used["emotion_analysis"] = True
        return result

    async def execute_cognitive_resolution_step(
        self,
        emotion: EmotionAnalysisOutput,
        context: PipelineContext | None = None,
    ) -> StepResult:
        """Execute the cognitive resolution step (rule-based, no LLM).

        Transforms emotion analysis into structured cognitive attributes,
        psychological needs, behavior tendencies, intervention strategies,
        and recommendation constraints.
        """
        from app.spec.runtime.cognitive_resolver import CognitiveResolver
        from app.spec.runtime.context import PipelineContext

        result = StepResult(step_name="cognitive_resolution", success=False)

        start: float | None = None
        try:
            start = time.perf_counter()
            cognitive_resolver = CognitiveResolver(self._registry)
            resolution = cognitive_resolver.resolve(
                primary_emotion=emotion.primary_emotion,
                intensity=emotion.intensity,
                secondary_emotion=emotion.secondary_emotion,
            )
            elapsed_ms = int((time.perf_counter() - start) * 1000)

            result.output = resolution
            result.latency_ms = elapsed_ms
            result.success = True

            # Record to context
            if isinstance(context, PipelineContext):
                context.cognitive_resolution = resolution
                context.step_latencies_ms["cognitive_resolution"] = elapsed_ms
                context.fallback_used["cognitive_resolution"] = False

            return result

        except Exception as e:
            result.error = str(e)
            if isinstance(context, PipelineContext):
                context.fallback_used["cognitive_resolution"] = True
                context.step_latencies_ms.setdefault(
                    "cognitive_resolution",
                    int((time.perf_counter() - start) * 1000) if start is not None else 0,
                )

        # Fallback: create minimal cognitive resolution
        fallback = self._create_cognitive_fallback(emotion)
        result.output = fallback
        result.fallback_used = True
        result.success = True
        if isinstance(context, PipelineContext):
            context.cognitive_resolution = fallback
            context.fallback_used["cognitive_resolution"] = True
        return result

    def _create_cognitive_fallback(
        self, emotion: EmotionAnalysisOutput
    ) -> CognitiveResolution:
        """Create a minimal cognitive resolution as fallback."""
        from app.spec.compiler.schema_compiler import (
            CognitiveAttributes,
            PsychologicalNeed,
            BehaviorTendency,
            InterventionStrategy,
            RecommendationConstraints,
            CognitiveResolution,
        )

        # Default moderate attributes
        cognitive_attrs = CognitiveAttributes(
            energy_level="moderate",
            social_tolerance="moderate",
            movement_capacity="moderate",
            stimulation_tolerance="moderate",
            recovery_need="none",
            decision_tolerance="moderate",
            preferred_environment=["quiet", "familiar"],
        )

        psych_need = PsychologicalNeed(
            primary="action",
            secondary=None,
            reasoning="fallback: default action need",
        )

        behavior = BehaviorTendency(
            type="passive",
            reasoning="fallback: neutral tendency",
        )

        intervention = InterventionStrategy(
            strategy_id="default_accompaniment",
            description="默认陪伴策略",
            behavior_goal="温和陪伴",
            constraints={
                "max_duration_minutes": 120,
                "max_decision_points": 2,
                "allowed_scene_types": ["rest", "cafe", "nature", "comfort", "creative"],
                "forbidden_scene_types": [],
            },
        )

        constraints = RecommendationConstraints(
            max_duration_minutes=120,
            max_decision_points=2,
            max_social_interaction="moderate",
            allowed_activity_types=["rest", "cafe", "nature", "comfort", "creative"],
            forbidden_activity_types=[],
            max_stimulation="moderate",
        )

        return CognitiveResolution(
            cognitive_attributes=cognitive_attrs,
            psychological_need=psych_need,
            behavior_tendency=behavior,
            intervention_strategy=intervention,
            recommendation_constraints=constraints,
        )

    async def execute_scenario_step(
        self,
        emotion: EmotionAnalysisOutput,
        time_context: str | None = None,
        rule_engine: Callable[..., Awaitable[Any]] | None = None,
        context: PipelineContext | None = None,
    ) -> StepResult:
        """Execute the scenario reasoning step."""
        from app.spec.runtime.context import PipelineContext

        result = StepResult(step_name="scenario", success=False)

        # Try rule engine path
        if rule_engine is not None:
            try:
                start = time.perf_counter()
                scenario = await rule_engine(emotion, time_context)
                elapsed_ms = int((time.perf_counter() - start) * 1000)

                if isinstance(context, PipelineContext):
                    context.step_latencies_ms["scenario"] = elapsed_ms
                result.latency_ms = elapsed_ms

                vr = self._scenario_validator.validate(scenario)
                if isinstance(context, PipelineContext):
                    context.validation_results["scenario"] = vr

                if vr.passed:
                    result.output = vr.output
                    result.validation_result = vr
                    result.success = True
                    if isinstance(context, PipelineContext):
                        context.fallback_used["scenario"] = False
                    return result
                else:
                    result.error = "; ".join(e.message for e in vr.errors)
                    result.validation_result = vr
                    if isinstance(context, PipelineContext):
                        context.fallback_used["scenario"] = True
            except Exception as e:
                result.error = str(e)
                if isinstance(context, PipelineContext):
                    context.fallback_used["scenario"] = True

        # Fallback
        fallback = self._fallback_manager.get_scenario_fallback(emotion)
        self._audit_fallback("scenario", fallback)
        result.output = fallback
        result.fallback_used = True
        result.success = True
        if isinstance(context, PipelineContext):
            context.fallback_used["scenario"] = True
        return result

    async def execute_recommendation_step(
        self,
        emotion: EmotionAnalysisOutput,
        scenario: ScenarioOutput,
        llm_call: Callable[[], Awaitable[str]] | None = None,
        context: PipelineContext | None = None,
        poi_candidates: list | None = None,
    ) -> StepResult:
        """Execute the recommendation generation step."""
        from app.spec.runtime.context import PipelineContext

        result = StepResult(step_name="recommendation", success=False)

        if llm_call is not None:
            try:
                start = time.perf_counter()
                raw_output = await llm_call()
                elapsed_ms = int((time.perf_counter() - start) * 1000)

                if isinstance(context, PipelineContext):
                    context.raw_outputs["recommendation"] = raw_output
                    context.step_latencies_ms["recommendation"] = elapsed_ms
                result.latency_ms = elapsed_ms

                validated = self._schema_enforcer.enforce("recommendation", raw_output)

                vr = self._recommendation_validator.validate(validated)
                if isinstance(context, PipelineContext):
                    context.validation_results["recommendation"] = vr

                if not vr.passed:
                    result.error = "; ".join(e.message for e in vr.errors)
                    result.validation_result = vr
                    if isinstance(context, PipelineContext):
                        context.fallback_used["recommendation"] = True
                else:
                    audit = self._behavior_controller.audit_recommendation_output(vr.output)
                    result.output = vr.output
                    result.validation_result = vr
                    result.behavior_audit = audit
                    result.success = True
                    if isinstance(context, PipelineContext):
                        context.fallback_used["recommendation"] = False
                    return result

            except Exception as e:
                result.error = str(e)
                if isinstance(context, PipelineContext):
                    context.fallback_used["recommendation"] = True

        city = None
        if isinstance(context, PipelineContext):
            city = context.user_city or (context.orchestration_context or {}).get("city")

        fallback = self._fallback_manager.get_recommendation_fallback(
            emotion,
            poi_candidates=poi_candidates,
            city=city,
        )
        self._audit_fallback("recommendation", fallback)
        result.output = fallback
        result.fallback_used = True
        result.success = True
        if isinstance(context, PipelineContext):
            context.fallback_used["recommendation"] = True
        return result

    async def execute_motivation_step(
        self,
        emotion: EmotionAnalysisOutput,
        scenario: ScenarioOutput,
        recommendations: RecommendationOutput,
        llm_call: Callable[[], Awaitable[str]] | None = None,
        context: PipelineContext | None = None,
    ) -> StepResult:
        """Execute the motivation message step."""
        from app.spec.runtime.context import PipelineContext

        result = StepResult(step_name="motivation", success=False)

        if llm_call is not None:
            try:
                start = time.perf_counter()
                raw_output = await llm_call()
                elapsed_ms = int((time.perf_counter() - start) * 1000)

                if isinstance(context, PipelineContext):
                    context.raw_outputs["motivation"] = raw_output
                    context.step_latencies_ms["motivation"] = elapsed_ms
                result.latency_ms = elapsed_ms

                validated = self._schema_enforcer.enforce("motivation", raw_output)

                vr = self._motivation_validator.validate(validated)
                if isinstance(context, PipelineContext):
                    context.validation_results["motivation"] = vr

                if not vr.passed:
                    # If coercion detected, replace with safe default
                    critical = any(
                        e.code.startswith("MOT-V02") for e in vr.errors
                    )
                    if critical:
                        safe = self._behavior_controller.get_safe_default_motivation()
                        result.output = safe
                        result.fallback_used = True
                        result.success = True
                        if isinstance(context, PipelineContext):
                            context.fallback_used["motivation"] = True
                        return result
                    result.error = "; ".join(e.message for e in vr.errors)
                    result.validation_result = vr
                    if isinstance(context, PipelineContext):
                        context.fallback_used["motivation"] = True
                else:
                    audit = self._behavior_controller.audit_motivation_output(vr.output)
                    if not audit.passed:
                        safe = self._behavior_controller.get_safe_default_motivation()
                        result.output = safe
                        result.fallback_used = True
                        result.success = True
                        if isinstance(context, PipelineContext):
                            context.fallback_used["motivation"] = True
                        return result
                    result.output = vr.output
                    result.validation_result = vr
                    result.behavior_audit = audit
                    result.success = True
                    if isinstance(context, PipelineContext):
                        context.fallback_used["motivation"] = False
                    return result

            except Exception as e:
                result.error = str(e)
                if isinstance(context, PipelineContext):
                    context.fallback_used["motivation"] = True

        fallback = self._fallback_manager.get_motivation_fallback(emotion)
        self._audit_fallback("motivation", fallback)
        result.output = fallback
        result.fallback_used = True
        result.success = True
        if isinstance(context, PipelineContext):
            context.fallback_used["motivation"] = True
        return result

    # -------------------------------------------------------------------
    # Phase 5.5D: Emotion Space Matching Step
    # -------------------------------------------------------------------

    async def execute_emotion_space_matching_step(
        self,
        cognitive_resolution: CognitiveResolution,
        context: PipelineContext | None = None,
    ) -> StepResult:
        """Execute the emotion space matching step (rule-based, no LLM).

        Maps cognitive state to space archetypes via deterministic scoring.
        """
        from app.spec.runtime.context import PipelineContext
        from app.spec.runtime.emotion_space_matcher import EmotionSpaceMatcher

        result = StepResult(step_name="space_matching", success=False)

        start: float | None = None
        try:
            start = time.perf_counter()
            matcher = EmotionSpaceMatcher(self._registry)
            space_result = matcher.match(cognitive_resolution)
            elapsed_ms = int((time.perf_counter() - start) * 1000)

            # Convert to Pydantic output
            from app.spec.compiler.schema_compiler import (
                SpaceMatchingOutput,
                SpaceRequirementsOutput,
                ScoredArchetypeOutput,
                DimensionScoreOutput,
                InvariantCheckOutput,
            )

            req_dict = space_result.space_requirements.as_dict()
            space_output = SpaceMatchingOutput(
                space_requirements=SpaceRequirementsOutput(
                    stimulation_range=req_dict.get("stimulation", []),
                    social_pressure_range=req_dict.get("social_pressure", []),
                    recovery_range=req_dict.get("recovery_alignment", []),
                    decision_range=req_dict.get("decision_weight", []),
                    physical_range=req_dict.get("physical_demand", []),
                ),
                ranked_archetypes=[
                    ScoredArchetypeOutput(
                        archetype_id=sa.archetype_id,
                        archetype_name_zh=sa.archetype_name_zh,
                        total_score=sa.total_score,
                        tags=sa.tags,
                        invariant_violated=sa.invariant_violated,
                        violation_reason=sa.violation_reason,
                        dimension_scores=[
                            DimensionScoreOutput(**ds.__dict__)
                            for ds in sa.dimension_scores
                        ],
                    )
                    for sa in space_result.ranked_archetypes
                ],
                matching_rules_applied=space_result.matching_rules_applied,
                invariant_checks=[
                    InvariantCheckOutput(**ic.__dict__)
                    for ic in space_result.invariant_checks
                ],
            )

            result.output = space_output
            result.latency_ms = elapsed_ms
            result.success = True

            if isinstance(context, PipelineContext):
                context.space_matching = space_output
                context.step_latencies_ms["space_matching"] = elapsed_ms
                context.fallback_used["space_matching"] = False

            return result

        except Exception as e:
            result.error = str(e)
            if isinstance(context, PipelineContext):
                context.fallback_used["space_matching"] = True
                context.step_latencies_ms.setdefault(
                    "space_matching",
                    int((time.perf_counter() - start) * 1000) if start is not None else 0,
                )

        # Fallback: use preferred_environment from cognitive attributes
        fallback = self._create_space_matching_fallback(cognitive_resolution)
        result.output = fallback
        result.fallback_used = True
        result.success = True
        if isinstance(context, PipelineContext):
            context.space_matching = fallback
            context.fallback_used["space_matching"] = True
        return result

    def _create_space_matching_fallback(
        self, cognitive_resolution: CognitiveResolution
    ) -> SpaceMatchingOutput:
        """Create a minimal space matching fallback based on preferred_environment."""
        from app.spec.compiler.schema_compiler import (
            SpaceMatchingOutput,
            SpaceRequirementsOutput,
            ScoredArchetypeOutput,
        )

        preferred = cognitive_resolution.cognitive_attributes.preferred_environment
        # Map preferred_environment tags to default archetype
        if "quiet" in preferred or "familiar" in preferred:
            best_id = "quiet_cafe"
        elif "dynamic" in preferred:
            best_id = "active_outdoor"
        elif "social" in preferred:
            best_id = "social_hub"
        else:
            best_id = "quiet_cafe"

        return SpaceMatchingOutput(
            space_requirements=SpaceRequirementsOutput(),
            ranked_archetypes=[
                ScoredArchetypeOutput(
                    archetype_id=best_id,
                    archetype_name_zh="fallback",
                    total_score=0,
                )
            ],
            matching_rules_applied=["fallback:preferred_environment_mapping"],
            invariant_checks=[],
        )

    # -------------------------------------------------------------------
    # Phase 5.5C: Explainability Step
    # -------------------------------------------------------------------

    async def execute_explainability_step(
        self,
        context: PipelineContext,
    ) -> StepResult:
        """Execute the explainability building step (rule-based, no LLM).

        Builds the full reasoning trace from deterministic pipeline data.
        """
        from app.spec.runtime.context import PipelineContext
        from app.spec.runtime.explainability_builder import ExplainabilityBuilder

        result = StepResult(step_name="explainability", success=False)

        start: float | None = None
        try:
            start = time.perf_counter()
            builder = ExplainabilityBuilder(self._registry)
            trace = builder.build(context)
            elapsed_ms = int((time.perf_counter() - start) * 1000)

            result.output = trace
            result.latency_ms = elapsed_ms
            result.success = True

            if isinstance(context, PipelineContext):
                context.explainability_trace = trace
                context.step_latencies_ms["explainability"] = elapsed_ms
                context.fallback_used["explainability"] = False

            return result

        except Exception as e:
            result.error = str(e)
            if isinstance(context, PipelineContext):
                context.fallback_used["explainability"] = True
                context.step_latencies_ms.setdefault(
                    "explainability",
                    int((time.perf_counter() - start) * 1000) if start is not None else 0,
                )

        # Fallback: minimal trace
        from app.spec.compiler.schema_compiler import (
            ExplainabilityTraceOutput,
            ScoredArchetypeOutput,
            SpaceRequirementsOutput,
        )
        trace = ExplainabilityTraceOutput(
            emotion={},
            cognitive_state={},
            space_requirements=SpaceRequirementsOutput(),
            archetype_match=ScoredArchetypeOutput(
                archetype_id="fallback",
                archetype_name_zh="fallback",
                total_score=0,
            ),
            final_recommendation={},
            llm_role="narration_only",
            chain_completeness=False,
        )
        result.output = trace
        result.fallback_used = True
        result.success = True
        if isinstance(context, PipelineContext):
            context.explainability_trace = trace
            context.fallback_used["explainability"] = True
        return result
