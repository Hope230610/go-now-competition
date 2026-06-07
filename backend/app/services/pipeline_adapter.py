"""Pipeline Adapter — bridges SpecBoundAIPipeline to execution engines and persistence.

This module is the sole integration point between:
  - Spec layer (SpecBoundAIPipeline)
  - AI execution layer (GeminiClient)
  - Persistence layer (DB models + repositories)
  - API response layer (AnalyzeResponse)

No other module should import both spec types and DB models.

Constructs PipelineContext for unified state management and traceability.
Records real trace data (compiled prompts, raw outputs, latencies) instead
of empty placeholders.
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from typing import Awaitable, Callable

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.client import GeminiClient
from app.ai.consensus import load_consensus_providers
from app.ai.consensus_aggregator import ConsensusAggregator
from app.ai.multi_client import MultiModelClient
from app.ai.trace import record_trace
from app.core.config import get_settings
from app.models import (
    EmotionAnalysis,
    EmotionSession,
    ExplainabilityRecord,
    InteractionLog,
    MotivationMessage,
    Recommendation,
    RecommendationItem,
    Scenario,
)
from app.repositories.recommendation import RecommendationRepository
from app.schemas.session import (
    AnalyzeResponse,
    DecisionIntegrityResponse,
    EmotionAnalysisResponse,
    ExplainabilityResponse,
    RecommendationContextSnapshot,
    RecommendationItemResponse,
    ScenarioResponse,
)
from app.spec.compiler.schema_compiler import (
    EmotionAnalysisOutput,
    MotivationMessageOutput,
    RecommendationItemOutput,
    RecommendationOutput,
    ScenarioOutput,
)
from app.spec.contracts import (
    EmotionAnalysisContract,
    PipelineResultContract,
    RecommendationItemContract,
)
from app.spec.core.registry import get_spec_registry
from app.spec.runtime.ai_pipeline import PipelineResult, SpecBoundAIPipeline
from app.spec.runtime.context import PipelineContext
from app.services.explainability_assembler import ExplainabilityAssembler
from app.services.outcome_trigger_service import OutcomeTriggerService
logger = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# Late-bound scoring factory (Phase A: Runtime Causality)
# ---------------------------------------------------------------------------

async def _create_scoring_service(
    db: AsyncSession,
    context: PipelineContext,
):
    """Create ScoringService with real emotion/scenario parameters.

    Called at pipeline step 2.9 (scoring rerank) — after emotion analysis
    and scenario resolution are complete. Now also passes InterventionProfile
    and place_type_success for policy-aware scoring (Behavior Control Layer v1).
    P2: Enriches with feedback-derived success rates via FeedbackAggregator.
    P3.1: Enriches with FreshnessAdjustment for anti-repetition.
    P3.2: Returns AdaptiveScoringService when preference signals are available.
    """
    from app.services.scoring_service import ScoringService, AdaptiveScoringService
    from app.services.behavior_statistics import get_success_rate

    try:
        success_rate = await get_success_rate(
            db,
            primary_emotion=context.emotion_analysis.primary_emotion,
            scenario_type=context.scenario_result.scenario_type,
        )

        # Extract place_type_success from behavioral context (stored in trajectory)
        place_type_success = context.behavioral_context.get("place_type_success", {})

        # P2: Enrich with feedback-derived success rates
        try:
            from app.services.feedback_aggregator import compute_success_rates
            feedback_rates = await compute_success_rates(db, context.user_id)
            if feedback_rates.get("place_type_success"):
                place_type_success = feedback_rates["place_type_success"]
            # Use feedback success_rate as fallback when behavior_statistics has no data
            if success_rate == 0.0 and feedback_rates.get("success_rate", 0.0) > 0.0:
                success_rate = feedback_rates["success_rate"]
        except Exception as fb_err:
            logger.warning("pipeline.feedback_enrichment.failed", error=str(fb_err))

        # P3.1: Compute FreshnessAdjustment for anti-repetition
        freshness_adjustment = None
        try:
            from app.services.runtime.freshness import compute_freshness_adjustment
            freshness_adjustment = await compute_freshness_adjustment(db, context.user_id)
            context.freshness_adjustment = freshness_adjustment
        except Exception as fr_err:
            logger.warning("pipeline.freshness_adjustment.failed", error=str(fr_err))

        base_scoring = ScoringService(
            success_rate=success_rate,
            place_type_success=place_type_success,
            freshness_adjustment=freshness_adjustment,
        )

        # P3-C: Check if adaptive learning is paused for this user
        try:
            from app.repositories.governance_repository import GovernanceRepository
            gov_repo = GovernanceRepository(db)
            gov_states = await gov_repo.get_all_learning_states(context.user_id)
            if any(not s.adaptive_enabled for s in gov_states):
                logger.info(
                    "pipeline.adaptive_scoring.paused_by_governance",
                    user_id=context.user_id,
                )
                return base_scoring
        except Exception as gov_err:
            logger.warning("pipeline.governance_check.failed", error=str(gov_err))

        # P3.2: Upgrade to AdaptiveScoringService when preference data available
        # P3.3: Also uses orchestration_context as fallback source
        try:
            from app.services.preferences.extraction_service import PreferenceExtractionService
            pref_service = PreferenceExtractionService(db)
            profile = await pref_service.get_profile(context.user_id)
            if profile.signals:
                behavior_state = None
                momentum = 0.0
                if context.user_behavior_state is not None:
                    behavior_state = getattr(context.user_behavior_state, "current_state", None)
                    momentum = getattr(context.user_behavior_state, "momentum", 0.0)
                return AdaptiveScoringService(
                    base_scoring=base_scoring,
                    preference_profile=profile,
                    behavioral_state=behavior_state,
                    momentum=momentum,
                    capabilities=context.capability_permissions,
                )
        except Exception as pref_err:
            logger.warning("pipeline.adaptive_scoring.fallback", error=str(pref_err))

        # P3.3: Fallback — use orchestration_context for behavioral state
        try:
            orch_ctx = getattr(context, "orchestration_context", {})
            if orch_ctx and orch_ctx.get("preference_profile", {}).get("signals"):
                behavior_state = orch_ctx.get("runtime_state", None)
                return AdaptiveScoringService(
                    base_scoring=base_scoring,
                    preference_profile=None,
                    behavioral_state=behavior_state,
                    momentum=0.0,
                    capabilities=context.capability_permissions,
                )
        except Exception as orch_err:
            logger.warning("pipeline.adaptive_scoring.orchestration_fallback", error=str(orch_err))

        return base_scoring
    except Exception as e:
        logger.warning("pipeline.scoring_service.create_failed", error=str(e))
        return None


def build_decision_integrity(context: PipelineContext) -> DecisionIntegrityResponse:
    """Build DecisionIntegrityResponse from PipelineContext tracking data.

    Pure function — reads fallback_used, rerank_applied, and errors
    to compute integrity status, degraded steps, and per-step decision source.
    """
    fallback_used = context.fallback_used or {}

    degraded_steps = [step for step, used in fallback_used.items() if used]
    fallback_count = len(degraded_steps)
    total_steps = len(fallback_used)

    if total_steps == 0:
        status = "healthy"
    elif fallback_count == total_steps:
        status = "full_degraded"
    elif fallback_count > 0:
        status = "partial_degraded"
    else:
        status = "healthy"

    decision_source: dict[str, str] = {}
    for step, used in fallback_used.items():
        if step == "scoring":
            if not used:
                decision_source[step] = "llm"
            elif context.rerank_applied:
                decision_source[step] = "rule"
            else:
                decision_source[step] = "none"
        elif used:
            decision_source[step] = "rule"
        else:
            decision_source[step] = "llm"

    return DecisionIntegrityResponse(
        status=status,
        degraded_steps=degraded_steps,
        fallback_count=fallback_count,
        decision_source=decision_source,
    )


class PipelineAdapter:
    """Bridges SpecBoundAIPipeline to GeminiClient and DB persistence."""

    def __init__(self, pipeline: SpecBoundAIPipeline | None = None) -> None:
        self._pipeline = pipeline or SpecBoundAIPipeline()
        self._gemini = GeminiClient()
        # Multi-model consensus infrastructure
        self._consensus_aggregator = ConsensusAggregator()
        self._multi_client = MultiModelClient()
        self._consensus_available = self._multi_client.available

    # -- Public entry point ---------------------------------------------------

    async def execute(
        self,
        db: AsyncSession,
        *,
        user_id: int,
        text: str,
        user_lat: float | None = None,
        user_lng: float | None = None,
        user_city: str | None = None,
        session_id: int,
        session_public_id: str,
        trace_id: str,
        request_id: str = "",
        emotion_session: EmotionSession | None = None,
    ) -> tuple[PipelineResult, AnalyzeResponse, PipelineContext]:
        """Execute the full spec-bound pipeline and persist results.

        Constructs a PipelineContext to unify state and traceability,
        passes it through the pipeline, then persists and builds the response.

        Returns (PipelineResult, AnalyzeResponse) tuple.
        PipelineResult carries raw spec outputs for audit.
        AnalyzeResponse is ready for API consumption.
        """
        context = PipelineContext(
            session_id=session_id,
            request_id=request_id,
            trace_id=trace_id,
            user_input=text,
            user_id=user_id,
            user_lat=user_lat,
            user_lng=user_lng,
            user_city=user_city,
            spec_version="v1",
            runtime_version="0.2.0",
            prompt_version="v1",
        )

        # Per-request state (NOT stored on self — avoids race conditions)
        session_budget = get_settings().SESSION_BUDGET

        # Phase A: Late-bound scoring factory (created after emotion/scenario analysis)
        scoring_factory = _create_scoring_service

        # Phase A: Load cross-session behavioral state
        try:
            from app.repositories.behavior_state import BehaviorStateRepository
            from app.services.behavior.state_loader import load_behavioral_context, build_trajectory_summary

            state_repo = BehaviorStateRepository(db)
            behavior_state = await state_repo.get_by_user_id(user_id)
            context.user_behavior_state = behavior_state
            context.behavioral_context = load_behavioral_context(behavior_state)
            context.trajectory_summary = build_trajectory_summary(behavior_state)
            context.fallback_used["behavioral_state"] = False
        except Exception as e:
            context.fallback_used["behavioral_state"] = True
            logger.warning("pipeline.behavioral_state.load_failed", error=str(e))

        # P3-C: Governance enforcement gate — load persisted capabilities
        try:
            from app.services.governance.capability_gate import GovernanceCapabilityGate
            gate = GovernanceCapabilityGate(db)
            capabilities, runtime_state, gate_ms = await gate.load_capabilities(user_id)
            context.capability_permissions = capabilities
            context.runtime_state = runtime_state
            context.governance_gate_load_ms = gate_ms
        except Exception as e:
            # Fail-closed: all capabilities False
            from app.schemas.governance import CapabilityPermissions, RuntimeState
            context.capability_permissions = CapabilityPermissions(
                LEARN=False, WRITE_POLICY=False, PERSONALIZE=False,
                EXPERIMENT=False, MEMORY_MUTATION=False,
                reason=f"gate_exception:{type(e).__name__}",
            )
            context.runtime_state = RuntimeState.FREEZE.value
            context.governance_gate_load_ms = 0.0
            logger.error("pipeline.governance_gate.exception", error=str(e))

        # P3.3: Pre-pipeline orchestration context (synchronous, <50ms budget)
        try:
            from app.services.orchestration.pre_pipeline import PrePipelineLoader
            loader = PrePipelineLoader()
            behavioral_ctx = await loader.load(db, user_id, session_id)
            context.orchestration_context = behavioral_ctx.to_dict()
            logger.debug(
                "pipeline.orchestration_context.loaded",
                user_id=user_id,
                cold_start=behavioral_ctx.cold_start,
                latency_ms=round(behavioral_ctx.load_latency_ms, 1),
            )
        except Exception as e:
            context.orchestration_context = {}
            logger.warning("pipeline.orchestration_context.load_failed", error=str(e))

        # Experiment: resolve variant for this session (v1 runtime)
        experiment_context = None
        experiment_definition_id = None
        try:
            from app.services.experiment.experiment_runtime import ExperimentRuntimeService
            from app.models.experiment.experiment_definition import ExperimentDefinition
            from sqlalchemy import select as sa_select

            exp_service = ExperimentRuntimeService(db)
            experiment_context = await exp_service.resolve_for_session(user_id, session_id)
            # Persist experiment context on session for audit trail
            if experiment_context and emotion_session:
                emotion_session.experiment_context = experiment_context
                # Store definition ID for exposure record creation
                exp_id = experiment_context.get("experiment_id")
                if exp_id:
                    defn_result = await db.execute(
                        sa_select(ExperimentDefinition.id).where(
                            ExperimentDefinition.experiment_id == exp_id
                        )
                    )
                    defn_row = defn_result.scalar_one_or_none()
                    if defn_row:
                        experiment_definition_id = defn_row
        except Exception as e:
            logger.warning("pipeline.experiment.resolve_failed", error=str(e))

        # Store experiment context for pipeline access (Behavior Control Layer v1)
        # Passed as parameter to _persist_results — NOT stored on self
        experiment_context_local = experiment_context

        # Continuity Injection: Memory recall for motivation prompt
        memory_snippet = ""
        memory_injected = False
        try:
            from app.services.behavior.state_loader import (
                build_memory_context,
                is_recallable_outing,
            )
            from app.repositories.recommendation import RecommendationRepository

            rec_repo = RecommendationRepository(db)
            last_outing = await rec_repo.get_last_successful_outing(user_id)
            recall_found = last_outing is not None
            memory_injected = False
            outings_eligible = 1 if recall_found else 0

            if recall_found and is_recallable_outing(last_outing):
                # Get emotion analysis from the outing's session
                outing_emotion = None
                if (
                    last_outing.session
                    and hasattr(last_outing.session, "emotion_analysis")
                    and last_outing.session.emotion_analysis
                ):
                    outing_emotion = last_outing.session.emotion_analysis
                if outing_emotion is not None:
                    memory_snippet = build_memory_context(
                        last_outing, outing_emotion
                    ) or ""
                    memory_injected = bool(memory_snippet)

            logger.info(
                "pipeline.memory_recall",
                user_id=user_id,
                recall_found=recall_found,
                memory_injected=memory_injected,
                outings_eligible=outings_eligible,
            )
        except Exception as e:
            logger.warning("pipeline.memory_recall.error", error=str(e))
            memory_snippet = ""

        # Experiment gating: suppress memory for Control variant
        memory_injected_final = memory_injected
        if experiment_context and not experiment_context.get("memory_injected", True):
            if memory_snippet:
                logger.info(
                    "experiment.memory_suppressed",
                    user_id=user_id,
                    variant=experiment_context["variant"],
                )
                memory_snippet = ""
                memory_injected_final = False

        # Store memory_snippet for formatter (string, NOT dict key)
        context._memory_snippet = memory_snippet

        # Exposure record creation (Behavioral Experiment Runtime v1)
        # Created BEFORE pipeline execution, persists even on failure
        exposure_record = None
        if (
            get_settings().EXPERIMENT_ATTRIBUTION_ENABLED
            and experiment_context
            and experiment_definition_id
        ):
            try:
                from app.services.experiment.experiment_runtime import ExperimentRuntimeService
                from app.services.behavior.behavior_aggregator import BehaviorAggregator

                # Capture behavioral state snapshot at exposure time
                state_snapshot = {}
                behavior_state_obj = getattr(context, "user_behavior_state", None)
                if behavior_state_obj:
                    state_snapshot = {
                        "state_label": getattr(behavior_state_obj, "current_state", None),
                        "momentum": getattr(behavior_state_obj, "momentum", 0.0),
                        "resistance": getattr(behavior_state_obj, "resistance_level", 0.0),
                        "fatigue": getattr(behavior_state_obj, "fatigue_level", 0.0),
                        "p_go_out": getattr(behavior_state_obj, "success_signal", 0.0),
                        "trajectory_summary": context.trajectory_summary or [],
                        "snapshot_timestamp": datetime.now(timezone.utc).isoformat(),
                    }

                # Applied parameters — current InterventionProfile if available
                applied_params = {}
                if context.intervention_profile:
                    ip = context.intervention_profile
                    applied_params = {
                        "empathy_weight": getattr(ip, "empathy_weight", 0.5),
                        "action_weight": getattr(ip, "action_weight", 0.5),
                        "info_density": getattr(ip, "info_density", "standard"),
                        "memory_injected": memory_injected_final,
                    }

                policy_name = "unknown"
                if context.policy_decision:
                    policy_name = getattr(context.policy_decision, "policy", "unknown")

                exp_svc = ExperimentRuntimeService(db)
                exposure_record = await exp_svc.create_exposure(
                    session_id=session_id,
                    user_id=user_id,
                    experiment_definition_id=experiment_definition_id,
                    variant_name=experiment_context["variant"],
                    applied_parameters=applied_params,
                    behavioral_state_snapshot=state_snapshot,
                    policy_applied=policy_name,
                    pipeline_outcome="pending",
                )
                # Store exposure record ID for post-pipeline outcome update
                context._exposure_record_id = exposure_record.id
            except Exception as exposure_err:
                logger.warning(
                    "pipeline.exposure_record.failed",
                    error=str(exposure_err),
                )

        # Pipeline-level timeout: step_timeout × 6 steps + 10s buffer
        settings = get_settings()
        total_timeout = (self._pipeline._step_timeout_s * 6) + 10

        try:
            pipeline_result = await asyncio.wait_for(
                self._pipeline.execute(
                    user_text=text,
                    emotion_llm_call=self._make_consensus_emotion_callable(emotion_session, session_budget, context),
                    recommendation_llm_call=self._make_recommendation_llm_callable(emotion_session, session_budget),
                    motivation_llm_call=self._make_motivation_llm_callable(emotion_session, session_budget),
                    scenario_rule_engine=self._make_scenario_rule_engine(),
                    context=context,
                    scoring_service=scoring_factory,
                    db=db,
                ),
                timeout=total_timeout,
            )
        except asyncio.TimeoutError:
            logger.error("pipeline.total_timeout", timeout_s=total_timeout)
            pipeline_result = PipelineResult(
                success=False,
                errors=[f"Pipeline timed out after {total_timeout}s"],
            )
        except Exception as e:
            logger.error(
                "pipeline.unhandled_error",
                error=str(e),
                error_type=type(e).__name__,
                trace_id=trace_id,
            )
            pipeline_result = PipelineResult(
                success=False,
                errors=[f"Pipeline error: {type(e).__name__}: {e}"],
            )

        # Update exposure record with pipeline outcome (Behavioral Experiment Runtime v1)
        if exposure_record and hasattr(context, "_exposure_record_id"):
            try:
                exposure_record.pipeline_outcome = "success" if pipeline_result.success else "failed"
                await db.flush()
            except Exception as upd_err:
                logger.warning("pipeline.exposure_update.failed", error=str(upd_err))

        # Look up real-world place for archetype (POI enrichment) — before persist
        place = None
        place_id = None
        if pipeline_result.success and context:
            candidates = getattr(context, "selected_candidates", [])
            archetype_id = candidates[0] if candidates else None
            if archetype_id:
                try:
                    from app.services.place_lookup import find_place_for_archetype
                    place = await find_place_for_archetype(
                        db,
                        archetype_id,
                        user_lat=context.user_lat,
                        user_lng=context.user_lng,
                    )
                    if place:
                        place_id = place.id
                except Exception as e:
                    logger.warning("place_lookup.failed", error=str(e))

        rec_model = await self._persist_results(
            db,
            pipeline_result=pipeline_result,
            context=context,
            user_id=user_id,
            text=text,
            session_id=session_id,
            trace_id=trace_id,
            place_id=place_id,
            experiment_context=experiment_context_local,
            emotion_session=emotion_session,
        )

        # P3.1: Post-pipeline observatory check (non-blocking)
        if pipeline_result.success and context:
            try:
                from app.services.runtime.observatory import compute_health_score
                health = await compute_health_score(db, user_id)
                if not health.is_healthy:
                    logger.warning(
                        "pipeline.runtime_health.degraded",
                        session_id=session_id,
                        health_score=health.health_score,
                        signals=health.degradation_signals,
                    )
            except Exception as obs_err:
                logger.warning("pipeline.observatory.failed", error=str(obs_err))

        # P3.1: Record prompt drift snapshot (non-blocking)
        if pipeline_result.success and context:
            try:
                from app.services.runtime.drift import record_drift_snapshot
                compiled_prompt = context.compiled_prompts.get("motivation", "")
                if compiled_prompt:
                    behavioral_ctx_text = str(context.behavioral_context)
                    await record_drift_snapshot(
                        db,
                        session_id=session_id,
                        user_id=user_id,
                        compiled_prompt=compiled_prompt,
                        user_input=text,
                        behavioral_context=behavioral_ctx_text,
                    )
            except Exception as drift_err:
                logger.warning("pipeline.drift_snapshot.failed", error=str(drift_err))

        # P3.3: Dispatch post-session circulation through orchestrator (non-blocking)
        if pipeline_result.success and context:
            try:
                from app.services.orchestration.orchestrator import BehaviorRuntimeOrchestrator
                orchestrator = BehaviorRuntimeOrchestrator()
                await orchestrator.dispatch_session_circulation(
                    db=db,
                    user_id=user_id,
                    session_id=session_id,
                    events=[],
                )
            except Exception as orch_err:
                logger.warning("pipeline.orchestration.dispatch_failed", error=str(orch_err))

        # Retention funnel: record session_started event (fire-and-forget)
        if pipeline_result.success and context:
            try:
                from app.services.behavior_event_service import BehaviorEventService
                event_svc = BehaviorEventService(db)
                policy_name = "unknown"
                if context.policy_decision:
                    policy_name = getattr(context.policy_decision, "policy", "unknown")
                await event_svc.record_event(
                    user_id=user_id,
                    event_type="session_started",
                    session_id=session_id,
                    event_data={"session_id": str(session_id), "policy_applied": policy_name},
                )
            except Exception as evt_err:
                logger.warning("pipeline.session_started_event.failed", error=str(evt_err))

        response = self._build_response(
            session_id, pipeline_result, context, rec_model, session_public_id,
            place=place,
        )
        return pipeline_result, response, context

    # -- Async LLM callables -------------------------------------------------

    @staticmethod
    def _check_budget_local(
        session: EmotionSession | None,
        budget: int,
    ) -> None:
        """Check and increment LLM call budget using explicit parameters.

        Uses per-request values instead of instance state to avoid race conditions
        when the same PipelineAdapter instance serves concurrent requests.
        """
        from app.core.exceptions import BudgetExceeded

        if session is None:
            return

        if session.llm_call_count >= budget:
            session.budget_exceeded = True
            raise BudgetExceeded()

        session.llm_call_count += 1

    def _make_emotion_llm_callable(
        self,
        emotion_session: EmotionSession | None,
        session_budget: int,
    ) -> Callable[[str], Awaitable[str]]:
        gemini = self._gemini

        async def call_emotion(prompt: str) -> str:
            self._check_budget_local(emotion_session, session_budget)
            return await gemini.generate_raw(prompt)

        return call_emotion

    def _make_consensus_emotion_callable(
        self,
        emotion_session: EmotionSession | None,
        session_budget: int,
        context: PipelineContext | None = None,
    ) -> Callable[[str], Awaitable[str]]:
        """Create an emotion LLM callable with multi-model consensus.

        When consensus providers are available (2+), invokes them in parallel
        and aggregates results. Falls back to single-model when unavailable.
        Stores consensus metadata on context for audit logging.
        """
        gemini = self._gemini
        multi_client = self._multi_client
        aggregator = self._consensus_aggregator
        consensus_available = self._consensus_available

        async def call_consensus_emotion(prompt: str) -> str:
            if not consensus_available:
                # Single-model fallback
                self._check_budget_local(emotion_session, session_budget)
                return await gemini.generate_raw(prompt)

            # Multi-model consensus path
            try:
                results = await multi_client.invoke_parallel(prompt, timeout_s=5.0)
                consensus = aggregator.aggregate(results)

                # Store consensus metadata on context for audit
                if context is not None:
                    context._consensus_result = consensus.to_context_dict()

                logger.info(
                    "consensus.emotion.completed",
                    method=consensus.consensus_method,
                    emotion=consensus.final_emotion,
                    confidence=consensus.final_confidence,
                    degraded=consensus.consensus_degraded,
                    provider_count=len(results),
                )

                # Return consensus result as JSON string (same format as single LLM)
                return json.dumps({
                    "primary_emotion": consensus.final_emotion,
                    "intensity": round(consensus.final_intensity * 10, 1),
                    "confidence": consensus.final_confidence,
                    "secondary_emotion": consensus.secondary_emotions[0] if consensus.secondary_emotions else None,
                    "consensus_method": consensus.consensus_method,
                    "consensus_degraded": consensus.consensus_degraded,
                }, ensure_ascii=False)

            except Exception as e:
                # Consensus failed — fall back to single model
                logger.warning("consensus.emotion.failed", error=str(e))
                if context is not None:
                    context._consensus_result = {
                        "consensus_degraded": True,
                        "error": str(e),
                    }
                self._check_budget_local(emotion_session, session_budget)
                return await gemini.generate_raw(prompt)

        return call_consensus_emotion

    def _make_recommendation_llm_callable(
        self,
        emotion_session: EmotionSession | None,
        session_budget: int,
    ) -> Callable[[str], Awaitable[str]]:
        gemini = self._gemini

        async def call_recommendation(prompt: str) -> str:
            self._check_budget_local(emotion_session, session_budget)
            return await gemini.generate_raw(prompt)

        return call_recommendation

    def _make_motivation_llm_callable(
        self,
        emotion_session: EmotionSession | None,
        session_budget: int,
    ) -> Callable[[str], Awaitable[str]]:
        gemini = self._gemini

        async def call_motivation(prompt: str) -> str:
            self._check_budget_local(emotion_session, session_budget)
            return await gemini.generate_raw(prompt)

        return call_motivation

    # -- Scenario rule engine -------------------------------------------------

    def _make_scenario_rule_engine(
        self,
    ) -> Callable[[EmotionAnalysisOutput, str | None], Awaitable[ScenarioOutput]]:
        """Create a scenario rule engine from Spec emotion->scenario mapping."""

        async def scenario_engine(
            emotion: EmotionAnalysisOutput,
            time_context: str | None = None,
        ) -> ScenarioOutput:
            registry = get_spec_registry()

            # Determine time context
            if time_context is None:
                now = datetime.now(timezone.utc)
                hour = now.hour
                if 6 <= hour < 12:
                    time_context = "morning"
                elif 12 <= hour < 18:
                    time_context = "afternoon"
                elif 18 <= hour < 23:
                    time_context = "evening"
                else:
                    time_context = "night"

            # Use emotion->scenario mapping from spec
            mapping = registry.get_emotion_scenario_mapping()
            compatible = mapping.get(emotion.primary_emotion, [])
            scenario_type = compatible[0] if compatible else "rest"

            scenario_type_obj = registry.get_scenario_type(scenario_type)

            return ScenarioOutput(
                scenario_type=scenario_type,
                strategy=scenario_type_obj.description if scenario_type_obj else "general",
                time_context=time_context,
                confidence=0.7,
                matched_rules=[f"spec:{emotion.primary_emotion}->{scenario_type}"],
                schema_version="v1",
            )

        return scenario_engine

    # -- DB Persistence -------------------------------------------------------

    async def _persist_results(
        self,
        db: AsyncSession,
        *,
        pipeline_result: PipelineResult,
        context: PipelineContext,
        user_id: int,
        text: str,
        session_id: int,
        trace_id: str,
        place_id: int | None = None,
        experiment_context: dict | None = None,
        emotion_session: EmotionSession | None = None,
    ) -> Recommendation | None:
        """Persist pipeline results to DB models with real trace data.

        Returns the persisted Recommendation model (or None on failure).
        """
        rec_repo = RecommendationRepository(db)

        if not pipeline_result.success:
            # Crisis events must be logged even on pipeline failure
            if pipeline_result.crisis_detected:
                try:
                    crisis_log = InteractionLog(
                        session_id=session_id,
                        user_id=user_id,
                        trace_id=trace_id,
                        event_type="crisis_detected",
                        event_data={
                            "crisis_response": pipeline_result.crisis_response,
                            "errors": pipeline_result.errors,
                        },
                        severity="warn",
                    )
                    db.add(crisis_log)
                    await db.flush()
                except Exception as log_err:
                    logger.warning(
                        "crisis.log.failed",
                        error=str(log_err),
                    )

            logger.warning(
                "pipeline.persist.skipped",
                errors=pipeline_result.errors,
                injection_blocked=pipeline_result.injection_blocked,
            )
            return None

        # -- Behavior Policy Log (Behavior Control Layer v1) --
        # Write decision snapshot regardless of silent/full path.
        # Uses a savepoint so that policy_log failures don't destroy
        # the parent transaction containing the emotion_session row.
        try:
            savepoint = await db.begin_nested()
        except Exception:
            # Session may be in PendingRollback state if an earlier DB
            # operation failed (e.g. feedback_aggregator scene_id error).
            # Roll back to clear the failed transaction, then re-add the
            # EmotionSession so it survives the rollback and gets re-inserted.
            await db.rollback()
            if emotion_session is not None:
                db.add(emotion_session)
                await db.flush()
                session_id = emotion_session.id
            savepoint = await db.begin_nested()
        try:
            from app.models.behavior.behavior_policy_log import BehaviorPolicyLog

            bp = context.behavior_probability if context else None
            pd_ = context.policy_decision if context else None
            ip = context.intervention_profile if context else None
            state = context.user_behavior_state if context else None
            ea = pipeline_result.emotion_analysis

            policy_log = BehaviorPolicyLog(
                session_id=session_id,
                user_id=user_id,
                # Probability
                p_go_out=bp.p_go_out if bp else None,
                p_stay_home=bp.p_stay_home if bp else None,
                p_delay_action=bp.p_delay_action if bp else None,
                probability_confidence=bp.confidence if bp else None,
                signal_quality=bp.signal_quality if bp else None,
                # Policy
                policy=pd_.policy if pd_ else "unknown",
                policy_source=pd_.policy_source if pd_ else "rule",
                strength=pd_.strength if pd_ else 0.5,
                # Behavior state
                behavior_state=getattr(state, "current_state", None) if state else None,
                momentum=getattr(state, "momentum", None) if state else None,
                resistance_level=getattr(state, "resistance_level", None) if state else None,
                activation_capacity=getattr(state, "activation_capacity", None) if state else None,
                success_signal=getattr(state, "success_signal", None) if state else None,
                fatigue_level=getattr(state, "fatigue_level", None) if state else None,
                # Emotion
                emotion_primary=ea.primary_emotion if ea else None,
                emotion_intensity=ea.intensity / 10.0 if ea else None,
                emotion_valence=ea.valence if ea else None,
                # Action Intent Layer v1
                action_intent_type=context.action_intent.intent_type.value if context and context.action_intent else None,
                action_intent_matched_pattern=context.action_intent.matched_patterns[0] if context and context.action_intent and context.action_intent.matched_patterns else None,
                recommendation_required=context.recommendation_required if context else None,
                # Experiment
                experiment_id=experiment_context.get("experiment_id") if experiment_context else None,
                experiment_variant=experiment_context.get("variant") if experiment_context else None,
                # Execution
                pipeline_path="silent" if ip and ip.should_skip("scenario") else "full",
                steps_skipped=ip.skip_pipeline_steps if ip else None,
            )
            db.add(policy_log)
            await db.flush()
            await savepoint.commit()
        except Exception as e:
            logger.warning("pipeline.policy_log.failed", error=str(e))
            await savepoint.rollback()

        # Persist EmotionAnalysis
        ea = pipeline_result.emotion_analysis
        analysis = EmotionAnalysis(
            session_id=session_id,
            primary_emotion=ea.primary_emotion,
            primary_emotion_label=ea.primary_emotion,
            secondary_emotion=ea.secondary_emotion,
            secondary_emotion_label=ea.secondary_emotion,
            intensity=ea.intensity / 10.0,  # normalize 1-10 -> 0.0-1.0 for DB
            confidence=ea.confidence,
            analysis_result=ea.model_dump(),
            potential_needs=None,
        )
        # Attach consensus metadata to analysis_result for audit trail
        if hasattr(context, '_consensus_result') and context._consensus_result:
            analysis.analysis_result["consensus"] = context._consensus_result
        db.add(analysis)
        await db.flush()

        # Persist Scenario (skip on silent path)
        sc = pipeline_result.scenario
        if sc is not None:
            scenario_model = Scenario(
                session_id=session_id,
                scenario_type=sc.scenario_type,
                scenario_context={"time_context": sc.time_context},
                recommendation_strategy=sc.strategy,
                strategy_reasoning=", ".join(sc.matched_rules),
                context_confidence=sc.confidence,
            )
            db.add(scenario_model)
            await db.flush()

        # Persist Recommendation + Items (skip on silent path)
        rec_output = pipeline_result.recommendation
        recommendation_model = None
        if rec_output is not None:
            recommendation_model = await rec_repo.create(
                session_id=session_id,
                user_id=user_id,
                strategy_used="spec_pipeline",
                total_items=len(rec_output.items),
            )

            for i, item in enumerate(rec_output.items):
                # P2: Use computed scores from context if available
                rerank = context.rerank_scores or {}
                arch_scores = list(rerank.values())[0] if rerank else {}

                # Persist recommendation context snapshot (location, activity, archetype)
                # alongside scoring data in metadata_ JSONB
                context_snapshot = RecommendationContextSnapshot(
                    location_name=getattr(item, "location_name", None),
                    activity_type=getattr(item, "activity_type", None),
                    estimated_duration=getattr(item, "estimated_time", None),
                    space_archetype=getattr(item, "space_archetype", None),
                    arch_scores=arch_scores if arch_scores else {},
                )

                ri = RecommendationItem(
                    recommendation_id=recommendation_model.id,
                    place_id=place_id or 0,
                    ranking_position=i + 1,
                    reason=item.reason,
                    emotion_match_score=arch_scores.get("emotion_match", 0.0),
                    scenario_fit_score=arch_scores.get("scenario_fit", 0.0),
                    confidence=arch_scores.get("total", 1.0),
                    metadata_=context_snapshot.model_dump(),
                )
                db.add(ri)
            await db.flush()
            await db.refresh(recommendation_model, ["items"])

            # Persist ExplainabilityRecord for each recommendation item
            assembler = ExplainabilityAssembler()
            explainability_data = assembler.assemble(
                cognitive_resolution=getattr(context, "cognitive_resolution", None),
                space_matching=getattr(context, "space_matching", None),
                constraint_violations=getattr(context, "constraint_violations", None),
                emotion_analysis=getattr(context, "emotion_analysis", None),
            )
            if explainability_data:
                record_fields = assembler.to_record_fields(explainability_data)
                for item_model in recommendation_model.items:
                    er = ExplainabilityRecord(
                        recommendation_item_id=item_model.id,
                        **record_fields,
                    )
                    db.add(er)
                await db.flush()

        # Create PendingEvaluation records for delayed outcome tracking
        if recommendation_model and recommendation_model.items:
            trigger = OutcomeTriggerService()
            ea = pipeline_result.emotion_analysis
            valence = getattr(ea, "valence", 0.0) or 0.0
            await trigger.create_pending_evaluations(
                db,
                recommendation_item_ids=[item.id for item in recommendation_model.items],
                user_id=user_id,
                valence=valence,
                is_fallback=bool(context and context.fallback_used.get("emotion_analysis", False)),
            )

        # Persist MotivationMessage (skip on silent path if no recommendation)
        motivation = pipeline_result.motivation
        if motivation is not None and recommendation_model is not None:
            motivation_model = MotivationMessage(
                recommendation_id=recommendation_model.id,
                message_text=motivation.message if motivation else "",
                style="gentle",
            )
            db.add(motivation_model)
            await db.flush()

        # Record traces for each step with real data from context
        for step in pipeline_result.steps:
            try:
                await record_trace(
                    db,
                    session_id=session_id,
                    trace_id=trace_id,
                    step_type=step.step_name,
                    input_payload={
                        "compiled_prompt": context.compiled_prompts.get(
                            step.step_name, ""
                        ),
                        "user_input": context.user_input,
                    },
                    output_payload={
                        "raw_output": context.raw_outputs.get(step.step_name, ""),
                        "validated_output": (
                            step.output.model_dump() if step.output else None
                        ),
                        "fallback_used": step.fallback_used,
                    },
                    latency_ms=context.step_latencies_ms.get(step.step_name, 0),
                    model_name=self._gemini.model_name,
                    model_version=self._gemini.model_name,
                    is_success=step.success,
                    error_detail=step.error,
                )
            except Exception as trace_err:
                logger.warning(
                    "trace.record.failed",
                    step=step.step_name,
                    error=str(trace_err),
                )

        return recommendation_model

    # -- Recommendation Item Builder ------------------------------------------

    def _build_recommendation_items(
        self,
        rec_output: RecommendationOutput,
        rec_model: Recommendation | None,
        explainability_data=None,
    ) -> list[RecommendationItemResponse]:
        """Build response items from pipeline output, enriched with DB scores.

        Pipeline output (RecommendationItemOutput) carries display fields (title,
        description, etc.). DB items (RecommendationItem) carry scoring data.
        When DB items are available, they are matched by position to enrich scores.
        """
        db_items = rec_model.items if rec_model and rec_model.items else []
        result: list[RecommendationItemResponse] = []

        for i, item in enumerate(rec_output.items):
            db_item = db_items[i] if i < len(db_items) else None
            # Safely extract DB-side fields — lazy loads can fail if session
            # transaction was rolled back by an earlier error.
            item_public_id = ""
            item_ems = getattr(item, "emotion_match_score", 0.0)
            item_sfs = getattr(item, "scenario_fit_score", 0.0)
            if db_item is not None:
                try:
                    item_public_id = str(db_item.public_id) if db_item.public_id else ""
                    item_ems = db_item.emotion_match_score
                    item_sfs = db_item.scenario_fit_score
                except Exception:
                    pass

            result.append(
                RecommendationItemResponse(
                    recommendation_item_id=item_public_id,
                    rank=i + 1,
                    title=item.title,
                    description=item.description,
                    reason=item.reason,
                    location_name=item.location_name,
                    activity_type=item.activity_type,
                    estimated_time=item.estimated_time,
                    motivation_message=item.motivation_message,
                    place_name=getattr(item, "place_name", None),
                    place_area=getattr(item, "place_area", None),
                    place_address=getattr(item, "place_address", None),
                    atmosphere_tags=getattr(item, "atmosphere_tags", []),
                    atmosphere_description=getattr(item, "atmosphere_description", None),
                    emotion_rationale=getattr(item, "emotion_rationale", None),
                    map_search_query=getattr(item, "map_search_query", None),
                    latitude=getattr(item, "latitude", None),
                    longitude=getattr(item, "longitude", None),
                    distance_km=getattr(item, "distance_km", None),
                    place_id=getattr(item, "place_id", None),
                    emotion_match_score=item_ems,
                    scenario_fit_score=item_sfs,
                    explainability=(
                        ExplainabilityResponse(
                            **ExplainabilityAssembler().to_response_dict(explainability_data)
                        )
                        if explainability_data
                        else None
                    ),
                )
            )
        return result

    # -- Response Builder -----------------------------------------------------

    def _build_response(
        self,
        session_id: int,
        result: PipelineResult,
        context: PipelineContext | None = None,
        rec_model: Recommendation | None = None,
        session_public_id: str = "",
        place=None,
    ) -> AnalyzeResponse:
        """Convert PipelineResult to AnalyzeResponse API schema.

        Builds frozen contracts for API stability validation (runtime_boundary.md §7.1),
        then converts to Pydantic response models for serialization.
        Uses persisted Recommendation model for item IDs and scores when available.
        """
        emotion = result.emotion_analysis
        scenario = result.scenario
        rec = result.recommendation
        motivation = result.motivation

        # Build and validate frozen contract (API boundary enforcement)
        if emotion and scenario and rec and motivation:
            try:
                contract = PipelineResultContract(
                    emotion_analysis=EmotionAnalysisContract(
                        primary_emotion=emotion.primary_emotion,
                        secondary_emotion=emotion.secondary_emotion,
                        intensity=emotion.intensity,
                        confidence=emotion.confidence,
                        raw_labels_matched=tuple(emotion.raw_labels_matched),
                        schema_version=emotion.schema_version,
                    ),
                    scenario_type=scenario.scenario_type,
                    strategy=scenario.strategy,
                    time_context=scenario.time_context,
                    scenario_confidence=scenario.confidence,
                    matched_rules=tuple(scenario.matched_rules),
                    recommendations=tuple(
                        RecommendationItemContract(
                            title=item.title,
                            description=item.description,
                            reason=item.reason,
                            location_name=item.location_name,
                            activity_type=item.activity_type,
                            estimated_time=item.estimated_time,
                            motivation_message=item.motivation_message,
                        )
                        for item in rec.items
                    ),
                    motivation_message=motivation.message,
                    spec_version="v1",
                    runtime_version="0.2.0",
                )
                logger.debug(
                    "contract.validated",
                    session_id=session_id,
                    fields=len(contract.__dataclass_fields__),
                )
            except Exception as e:
                logger.warning(
                    "contract.validation.failed",
                    session_id=session_id,
                    error=str(e),
                )

        rec_items = self._build_recommendation_items(
            rec, rec_model,
            explainability_data=(
                ExplainabilityAssembler().assemble(
                    cognitive_resolution=getattr(context, "cognitive_resolution", None),
                    space_matching=getattr(context, "space_matching", None),
                    constraint_violations=getattr(context, "constraint_violations", None),
                    emotion_analysis=getattr(context, "emotion_analysis", None),
                ) if context else None
            ),
        ) if rec is not None else []

        # Enrich recommendations with real-world place data
        if place and rec_items:
            for item in rec_items:
                item.location_name = place.name
                item.place_name = place.name
                item.place_address = place.address
                item.latitude = place.latitude
                item.longitude = place.longitude
                item.place_id = place.id
                item.map_search_query = place.name
                item.atmosphere_description = (
                    getattr(place, "atmosphere_summary", None)
                    or item.atmosphere_description
                )
                if context and context.user_lat is not None and context.user_lng is not None:
                    try:
                        from app.services.place_lookup import distance_km

                        item.distance_km = round(
                            distance_km(
                                context.user_lat,
                                context.user_lng,
                                place.latitude,
                                place.longitude,
                            ),
                            2,
                        )
                    except Exception:
                        pass
                item.description = f"你附近的{place.name}" + (
                    f"，步行约{place.avg_stay_minutes}分钟" if place.avg_stay_minutes else ""
                ) + "，适合此刻的你。"

        # Cold-start: add orientation note to recommendation cards
        if context and context.orchestration_context.get("cold_start"):
            for item in rec_items:
                item.cold_start_note = "这是根据你现在的感受为你挑选的"

        # Enrich recommendations with visual config (Emotion Space Portal)
        # Skip in fallback/degraded/crisis modes — visual=None triggers frontend fallback
        _is_degraded = bool(context and any(context.fallback_used.values()))
        if emotion and rec_items and not result.crisis_detected and not _is_degraded:
            try:
                from app.services.emotion_visual_mapper import map_emotion_to_visual

                valence = getattr(emotion, "valence", 0.0) or 0.0
                arousal = getattr(emotion, "arousal", 0.5) or 0.5
                intensity = emotion.intensity / 10.0 if emotion.intensity > 1.0 else emotion.intensity

                # Determine place_type per-item from recommendation metadata
                all_db_items = rec_model.items if rec_model and rec_model.items else []

                for i, item in enumerate(rec_items):
                    db_meta = all_db_items[i].metadata_ if i < len(all_db_items) else {}
                    item_place_type = (db_meta or {}).get("activity_type", "park")
                    item.visual = map_emotion_to_visual(
                        primary_emotion=emotion.primary_emotion,
                        valence=valence,
                        arousal=arousal,
                        intensity=intensity,
                        scenario_type=scenario.scenario_type if scenario else None,
                        place_type=item_place_type,
                    )
            except Exception as viz_err:
                logger.warning("pipeline.visual_mapper.failed", error=str(viz_err))

        # Build scenario response (None on silent path)
        scenario_resp = None
        if scenario is not None:
            scenario_resp = ScenarioResponse(
                scenario_type=scenario.scenario_type,
                strategy=scenario.strategy,
                time_context=scenario.time_context,
                confidence=scenario.confidence,
                matched_rules=scenario.matched_rules,
            )

        # 4.4: API boundary blocklist enforcement — final safety gate
        # Ensure no abstract placeholder words leak into the response
        _PLACE_NAME_BLOCKLIST = [
            "想去的地方", "户外", "某个地方", "适合你的地点",
            "出门探索", "附近", "街道", "目的地",
        ]
        if rec_items:
            from app.core.poi_categories import CITY_FALLBACK_PLACES
            # Prefer user's city fallback over generic default
            _user_city = context.user_city if context else None
            _fallback_places = CITY_FALLBACK_PLACES.get(
                _user_city, CITY_FALLBACK_PLACES.get("default", [])
            )
            _last_resort = _fallback_places[0]["name"] if _fallback_places else "你所在城市的中心区域"
            for item in rec_items:
                for field_name in ("place_name", "location_name"):
                    val = getattr(item, field_name, None) or ""
                    if any(blocked in val for blocked in _PLACE_NAME_BLOCKLIST):
                        logger.warning(
                            "pipeline.blocklist.hit",
                            field=field_name,
                            value=val,
                            replacing_with=_last_resort,
                        )
                        item.place_name = _last_resort
                        item.location_name = _last_resort
                        item.map_search_query = _last_resort

        return AnalyzeResponse(
            session_id=session_public_id or str(session_id),
            emotion_analysis=EmotionAnalysisResponse(
                primary_emotion=emotion.primary_emotion if emotion else "restlessness",
                secondary_emotion=emotion.secondary_emotion if emotion else None,
                intensity=emotion.intensity if emotion else 5,
                confidence=emotion.confidence if emotion else 0.0,
                raw_labels_matched=emotion.raw_labels_matched if emotion else [],
            ),
            scenario_reasoning=scenario_resp,
            recommendations=rec_items,
            motivation_message=motivation.message if motivation else "",
            decision_integrity=build_decision_integrity(context) if context else None,
            runtime_mode="crisis_lock" if result.crisis_detected else (
                "fallback" if context and any(context.fallback_used.values()) else "normal"
            ),
            crisis_resources=result.crisis_response if result.crisis_detected else None,
            degraded=bool(
                context and any(context.fallback_used.values())
            ) if not result.crisis_detected else False,
            # Behavior Control Layer v1
            intervention_policy=result.intervention_policy,
            intervention_strength=result.intervention_strength,
            policy_reasoning=result.policy_reasoning,
            # Retention: continuation prompt
            continuation_prompt=self._compute_continuation_prompt(
                result=result,
                context=context,
                emotion=emotion,
            ),
        )

    # -- Continuation Prompt ---------------------------------------------------

    def _compute_continuation_prompt(
        self,
        result: PipelineResult,
        context: PipelineContext | None,
        emotion,
    ) -> str | None:
        """Generate a contextually appropriate continuation prompt.

        Based on emotional trajectory and cold-start status.
        """
        if context is None:
            return None

        orch_ctx = context.orchestration_context or {}
        is_cold_start = orch_ctx.get("cold_start", False)
        session_count = orch_ctx.get("session_count", 0)

        # Empathy-only path: no scenario means silent path was taken
        if result.scenario is None:
            return "好好休息，需要的时候随时回来"

        # Cold-start: first step acknowledgment
        if session_count <= 1 and is_cold_start:
            return "这是你的第一步，随时回来"

        # Use emotion valence as trajectory proxy
        valence = getattr(emotion, "valence", 0.0) if emotion else 0.0
        if valence is None:
            valence = 0.0

        if valence > 0.3:
            return "你今天迈出了一步，明天再来告诉我感觉如何"
        else:
            return "随时回来，我都在这里"
