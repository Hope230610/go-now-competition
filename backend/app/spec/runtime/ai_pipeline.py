"""Spec-Bound AI Pipeline — Orchestrates AI execution bound to the Spec Layer.

This module replaces the existing session.py pipeline with a
Spec-enforced version where every step is validated against
the Spec definitions.

Accepts an optional PipelineContext for unified state management
and traceability. When provided, all step outputs, compiled prompts,
timing, and validation results are recorded into the context.
"""

from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

import structlog

from app.spec.compiler.domain_mapper import DomainMapper
from app.spec.compiler.prompt_compiler import CompiledPrompt, PromptCompiler
from app.spec.compiler.schema_compiler import (
    EmotionAnalysisOutput,
    MotivationMessageOutput,
    RecommendationOutput,
    ScenarioOutput,
    SpaceMatchingOutput,
)
from app.spec.core.registry import SpecRegistry, get_spec_registry
from app.spec.enforcement.fallback_manager import FallbackManager
from app.spec.enforcement.injection_detector import (
    InjectionDetector,
    InjectionVerdict,
    get_injection_detector,
)
from app.spec.enforcement.schema_enforcer import SchemaEnforcer, get_schema_enforcer
from app.spec.runtime.ai_behavior_controller import AIBehaviorController
from app.spec.runtime.context import ArchetypeSelectionTrace, PipelineContext
from app.spec.runtime.step_executor import StepExecutor, StepResult
from app.spec.safety.crisis_detector import CrisisDetector, CrisisVerdict
from app.spec.safety.constraint_gate import ConstraintGate
from app.spec.safety.post_pipeline_audit import PostPipelineAudit

logger = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# Presence anchor for silent path (Behavior Control Layer v1)
# ---------------------------------------------------------------------------

_PRESENCE_ANCHORS = {
    "疲惫": "今天辛苦了，好好休息就好。",
    "焦虑": "深呼吸，现在不需要做任何决定。",
    "压力": "给自己一点空间，慢慢来。",
    "孤独": "你不是一个人，我一直在这里。",
    "无聊": "不着急，等你准备好了再说。",
    "烦躁": "先让自己静一静，没什么大不了的。",
    "难过": "难过的时候就让情绪流动，不用强撑。",
    "伤心": "允许自己难过，这很正常。",
    "低落": "低落的日子会过去的。",
    "迷茫": "迷茫的时候，先停下来就好。",
}

_DEFAULT_PRESENCE_ANCHOR = "今天好好休息，不着急。"


def _generate_presence_anchor(emotion, context) -> str:
    """Generate a presence anchor message for the silent path.

    Pure function — no LLM call.  Uses emotion label to select
    an empathetic, non-action-oriented message.
    """
    primary = getattr(emotion, "primary_emotion", "") or ""
    msg = _PRESENCE_ANCHORS.get(primary, _DEFAULT_PRESENCE_ANCHOR)

    # Optionally add memory context if available
    if context is not None:
        memory_snippet = getattr(context, "_memory_snippet", "")
        if memory_snippet:
            # Append a gentle memory reference
            msg += f"\n{memory_snippet}"

    return msg


# ---------------------------------------------------------------------------
# Archetype Explainability Builder (Phase 6C)
# ---------------------------------------------------------------------------

class ArchetypeExplainabilityBuilder:
    """Builds ArchetypeSelectionTrace from pipeline context state.

    Reads from context after selection step. Does NOT modify scoring,
    selection, or constraint logic. Pure read + trace construction.
    """

    @staticmethod
    def build(context: PipelineContext | None) -> ArchetypeSelectionTrace | None:
        """Build selection trace from current context state.

        Returns None if context or space_matching is missing.
        """
        if context is None or context.space_matching is None:
            return None

        space_result = context.space_matching
        ranked = space_result.ranked_archetypes
        selected_id = context.selected_candidates[0] if context.selected_candidates else None

        trace = ArchetypeSelectionTrace()

        # -- Top choice --
        if selected_id:
            for sa in ranked:
                if sa.archetype_id == selected_id and not sa.invariant_violated:
                    trace.top_choice_id = sa.archetype_id
                    trace.top_choice_name = sa.archetype_name_zh
                    trace.top_choice_score = sa.total_score
                    trace.top_choice_dimension_scores = [
                        {
                            "dimension": ds.dimension,
                            "archetype_value": ds.archetype_value,
                            "target_range": ds.target_range,
                            "points": ds.points,
                            "match_type": ds.match_type,
                        }
                        for ds in sa.dimension_scores
                    ]
                    break

        # -- Runner-up --
        valid_non_selected = [
            sa for sa in ranked
            if not sa.invariant_violated and sa.archetype_id != selected_id
        ]
        # Also filter against constraint-gate if available
        if context.scored_candidates:
            allowed_ids = {c["activity_type"] for c in context.scored_candidates}
            valid_non_selected = [
                sa for sa in valid_non_selected if sa.archetype_id in allowed_ids
            ]
        if valid_non_selected:
            runner = valid_non_selected[0]
            trace.runner_up_id = runner.archetype_id
            trace.runner_up_name = runner.archetype_name_zh
            trace.runner_up_score = runner.total_score

        # -- Score margin --
        if trace.top_choice_score is not None and trace.runner_up_score is not None:
            trace.score_margin = trace.top_choice_score - trace.runner_up_score
        else:
            trace.score_margin = None

        # -- Eliminated archetypes --
        eliminated = []
        for sa in ranked:
            if sa.archetype_id == selected_id:
                continue
            reason = None
            if sa.invariant_violated:
                reason = sa.violation_reason or "Runtime invariant violated"
            elif context.scored_candidates:
                allowed_ids = {c["activity_type"] for c in context.scored_candidates}
                if sa.archetype_id not in allowed_ids:
                    reason = "Eliminated by constraint gate"
            if reason:
                eliminated.append({
                    "archetype_id": sa.archetype_id,
                    "archetype_name": sa.archetype_name_zh,
                    "score": sa.total_score,
                    "reason": reason,
                })
        trace.eliminated_archetypes = eliminated

        # -- Invariant results --
        trace.invariants_checked = [
            {
                "invariant_id": ic.invariant_id,
                "invariant_name": ic.invariant_name,
                "passed": ic.passed,
                "details": ic.details,
            }
            for ic in space_result.invariant_checks
        ]

        # -- Constraint violations --
        trace.constraint_violations = list(context.constraint_violations)
        trace.constraint_filtered_count = len(context.scored_candidates)

        # -- Space requirements snapshot --
        req = space_result.space_requirements
        trace.space_requirements = {
            "stimulation_range": req.stimulation_range,
            "social_pressure_range": req.social_pressure_range,
            "recovery_range": req.recovery_range,
            "decision_range": req.decision_range,
            "physical_range": req.physical_range,
        }

        # -- Mapping rules --
        trace.matching_rules_applied = list(space_result.matching_rules_applied)

        # -- Totals --
        trace.total_archetypes_scored = len(ranked)
        trace.total_archetypes_valid = len([
            sa for sa in ranked if not sa.invariant_violated
        ])
        trace.total_archetypes_eliminated = len(eliminated)

        return trace


@dataclass
class PipelineResult:
    """Complete result of the Spec-bound AI pipeline."""

    success: bool
    emotion_analysis: EmotionAnalysisOutput | None = None
    scenario: ScenarioOutput | None = None
    recommendation: RecommendationOutput | None = None
    motivation: MotivationMessageOutput | None = None
    steps: list[StepResult] = field(default_factory=list)
    injection_blocked: bool = False
    crisis_detected: bool = False
    crisis_response: dict | None = None
    safety_flag: bool = False
    errors: list[str] = field(default_factory=list)

    # 6B-Core: Deterministic selection trace
    selected_archetype_id: str | None = None
    selected_archetype_name: str | None = None
    space_matching_result: SpaceMatchingOutput | None = None
    constraint_violations: list[dict] = field(default_factory=list)

    # 6C: Archetype explainability trace
    selection_trace: ArchetypeSelectionTrace | None = None

    # Behavior Control Layer v1
    intervention_policy: str | None = None
    intervention_strength: float | None = None
    policy_reasoning: str | None = None

    @classmethod
    def from_context(cls, ctx: PipelineContext) -> PipelineResult:
        """Build a PipelineResult from a fully-populated PipelineContext."""
        # Determine intervention fields from context
        intervention_policy = None
        intervention_strength = None
        policy_reasoning = None
        if ctx.policy_decision is not None:
            pd = ctx.policy_decision
            intervention_policy = pd.policy
            intervention_strength = pd.strength
            policy_reasoning = pd.reasoning

        return cls(
            success=not ctx.errors and not ctx.injection_blocked and not ctx.crisis_detected,
            emotion_analysis=ctx.emotion_analysis,
            scenario=ctx.scenario_result,
            recommendation=ctx.recommendations,
            motivation=ctx.motivation_message,
            injection_blocked=ctx.injection_blocked,
            crisis_detected=ctx.crisis_detected,
            crisis_response=ctx.crisis_response,
            safety_flag=ctx.safety_flag,
            errors=list(ctx.errors),
            # 6B-Core: Deterministic selection trace
            selected_archetype_id=ctx.selected_candidates[0] if ctx.selected_candidates else None,
            selected_archetype_name=ctx.selected_archetype_name,
            space_matching_result=ctx.space_matching,
            constraint_violations=ctx.constraint_violations,
            # 6C: Archetype explainability trace
            selection_trace=ctx.selection_trace,
            # Behavior Control Layer v1
            intervention_policy=intervention_policy,
            intervention_strength=intervention_strength,
            policy_reasoning=policy_reasoning,
        )

    def to_response_dict(self) -> dict[str, Any]:
        """Convert to response dictionary matching AnalyzeResponse schema."""
        return {
            "emotion_analysis": self.emotion_analysis.model_dump() if self.emotion_analysis else None,
            "scenario_reasoning": self.scenario.model_dump() if self.scenario else None,
            "recommendation": self.recommendation.model_dump() if self.recommendation else None,
            "motivation_message": self.motivation.message if self.motivation else None,
            "crisis_detected": self.crisis_detected,
            "crisis_response": self.crisis_response,
            "safety_flag": self.safety_flag,
            # 6B-Core: Deterministic selection trace
            "selected_archetype": {
                "id": self.selected_archetype_id,
                "name": self.selected_archetype_name,
            } if self.selected_archetype_id else None,
            # 6C: Archetype explainability trace
            "selection_trace": self._trace_to_dict() if self.selection_trace else None,
        }

    def _trace_to_dict(self) -> dict[str, Any] | None:
        """Serialize selection_trace to dictionary for API response."""
        if self.selection_trace is None:
            return None
        t = self.selection_trace
        return {
            "top_choice": {
                "archetype_id": t.top_choice_id,
                "archetype_name": t.top_choice_name,
                "score": t.top_choice_score,
                "dimension_scores": t.top_choice_dimension_scores,
            } if t.top_choice_id else None,
            "runner_up": {
                "archetype_id": t.runner_up_id,
                "archetype_name": t.runner_up_name,
                "score": t.runner_up_score,
            } if t.runner_up_id else None,
            "score_margin": t.score_margin,
            "eliminated_archetypes": t.eliminated_archetypes,
            "invariants_checked": t.invariants_checked,
            "constraint_violations": t.constraint_violations,
            "constraint_filtered_count": t.constraint_filtered_count,
            "space_requirements": t.space_requirements,
            "matching_rules_applied": t.matching_rules_applied,
            "totals": {
                "scored": t.total_archetypes_scored,
                "valid": t.total_archetypes_valid,
                "eliminated": t.total_archetypes_eliminated,
            },
        }


class SpecBoundAIPipeline:
    """Orchestrates the full AI pipeline with Spec-enforced validation.

    Every step goes through:
    1. Spec-defined prompt compilation
    2. LLM execution (or rule engine)
    3. Schema validation
    4. Spec constraint validation
    5. AI Behavior Kernel audit
    6. Fallback on failure

    Pipeline flow:
        Input -> Injection Check -> Emotion -> Scenario -> Recommendation -> Motivation -> Response

    When a PipelineContext is provided to execute(), all intermediate state
    (compiled prompts, raw outputs, latencies, validation results) is recorded
    for traceability.
    """

    def __init__(
        self,
        registry: SpecRegistry | None = None,
        prompt_compiler: PromptCompiler | None = None,
        schema_enforcer: SchemaEnforcer | None = None,
        injection_detector: InjectionDetector | None = None,
        step_timeout_s: float = 30.0,
    ) -> None:
        self._registry = registry or get_spec_registry()
        self._prompt_compiler = prompt_compiler or PromptCompiler(self._registry)
        self._schema_enforcer = schema_enforcer or get_schema_enforcer()
        self._injection_detector = injection_detector or get_injection_detector()
        self._step_timeout_s = step_timeout_s

        self._behavior_controller = AIBehaviorController(self._registry)
        self._fallback_manager = FallbackManager()
        self._crisis_detector = CrisisDetector()
        self._constraint_gate = ConstraintGate()
        self._post_pipeline_audit = PostPipelineAudit()
        self._step_executor = StepExecutor(
            registry=self._registry,
            schema_enforcer=self._schema_enforcer,
            behavior_controller=self._behavior_controller,
            fallback_manager=self._fallback_manager,
        )

        # Compile prompts at init
        self._compiled_prompts = self._prompt_compiler.compile_all()

    def get_compiled_prompt(self, name: str) -> CompiledPrompt:
        """Get a compiled prompt for external use (e.g., by GeminiClient)."""
        prompt = self._compiled_prompts.get(name)
        if prompt is None:
            available = list(self._compiled_prompts.keys())
            raise KeyError(
                f"No compiled prompt named '{name}'. Available: {available}"
            )
        return prompt

    def _log_pipeline_result(
        self, result: PipelineResult, latency_ms: int, context: PipelineContext | None
    ) -> None:
        """Log structured pipeline summary per observability_governance.md §5."""
        fallback_count = sum(1 for v in (context.fallback_used or {}).values() if v) if context else 0
        degraded_steps = [k for k, v in (context.fallback_used or {}).items() if v] if context else []
        logger.info(
            "pipeline.completed",
            success=result.success,
            steps_completed=len(result.steps),
            fallback_used_count=fallback_count,
            degraded_steps=degraded_steps,
            latency_ms=latency_ms,
            injection_blocked=result.injection_blocked,
            crisis_detected=result.crisis_detected,
            safety_flag=result.safety_flag,
        )

    async def execute(
        self,
        user_text: str,
        emotion_llm_call: Callable[[str], Awaitable[str]] | None = None,
        recommendation_llm_call: Callable[[str], Awaitable[str]] | None = None,
        motivation_llm_call: Callable[[str], Awaitable[str]] | None = None,
        scenario_rule_engine: Callable[..., Awaitable[Any]] | None = None,
        context: PipelineContext | None = None,
        scoring_service=None,
        db=None,
    ) -> PipelineResult:
        """Execute the full Spec-bound pipeline.

        Args:
            user_text: Raw user input text
            emotion_llm_call: Async callable that takes prompt string, returns JSON string
            recommendation_llm_call: Async callable that takes prompt string, returns JSON
            motivation_llm_call: Async callable that takes prompt string, returns JSON
            scenario_rule_engine: Async callable that takes (emotion, time_ctx), returns Scenario
            context: Optional PipelineContext for unified state and traceability

        Returns:
            PipelineResult with all validated outputs
        """
        pipeline_start = time.perf_counter()
        # Create steps list for local tracking (also stored on result)
        steps: list[StepResult] = []
        errors: list[str] = []

        if context is not None:
            context.errors = errors

        # -- Pre-flight: Injection Detection --
        scan = self._injection_detector.scan(user_text)
        if scan.verdict == InjectionVerdict.BLOCKED:
            if context is not None:
                context.injection_blocked = True
                context.injection_info = {
                    "category": scan.category,
                    "matched_pattern": scan.matched_pattern,
                }
            return PipelineResult(
                success=False,
                injection_blocked=True,
                errors=[f"Input blocked: {scan.category} ({scan.matched_pattern})"],
            )

        # Use sanitized text if available
        effective_text = scan.sanitized_text or user_text
        if context is not None:
            context.sanitized_input = effective_text

        # -- Pre-flight: Crisis Detection --
        crisis_result = self._crisis_detector.scan(effective_text)
        if crisis_result.verdict == CrisisVerdict.CRISIS:
            crisis_response = self._crisis_detector.get_crisis_response()
            if context is not None:
                context.crisis_detected = True
                context.crisis_info = {
                    "category": crisis_result.category,
                    "severity": crisis_result.severity,
                    "matched_patterns": ",".join(crisis_result.matched_patterns),
                }
                context.crisis_response = crisis_response
            logger.warning(
                "pipeline.crisis_detected",
                severity=crisis_result.severity,
                category=crisis_result.category,
            )
            return PipelineResult(
                success=False,
                crisis_detected=True,
                crisis_response=crisis_response,
                errors=[f"Crisis detected: {crisis_result.category} ({crisis_result.severity})"],
            )
        elif crisis_result.verdict == CrisisVerdict.HIGH:
            if context is not None:
                context.safety_flag = True
                context.crisis_info = {
                    "category": crisis_result.category,
                    "severity": crisis_result.severity,
                    "response_template": crisis_result.response_template or "",
                }

        # -- Step 1: Emotion Analysis --
        try:
            emotion_result = await asyncio.wait_for(
                self._step_executor.execute_emotion_step(
                    user_text=effective_text,
                    llm_call=self._wrap_emotion_llm(emotion_llm_call, effective_text, context),
                    context=context,
                ),
                timeout=self._step_timeout_s,
            )
        except asyncio.TimeoutError:
            logger.warning(
                "pipeline.step.timeout",
                step="emotion_analysis",
                timeout_s=self._step_timeout_s,
            )
            # Route through fallback instead of killing the pipeline
            fallback_output = self._fallback_manager.get_emotion_fallback(effective_text)
            emotion_result = StepResult(
                step_name="emotion_analysis",
                success=True,
                output=fallback_output,
                fallback_used=True,
                error=f"Step timed out after {self._step_timeout_s}s, using fallback",
            )
            if context is not None:
                context.fallback_used["emotion_analysis"] = True
        steps.append(emotion_result)

        if context is not None:
            context.emotion_analysis = emotion_result.output

        # -- Consensus confidence adjustment (multi-model consensus) --
        # When consensus is available, adjust emotion confidence to reflect
        # multi-model agreement level. Scene matching downstream uses this
        # confidence for its own confidence model.
        if context is not None and hasattr(context, '_consensus_result'):
            consensus = context._consensus_result
            if not consensus.get("consensus_degraded", True):
                consensus_confidence = consensus.get("final_confidence", 1.0)
                if emotion_result.output is not None:
                    original_conf = emotion_result.output.confidence
                    adjusted_conf = min(1.0, original_conf * consensus_confidence)
                    emotion_result.output.confidence = round(adjusted_conf, 3)
                    logger.info(
                        "pipeline.consensus.confidence_adjusted",
                        original=original_conf,
                        consensus=consensus_confidence,
                        adjusted=adjusted_conf,
                    )
            # Store consensus secondary emotions as supplementary tags
            # for expanded scene candidate pool (task 3.2)
            secondary_emotions = consensus.get("secondary_emotions", [])
            if secondary_emotions and context is not None:
                context.behavioral_context["consensus_secondary_emotions"] = secondary_emotions
                logger.info(
                    "pipeline.consensus.secondary_emotions",
                    emotions=secondary_emotions,
                )

        # -- Step 1.2: Action Intent Detection (pure rule, ~0ms) --
        from app.schemas.action_intent import ActionIntentType
        from app.services.behavior.intent_detector import detect_intent_signal

        intent_signal = detect_intent_signal(effective_text)
        recommendation_required = intent_signal.intent_type == ActionIntentType.GO_OUT
        if context is not None:
            context.action_intent = intent_signal
            context.recommendation_required = recommendation_required
        logger.info(
            "pipeline.action_intent.detected",
            intent_type=intent_signal.intent_type.value,
            confidence=intent_signal.confidence,
            ambivalence=intent_signal.ambivalence,
            matched_patterns=intent_signal.matched_patterns,
            recommendation_required=recommendation_required,
        )

        # -- Step 1.5: Cognitive Resolution (Phase 2: Cognitive Architecture) --
        try:
            cognitive_result = await asyncio.wait_for(
                self._step_executor.execute_cognitive_resolution_step(
                    emotion=emotion_result.output,
                    context=context,
                ),
                timeout=self._step_timeout_s,
            )
        except asyncio.TimeoutError:
            cognitive_result = StepResult(
                step_name="cognitive_resolution",
                success=False,
                error=f"Step timed out after {self._step_timeout_s}s",
            )
            if context is not None:
                context.fallback_used["cognitive_resolution"] = True
        steps.append(cognitive_result)

        if not cognitive_result.success or cognitive_result.output is None:
            errors.append(f"Cognitive resolution step failed: {cognitive_result.error}")
            # Cognitive resolution failure is non-fallback, continue with warning
            if context is not None:
                context.errors.append(f"Warning: cognitive resolution failed, using defaults")

        # -- Step 1.7: Emotion Space Matching (Phase 5.5B) --
        # Deterministic mapping: cognitive state → space archetype
        # 6B-Core: This step is now ACTIVE and feeds forward to selection
        if cognitive_result.success and cognitive_result.output is not None:
            try:
                space_matching_result = await asyncio.wait_for(
                    self._step_executor.execute_emotion_space_matching_step(
                        cognitive_resolution=cognitive_result.output,
                        context=context,
                    ),
                    timeout=self._step_timeout_s,
                )
            except asyncio.TimeoutError:
                space_matching_result = StepResult(
                    step_name="space_matching",
                    success=False,
                    error=f"Step timed out after {self._step_timeout_s}s",
                )
                if context is not None:
                    context.fallback_used["space_matching"] = True
            steps.append(space_matching_result)

            if not space_matching_result.success or space_matching_result.output is None:
                if context is not None:
                    context.errors.append(f"Warning: space matching failed, using fallback")
        else:
            # No cognitive resolution, skip space matching
            if context is not None:
                context.errors.append(f"Warning: skipping space matching (no cognitive resolution)")

        # ===================================================================
        # Behavior Control Layer v1: Steps 2.0, 2.1, 2.2
        # ===================================================================
        from app.schemas.behavior import BehaviorProbability, InterventionProfile, PolicyDecision

        # -- Step 2.0: Behavior Probability Estimation --
        bp_result: BehaviorProbability | None = None
        trajectory: list = []
        if context is not None and context.user_behavior_state is not None:
            try:
                from app.services.behavior.probability_estimator import estimate_probability

                state = context.user_behavior_state
                emotion_out = emotion_result.output

                # Get last outing time from behavior state trajectory
                last_outing_at = None
                trajectory = getattr(state, "trajectory", None) or []
                for entry in reversed(trajectory):
                    if entry.get("outcome") == "success":
                        last_outing_at = entry.get("timestamp")
                        break

                # Count feedbacks for signal quality
                feedback_count = len(trajectory)

                # Extract place_type_success from trajectory
                place_type_success = {}
                if trajectory:
                    latest_entry = trajectory[-1]
                    place_type_success = latest_entry.get("place_type_success", {})

                bp_result = estimate_probability(
                    success_signal=getattr(state, "success_signal", 0.0),
                    momentum=getattr(state, "momentum", 0.0),
                    resistance_level=getattr(state, "resistance_level", 0.5),
                    activation_capacity=getattr(state, "activation_capacity", 0.5),
                    fatigue_level=getattr(state, "fatigue_level", 0.0),
                    emotion_valence=emotion_out.valence or 0.0,
                    emotion_intensity=(emotion_out.intensity or 5) / 10.0,
                    recent_patterns=getattr(state, "recent_patterns", []) or [],
                    emotion_label=emotion_out.primary_emotion,
                    last_outing_at=last_outing_at,
                    feedback_count=feedback_count,
                    place_type_success=place_type_success,
                )
                context.behavior_probability = bp_result
                context.fallback_used["behavior_probability"] = False
                logger.info(
                    "pipeline.behavior_probability",
                    p_go_out=bp_result.p_go_out,
                    signal_quality=bp_result.signal_quality,
                )
            except Exception as e:
                context.fallback_used["behavior_probability"] = True
                logger.warning("pipeline.behavior_probability.error", error=str(e))
        else:
            # No behavior state available — use neutral default
            bp_result = BehaviorProbability(
                p_go_out=0.5, p_stay_home=0.3, p_delay_action=0.2,
                confidence=0.3, signal_quality="cold_start",
            )
            if context is not None:
                context.behavior_probability = bp_result
                context.fallback_used["behavior_probability"] = True

        # -- Step 2.1: Policy Engine --
        pd_result: PolicyDecision | None = None
        if bp_result is not None:
            try:
                from app.services.behavior.policy_engine import select_policy

                state = context.user_behavior_state if context else None
                experiment_ctx = getattr(self, "_experiment_context", None)

                # Cold-start override: first sessions with no behavior state → first_session
                behavior_state_label = getattr(state, "current_state", None) if state else None
                orch_ctx = context.orchestration_context if context else {}
                if (
                    behavior_state_label is None
                    and orch_ctx.get("cold_start")
                    and orch_ctx.get("session_count", 0) <= 3
                ):
                    behavior_state_label = "first_session"

                # Extract intervention_type_success from trajectory
                intervention_type_success = {}
                if trajectory:
                    latest_entry = trajectory[-1]
                    intervention_type_success = latest_entry.get("intervention_type_success", {})

                pd_result = select_policy(
                    probability=bp_result,
                    behavior_state=behavior_state_label,
                    momentum=getattr(state, "momentum", 0.0) if state else 0.0,
                    trajectory=getattr(state, "trajectory", None) if state else None,
                    experiment_variant=experiment_ctx.get("variant") if experiment_ctx else None,
                    experiment_policy_override=experiment_ctx.get("policy_override") if experiment_ctx else None,
                    emotion_valence=emotion_result.output.valence,
                    intervention_type_success=intervention_type_success,
                )
                context.policy_decision = pd_result
                context.fallback_used["policy_engine"] = False
                logger.info(
                    "pipeline.policy_decision",
                    policy=pd_result.policy,
                    source=pd_result.policy_source,
                    strength=pd_result.strength,
                )
            except Exception as e:
                if context is not None:
                    context.fallback_used["policy_engine"] = True
                logger.warning("pipeline.policy_engine.error", error=str(e))
                pd_result = PolicyDecision(
                    policy="neutral_suggestion", strength=0.7,
                    reasoning=f"Policy engine error: {e}", policy_source="rule",
                )
                if context is not None:
                    context.policy_decision = pd_result

        # -- Step 2.15: Intent-Aware Policy Modifier (pure rule, ~0ms) --
        if pd_result is not None and context is not None:
            try:
                from app.services.behavior.intent_modifier import apply_intent_modifier

                intent_for_modifier = getattr(context, "action_intent", None)
                if intent_for_modifier is not None:
                    original_policy = pd_result.policy
                    pd_result = apply_intent_modifier(pd_result, intent_for_modifier)
                    context.policy_decision = pd_result
                    context.fallback_used["intent_modifier"] = False
                    if pd_result.policy != original_policy:
                        logger.info(
                            "pipeline.intent_modifier.applied",
                            original_policy=original_policy,
                            new_policy=pd_result.policy,
                            source=pd_result.policy_source,
                        )
            except Exception as e:
                context.fallback_used["intent_modifier"] = True
                logger.warning("pipeline.intent_modifier.error", error=str(e))

        # -- Step 2.2: Intervention Strength Calibration --
        ip_result: InterventionProfile | None = None
        if pd_result is not None:
            try:
                from app.services.behavior.intervention_dial import calibrate

                state = context.user_behavior_state if context else None
                emotion_out = emotion_result.output

                # Cold-start override: same as step 2.1
                dial_behavior_state = getattr(state, "current_state", None) if state else None
                orch_ctx_dial = context.orchestration_context if context else {}
                if (
                    dial_behavior_state is None
                    and orch_ctx_dial.get("cold_start")
                    and orch_ctx_dial.get("session_count", 0) <= 3
                ):
                    dial_behavior_state = "first_session"

                ip_result = calibrate(
                    policy=pd_result,
                    behavior_state=dial_behavior_state,
                    fatigue_level=getattr(state, "fatigue_level", 0.0) if state else 0.0,
                    emotion_intensity=(emotion_out.intensity or 5) / 10.0,
                    emotion_valence=emotion_out.valence or 0.0,
                    recommendation_required=context.recommendation_required if context else False,
                )
                if context is not None:
                    context.intervention_profile = ip_result
                    context.fallback_used["intervention_dial"] = False
            except Exception as e:
                if context is not None:
                    context.fallback_used["intervention_dial"] = True
                logger.warning("pipeline.intervention_dial.error", error=str(e))

        # ===================================================================
        # SILENT PATH: empathy_only → skip heavy pipeline, return presence anchor
        # ===================================================================
        if ip_result is not None and ip_result.should_skip("scenario"):
            logger.info("pipeline.silent_path.activated", policy=pd_result.policy if pd_result else "unknown")

            # Generate presence anchor motivation (rule-based, no LLM)
            presence_msg = _generate_presence_anchor(emotion_result.output, context)

            # Build minimal result
            pipeline_latency_ms = int((time.perf_counter() - pipeline_start) * 1000)
            result = PipelineResult(
                success=True,
                emotion_analysis=emotion_result.output,
                scenario=None,
                recommendation=None,
                motivation=MotivationMessageOutput(
                    message=presence_msg,
                    schema_version="v1",
                ),
                steps=steps,
                intervention_policy=pd_result.policy if pd_result else None,
                intervention_strength=pd_result.strength if pd_result else None,
                policy_reasoning=pd_result.reasoning if pd_result else None,
            )
            self._log_pipeline_result(result, pipeline_latency_ms, context)
            return result

        # ===================================================================
        # FULL PATH: Continue with existing pipeline (scenario → motivation)
        # ===================================================================

        # -- Step 2: Scenario Reasoning --
        try:
            scenario_result = await asyncio.wait_for(
                self._step_executor.execute_scenario_step(
                    emotion=emotion_result.output,
                    rule_engine=scenario_rule_engine,
                    context=context,
                ),
                timeout=self._step_timeout_s,
            )
        except asyncio.TimeoutError:
            logger.warning(
                "pipeline.step.timeout",
                step="scenario",
                timeout_s=self._step_timeout_s,
            )
            fallback_scenario = self._fallback_manager.get_scenario_fallback(
                emotion_result.output
            )
            scenario_result = StepResult(
                step_name="scenario",
                success=True,
                output=fallback_scenario,
                fallback_used=True,
                error=f"Step timed out after {self._step_timeout_s}s, using fallback",
            )
            if context is not None:
                context.fallback_used["scenario"] = True
        steps.append(scenario_result)

        if context is not None:
            context.scenario_result = scenario_result.output

        # -- Step 2.5: Constraint Gate (Phase 6A) --
        # 6B-Core: ENFORCE hard filtering (not audit-only)
        # Invalid candidates are eliminated, not just logged
        try:
            from datetime import datetime
            current_hour = datetime.now().hour
            self._constraint_gate = ConstraintGate(current_hour=current_hour)

            # Build candidates from space matching results (archetypes)
            # If space matching succeeded, use ranked archetypes as candidates
            # Otherwise fall back to registry activity types
            from app.spec.safety.constraint_gate import ActivityCandidate

            cognitive = context.cognitive_resolution if context else None
            space_result = context.space_matching if context else None

            if space_result and space_result.ranked_archetypes:
                # Use archetypes from space matching as candidates
                candidates = [
                    ActivityCandidate(
                        activity_type=arch.archetype_id,
                        name_zh=arch.archetype_name_zh,
                        name_en=arch.archetype_id,
                        cognitive_requirements={},
                        compatible_scenarios=[],
                    )
                    for arch in space_result.ranked_archetypes
                    if not arch.invariant_violated
                ]
            elif cognitive:
                # Fallback: use registry activity types
                activity_types_data = self._registry.get_activity_types()
                candidates = []
                if activity_types_data:
                    for at_id in activity_types_data:
                        rec_spec = self._registry._recommendation_rules
                        at_details = None
                        if hasattr(rec_spec, 'activity_types'):
                            for at in rec_spec.activity_types:
                                if hasattr(at, 'id') and at.id == at_id:
                                    at_details = at
                                    break

                        cr = {}
                        if at_details and hasattr(at_details, 'cognitive_requirements'):
                            cr = at_details.cognitive_requirements if isinstance(at_details.cognitive_requirements, dict) else {}

                        candidates.append(ActivityCandidate(
                            activity_type=at_id,
                            name_zh=at_id,
                            name_en=at_id,
                            cognitive_requirements=cr,
                            compatible_scenarios=[],
                        ))
            else:
                candidates = []

            if candidates and cognitive:
                constraint_result = self._constraint_gate.evaluate(
                    candidates=candidates,
                    cognitive=cognitive,
                    emotion=emotion_result.output,
                )

                # 6B-Core: Store FILTERED candidates (hard enforcement)
                if context is not None:
                    context.constraint_violations = [
                        {
                            "constraint_id": v.constraint_id,
                            "constraint_type": v.constraint_type,
                            "reason": v.reason,
                            "severity": v.severity,
                        }
                        for v in constraint_result.hard_violations + constraint_result.soft_violations
                    ]
                    # Store filtered candidates for downstream selection
                    context.scored_candidates = [
                        {
                            "activity_type": c.activity_type,
                            "name_zh": c.name_zh,
                        }
                        for c in constraint_result.filtered_candidates
                    ]

                logger.info(
                    "pipeline.constraint_gate.enforced",
                    input_count=len(candidates),
                    filtered_count=len(constraint_result.filtered_candidates),
                    eliminated_count=len(candidates) - len(constraint_result.filtered_candidates),
                    hard_violations=len(constraint_result.hard_violations),
                )
                if context is not None:
                    context.fallback_used["constraint_gate"] = False
        except Exception as e:
            if context is not None:
                context.fallback_used["constraint_gate"] = True
            logger.warning("pipeline.constraint_gate.error", error=str(e))

        # -- Step 2.7: Top-1 Archetype Selection (6B-Core: INV-02) --
        # Deterministic selection: pick highest-scoring archetype
        # This replaces LLM decision authority
        selected_archetype_id = None
        selected_archetype_name = None

        if context is not None and context.space_matching:
            ranked = context.space_matching.ranked_archetypes
            # Filter out invariant-violated archetypes
            valid_archetypes = [a for a in ranked if not a.invariant_violated]

            # Also filter against constraint-gate filtered candidates
            if context.scored_candidates:
                allowed_ids = {c["activity_type"] for c in context.scored_candidates}
                valid_archetypes = [a for a in valid_archetypes if a.archetype_id in allowed_ids]

            if valid_archetypes:
                # -- Section 5: Spatial intent boost (+0.1 level) --
                # Intent is an additional signal, NOT a replacement.
                # Resolved before selection, boost applied to matching archetypes.
                try:
                    from app.services.spatial_intent_service import SpatialIntentService
                    intent_service = SpatialIntentService()
                    spatial_intent = await intent_service.resolve(
                        getattr(context, "user_input", "")
                    )
                    if spatial_intent.confidence >= 0.6 and spatial_intent.primary_intent != "unknown":
                        INTENT_BOOST = 10  # Small boost (~0.1 proportional)
                        intent_tags = set(spatial_intent.atmosphere_tags)
                        intent_need = spatial_intent.spatial_need
                        for a in valid_archetypes:
                            archetype_tags = set(a.tags) if a.tags else set()
                            # Match if intent spatial_need is in archetype tags,
                            # or any atmosphere tag overlaps
                            if (intent_need in archetype_tags
                                    or intent_tags & archetype_tags):
                                a.total_score += INTENT_BOOST
                                logger.info(
                                    "pipeline.intent.boost",
                                    archetype=a.archetype_id,
                                    intent=spatial_intent.primary_intent,
                                    boost=INTENT_BOOST,
                                )
                        # Re-sort after boost
                        valid_archetypes.sort(
                            key=lambda a: a.total_score, reverse=True
                        )
                        # Store intent in context for traceability
                        if context is not None:
                            context.behavioral_context["spatial_intent"] = {
                                "intent": spatial_intent.primary_intent,
                                "need": spatial_intent.spatial_need,
                                "confidence": spatial_intent.confidence,
                            }
                except Exception as intent_err:
                    logger.warning("pipeline.intent.failed", error=str(intent_err))

                # Select top-1 (highest score, possibly boosted)
                selected = valid_archetypes[0]
                selected_archetype_id = selected.archetype_id
                selected_archetype_name = selected.archetype_name_zh

                # Store selection in context
                context.selected_candidates = [selected_archetype_id]
                context.selected_archetype_name = selected_archetype_name

                logger.info(
                    "pipeline.archetype.selected",
                    archetype_id=selected_archetype_id,
                    archetype_name=selected_archetype_name,
                    score=selected.total_score,
                    valid_count=len(valid_archetypes),
                )
            else:
                logger.warning("pipeline.archetype.no_valid_candidates")
                if context is not None:
                    context.errors.append("Warning: no valid archetypes after constraint filtering")
        else:
            logger.warning("pipeline.archetype.no_space_matching_result")

        # -- Step 2.8: Build selection trace (Phase 6C: Explainability) --
        # Pure read: builds trace from existing context state. No decision logic.
        if context is not None:
            context.selection_trace = ArchetypeExplainabilityBuilder.build(context)
            if context.selection_trace:
                logger.info(
                    "pipeline.selection_trace.built",
                    top_choice=context.selection_trace.top_choice_id,
                    score_margin=context.selection_trace.score_margin,
                    eliminated_count=context.selection_trace.total_archetypes_eliminated,
                )

        # -- Step 2.9: Scoring Rerank (Phase A: late-bound scoring factory) --
        # scoring_service is a callable factory: (db, context) -> ScoringService | None
        # Called here where emotion_analysis and scenario_result are available.
        if scoring_service is not None and context is not None:
            try:
                resolved_scoring = scoring_service
                if callable(scoring_service):
                    resolved_scoring = await scoring_service(db, context)
                if resolved_scoring is not None:
                    candidates_for_scoring = (
                        [
                            {
                                "archetype_id": a.archetype_id,
                                "archetype_name_zh": a.archetype_name_zh,
                                "total_score": a.total_score,
                                "tags": a.tags,
                            }
                            for a in context.space_matching.ranked_archetypes
                        ]
                        if context.space_matching
                        else context.scored_candidates
                    )
                    if candidates_for_scoring:
                        scored = resolved_scoring.score_candidates(
                            candidates=candidates_for_scoring,
                            context=context,
                            intervention_profile=context.intervention_profile,
                        )
                        if scored:
                            context.rerank_applied = True
                            context.rerank_scores = {
                                c.archetype_id: c.components for c in scored
                            }
                            # Re-select top candidate from reranked list
                            top = scored[0]
                            context.selected_candidates = [top.archetype_id]
                            context.selected_archetype_name = top.archetype_name
                            selected_archetype_id = top.archetype_id
                            selected_archetype_name = top.archetype_name
                            context.fallback_used["scoring"] = False
                            logger.info(
                                "pipeline.scoring.rerank",
                                top_archetype=top.archetype_id,
                                top_score=top.total_score,
                                candidates_scored=len(scored),
                            )
                        else:
                            context.fallback_used["scoring"] = True
                    else:
                        context.fallback_used["scoring"] = True
                else:
                    context.fallback_used["scoring"] = True
            except Exception as e:
                context.fallback_used["scoring"] = True
                logger.warning("pipeline.scoring.error", error=str(e))
                # Scoring failure is non-fatal — continue with original selection
        elif context is not None:
            context.fallback_used["scoring"] = True

        # -- Step 2.95: POI Retrieval (reality grounding) --
        # Retrieve real-world POI candidates for the selected archetype
        poi_candidates = []
        if selected_archetype_id and db is not None:
            try:
                from app.services.poi_retrieval_service import POIRetrievalService
                from app.services.poi_client import AmapClient
                poi_service = POIRetrievalService(db, amap_client=AmapClient())
                # Prefer user location from PipelineContext (D7: request-scoped)
                city = getattr(context, "user_city", None) or "上海"
                user_lat = getattr(context, "user_lat", None)
                user_lng = getattr(context, "user_lng", None)
                # Fall back to orchestration context city if PipelineContext has none
                if not getattr(context, "user_city", None):
                    orch = getattr(context, "orchestration_context", {}) or {}
                    city = orch.get("city", "上海")
                if not getattr(context, "user_city", None) and user_lat is not None and user_lng is not None:
                    try:
                        from app.core.city_registry import get_city_registry
                        registry = get_city_registry()
                        if registry:
                            city = registry.get_nearest(user_lat, user_lng).name
                    except Exception as city_err:
                        logger.warning("pipeline.poi.city_inference_failed", error=str(city_err))
                poi_candidates = await poi_service.retrieve(
                    archetype_id=selected_archetype_id,
                    city=city,
                    lat=user_lat,
                    lng=user_lng,
                    limit=3,
                )
                logger.info(
                    "pipeline.poi.retrieved",
                    count=len(poi_candidates),
                    archetype=selected_archetype_id,
                )
            except Exception as e:
                logger.warning("pipeline.poi.retrieval_failed", error=str(e))

        # -- Step 3: Expression Generation (6B-Core: LLM = narrator only) --
        # 6B-Core: LLM receives selected archetype + constraints
        # LLM does NOT choose alternatives - it describes the selected archetype
        try:
            rec_result = await asyncio.wait_for(
                self._step_executor.execute_recommendation_step(
                    emotion=emotion_result.output,
                    scenario=scenario_result.output,
                    llm_call=self._wrap_expression_llm(
                        recommendation_llm_call,
                        selected_archetype_id,
                        selected_archetype_name,
                        emotion_result.output,
                        context,
                        poi_candidates=poi_candidates,
                    ),
                    context=context,
                    poi_candidates=poi_candidates,
                ),
                timeout=self._step_timeout_s,
            )
        except asyncio.TimeoutError:
            logger.warning(
                "pipeline.step.timeout",
                step="recommendation",
                timeout_s=self._step_timeout_s,
            )
            fallback_rec = self._fallback_manager.get_recommendation_fallback(
                emotion_result.output,
                poi_candidates=poi_candidates or None,
                city=(getattr(context, "user_city", None) if context else None) or "上海",
            )
            rec_result = StepResult(
                step_name="recommendation",
                success=True,
                output=fallback_rec,
                fallback_used=True,
                error=f"Step timed out after {self._step_timeout_s}s, using fallback",
            )
            if context is not None:
                context.fallback_used["recommendation"] = True
        steps.append(rec_result)

        # -- Step 3.25: POI Validation (reality grounding enforcement) --
        # Validate that place_name in LLM output uses real POI data, not abstract words
        if rec_result.success and rec_result.output and poi_candidates:
            from app.core.poi_categories import PLACE_NAME_BLOCKLIST
            poi_names = {c.name for c in poi_candidates}
            # Build lookup: name -> POICandidate for coordinate enrichment
            poi_by_name = {c.name: c for c in poi_candidates}
            for item in rec_result.output.items:
                place_name = getattr(item, "place_name", None) or item.location_name
                # Check if place_name is abstract or hallucinated
                is_abstract = any(blocked in (place_name or "") for blocked in PLACE_NAME_BLOCKLIST)
                is_hallucinated = place_name and place_name not in poi_names and len(poi_candidates) > 0
                if is_abstract or is_hallucinated:
                    # Replace with top-ranked POI candidate
                    replacement = poi_candidates[0]
                    item.place_name = replacement.name
                    item.location_name = replacement.name
                    item.place_area = replacement.district or replacement.city
                    if replacement.atmosphere_summary:
                        item.description = replacement.atmosphere_summary
                    if not item.map_search_query:
                        item.map_search_query = f"{replacement.name} {replacement.city}"
                    logger.info(
                        "pipeline.poi.corrected",
                        original=place_name,
                        replaced_with=replacement.name,
                        reason="abstract" if is_abstract else "hallucinated",
                    )
                    place_name = replacement.name

                # Always enrich with coordinate and address data from the matching POI candidate
                matched_poi = poi_by_name.get(place_name)
                if matched_poi:
                    item.latitude = matched_poi.latitude
                    item.longitude = matched_poi.longitude
                    item.distance_km = matched_poi.distance_km
                    item.place_id = matched_poi.place_id
                    item.place_address = item.place_address or matched_poi.address
                    item.atmosphere_description = item.atmosphere_description or matched_poi.atmosphere_summary
                elif poi_candidates:
                    # Fallback: use top-ranked candidate's coordinates
                    item.latitude = poi_candidates[0].latitude
                    item.longitude = poi_candidates[0].longitude
                    item.distance_km = poi_candidates[0].distance_km
                    item.place_id = poi_candidates[0].place_id
                    item.place_address = item.place_address or poi_candidates[0].address
                    item.atmosphere_description = item.atmosphere_description or poi_candidates[0].atmosphere_summary

        if context is not None:
            context.recommendations = rec_result.output

        # -- Step 3.5: Post-Pipeline Safety Audit --
        try:
            from datetime import datetime
            current_hour = datetime.now().hour
            rec_items = [
                {
                    "title": item.title,
                    "description": item.description,
                    "reason": item.reason,
                    "location_name": item.location_name,
                    "activity_type": item.activity_type,
                    "estimated_time": item.estimated_time,
                    "motivation_message": item.motivation_message,
                }
                for item in rec_result.output.items
            ]
            audit_result = self._post_pipeline_audit.audit(
                recommendation_items=rec_items,
                cognitive=context.cognitive_resolution if context else None,
                current_hour=current_hour,
                intensity=emotion_result.output.intensity,
            )
            if context is not None:
                context.post_audit_violations = [
                    {
                        "rule_id": v.rule_id,
                        "field": v.field,
                        "severity": v.severity,
                        "description": v.rule_description,
                    }
                    for v in audit_result.violations
                ]
            if not audit_result.passed:
                logger.warning(
                    "pipeline.post_audit.failed",
                    violations=len(audit_result.violations),
                )
                # Use fallback recommendation when audit fails
                rec_result = StepResult(
                    step_name="recommendation",
                    success=True,
                    output=self._fallback_manager.get_recommendation_fallback(
                        emotion_result.output,
                        poi_candidates=poi_candidates or None,
                        city=(getattr(context, "user_city", None) if context else None) or "上海",
                    ),
                    fallback_used=True,
                )
                if context is not None:
                    context.recommendations = rec_result.output
                    context.fallback_used["recommendation"] = True
        except Exception as e:
            logger.warning("pipeline.post_audit.error", error=str(e))
            # Audit failure is non-fatal — continue with original recommendation

        # -- Step 4: Motivation Message --
        try:
            mot_result = await asyncio.wait_for(
                self._step_executor.execute_motivation_step(
                    emotion=emotion_result.output,
                    scenario=scenario_result.output,
                    recommendations=rec_result.output,
                    llm_call=self._wrap_motivation_llm(
                        motivation_llm_call,
                        emotion_result.output,
                        scenario_result.output,
                        rec_result.output,
                        context,
                    ),
                    context=context,
                ),
                timeout=self._step_timeout_s,
            )
        except asyncio.TimeoutError:
            logger.warning(
                "pipeline.step.timeout",
                step="motivation",
                timeout_s=self._step_timeout_s,
            )
            fallback_mot = self._fallback_manager.get_motivation_fallback(
                emotion_result.output
            )
            mot_result = StepResult(
                step_name="motivation",
                success=True,
                output=fallback_mot,
                fallback_used=True,
                error=f"Step timed out after {self._step_timeout_s}s, using fallback",
            )
            if context is not None:
                context.fallback_used["motivation"] = True
        steps.append(mot_result)

        if context is not None:
            context.motivation_message = mot_result.output

        pipeline_latency_ms = int((time.perf_counter() - pipeline_start) * 1000)
        result = PipelineResult(
            success=True,
            emotion_analysis=emotion_result.output,
            scenario=scenario_result.output,
            recommendation=rec_result.output,
            motivation=mot_result.output,
            steps=steps,
            # 6C: Selection trace from context
            selection_trace=context.selection_trace if context else None,
            # Behavior Control Layer v1
            intervention_policy=pd_result.policy if pd_result else None,
            intervention_strength=pd_result.strength if pd_result else None,
            policy_reasoning=pd_result.reasoning if pd_result else None,
        )
        self._log_pipeline_result(result, pipeline_latency_ms, context)
        return result

    # -- LLM Wrappers (bridge compiled prompts to async LLM calls) ---

    def _wrap_emotion_llm(
        self,
        llm_call: Callable[[str], Awaitable[str]] | None,
        user_text: str,
        context: PipelineContext | None = None,
    ) -> Callable[[], Awaitable[str]] | None:
        """Wrap emotion LLM call with compiled prompt rendering."""
        if llm_call is None:
            return None
        prompt_obj = self._compiled_prompts["emotion_analysis"]
        rendered = PromptCompiler.render(prompt_obj, user_input=user_text)

        # Record compiled prompt for traceability
        if context is not None:
            context.compiled_prompts["emotion_analysis"] = rendered

        async def call() -> str:
            return await llm_call(rendered)

        return call

    async def _wrap_recommendation_llm(
        self,
        llm_call: Callable[[str], Awaitable[str]] | None,
        emotion: EmotionAnalysisOutput,
        scenario: ScenarioOutput,
        context: PipelineContext | None = None,
    ) -> Callable[[], Awaitable[str]] | None:
        """Wrap recommendation LLM call with compiled prompt rendering."""
        if llm_call is None:
            return None
        prompt_obj = self._compiled_prompts["recommendation_generation"]

        # Load user preferences for personalized recommendations
        user_preferences_section = ""
        if context and context.user_id:
            try:
                from sqlalchemy import select as sa_select
                from app.models.preferences.preference_signal import PreferenceSignal

                db = getattr(context, "db", None)
                if db:
                    result = await db.execute(
                        sa_select(PreferenceSignal)
                        .where(
                            PreferenceSignal.user_id == context.user_id,
                            PreferenceSignal.confidence >= 0.1,
                        )
                        .order_by(PreferenceSignal.confidence.desc())
                        .limit(3)
                    )
                    signals = result.scalars().all()
                    if signals:
                        pref_lines = []
                        key_map = {
                            "quiet_space_preference": "安静空间",
                            "outdoor_affinity": "户外活动",
                            "exploration_tendency": "探索新地方",
                            "cultural_curiosity": "文化体验",
                            "social_openness": "社交场所",
                            "indoor_affinity": "室内空间",
                            "active_lifestyle": "运动健身",
                        }
                        for s in signals:
                            label = key_map.get(s.signal_key, s.signal_key)
                            pref_lines.append(f"- {label} (偏好度: {s.confidence:.0%})")
                        user_preferences_section = (
                            "## 用户历史偏好（仅供参考，在推荐理由中自然地体现，"
                            '不要直接说"系统分析了你的行为"）\n\n'
                            + "\n".join(pref_lines)
                        )
            except Exception:
                pass  # Graceful fallback — no preferences injected

        rendered = PromptCompiler.render(
            prompt_obj,
            emotion_analysis=json.dumps(
                emotion.model_dump(), ensure_ascii=False, indent=2
            ),
            scenario=json.dumps(
                scenario.model_dump(), ensure_ascii=False, indent=2
            ),
            has_place_data="true" if getattr(context, "selected_candidates", None) else "false",
            user_preferences=user_preferences_section,
        )

        if context is not None:
            context.compiled_prompts["recommendation"] = rendered

        async def call() -> str:
            return await llm_call(rendered)

        return call

    def _wrap_expression_llm(
        self,
        llm_call: Callable[[str], Awaitable[str]] | None,
        archetype_id: str | None,
        archetype_name: str | None,
        emotion: EmotionAnalysisOutput,
        context: PipelineContext | None = None,
        poi_candidates: list | None = None,
    ) -> Callable[[], Awaitable[str]] | None:
        """Wrap expression LLM call for 6B-Core deterministic selection.

        6B-Core: LLM receives selected archetype + constraints
        LLM does NOT choose alternatives - it describes the selected archetype.

        Args:
            llm_call: Async callable that takes prompt string, returns JSON string
            archetype_id: Selected archetype ID (e.g., "quiet_cafe")
            archetype_name: Selected archetype name in Chinese
            emotion: Emotion analysis output
            context: Pipeline context for trace recording
            poi_candidates: Real POI candidates from POIRetrievalService

        Returns:
            Async callable that returns JSON string
        """
        if llm_call is None:
            return None

        # Use expression_generation prompt (new 6B-Core prompt)
        if "expression_generation" in self._compiled_prompts:
            prompt_obj = self._compiled_prompts["expression_generation"]
        else:
            # Fallback to recommendation_generation if new prompt not available
            prompt_obj = self._compiled_prompts["recommendation_generation"]

        # Build archetype context for the prompt
        archetype_context = json.dumps({
            "archetype_id": archetype_id or "quiet_cafe",
            "archetype_name_zh": archetype_name or "安静咖啡馆",
            "instruction": "Describe this specific action. DO NOT choose alternatives.",
        }, ensure_ascii=False, indent=2)

        # Build POI context for reality grounding — Top-3 recommendation
        if poi_candidates:
            poi_data = []
            for c in poi_candidates[:3]:
                poi_data.append({
                    "name": c.name,
                    "address": c.address or "",
                    "district": c.district or "",
                    "atmosphere": c.atmosphere_summary or "",
                    "atmosphere_tags": list(c.atmosphere_attrs.keys()) if c.atmosphere_attrs else [],
                })
            poi_context_str = (
                "## 真实地点数据（必须使用以下地点名称）\n"
                + json.dumps(poi_data, ensure_ascii=False, indent=2)
                + "\n\n请为以上每个地点各生成一个推荐方案，共 "
                + str(len(poi_data))
                + " 个推荐。每个推荐的 place_name 必须使用对应的地点名称。"
                + "按匹配度从高到低排序。"
            )
        else:
            poi_context_str = "## 真实地点数据\n暂无具体地点数据，请基于行动方案描述一个通用但真实可行的场景。"

        # Render prompt with POI context if the template supports it
        try:
            rendered = PromptCompiler.render(
                prompt_obj,
                emotion_analysis=json.dumps(
                    emotion.model_dump(), ensure_ascii=False, indent=2
                ),
                archetype=archetype_context,
                poi_context=poi_context_str,
            )
        except (KeyError, TypeError):
            # Fallback: render without poi_context if template doesn't have it
            rendered = PromptCompiler.render(
                prompt_obj,
                emotion_analysis=json.dumps(
                    emotion.model_dump(), ensure_ascii=False, indent=2
                ),
                archetype=archetype_context,
            )

        if context is not None:
            context.compiled_prompts["expression"] = rendered

        async def call() -> str:
            return await llm_call(rendered)

        return call

    def _wrap_motivation_llm(
        self,
        llm_call: Callable[[str], Awaitable[str]] | None,
        emotion: EmotionAnalysisOutput,
        scenario: ScenarioOutput,
        recs: RecommendationOutput,
        context: PipelineContext | None = None,
    ) -> Callable[[], Awaitable[str]] | None:
        """Wrap motivation LLM call with compiled prompt rendering.

        Phase A: Injects behavioral context from cross-session state.
        Behavior Control Layer v1: Injects policy context for policy-conditioned motivation.
        """
        if llm_call is None:
            return None
        prompt_obj = self._compiled_prompts["motivation_message"]

        # Phase A: Format behavioral context for prompt injection
        from app.services.behavior.state_loader import (
            format_behavioral_context_for_prompt,
            format_policy_context,
        )
        behavioral_ctx = ""
        if context is not None and context.behavioral_context:
            # Continuity Injection: pass memory_snippet as string parameter
            memory_snippet = getattr(context, "_memory_snippet", "")

            # Behavior Control Layer v1: build policy context string
            policy_ctx_str = ""
            if context.policy_decision is not None and context.intervention_profile is not None:
                pd = context.policy_decision
                ip = context.intervention_profile
                policy_ctx_str = format_policy_context(
                    policy=pd.policy,
                    strength=pd.strength,
                    motivation_style=ip.motivation_style,
                    empathy_weight=ip.empathy_weight,
                    action_weight=ip.action_weight,
                )

            # P3.1: Use ContextCompiler for budget-enforced prompt context
            try:
                from app.services.runtime.context_compiler import compile_context
                compiled = compile_context(
                    context.behavioral_context,
                    memory_snippet=memory_snippet,
                    policy_context=policy_ctx_str,
                )
                behavioral_ctx = compiled.text
            except Exception:
                # Fallback to legacy formatter
                from app.services.behavior.state_loader import (
                    format_behavioral_context_for_prompt,
                )
                behavioral_ctx = format_behavioral_context_for_prompt(
                    context.behavioral_context,
                    memory_snippet=memory_snippet,
                    policy_context=policy_ctx_str,
                )

        rendered = PromptCompiler.render(
            prompt_obj,
            emotion_analysis=json.dumps(
                emotion.model_dump(), ensure_ascii=False, indent=2
            ),
            scenario=json.dumps(
                scenario.model_dump(), ensure_ascii=False, indent=2
            ),
            recommendations=json.dumps(
                recs.model_dump(), ensure_ascii=False, indent=2
            ),
            behavioral_context=behavioral_ctx,
        )

        if context is not None:
            context.compiled_prompts["motivation"] = rendered

        async def call() -> str:
            return await llm_call(rendered)

        return call
