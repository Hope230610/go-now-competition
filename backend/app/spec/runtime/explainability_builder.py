"""Explainability Builder — Constructs full reasoning trace from deterministic pipeline data.

Builds the complete explainability trace from pipeline step outputs.
No LLM involvement. Pure rule-based construction.

Usage:
    builder = ExplainabilityBuilder(registry)
    trace = builder.build(context)
    # trace.chain_completeness == True
    # trace.llm_role == "narration_only"
"""

from __future__ import annotations

import structlog

from app.spec.compiler.schema_compiler import (
    ExplainabilityTraceOutput,
    InvariantCheckOutput,
    RecommendationOutput,
    ScoredArchetypeOutput,
    SpaceMatchingOutput,
    SpaceRequirementsOutput,
)
from app.spec.core.registry import SpecRegistry

logger = structlog.get_logger(__name__)


class ExplainabilityBuilder:
    """Builds explainability traces from deterministic pipeline data.

    The builder:
    1. Takes PipelineContext as input
    2. Extracts data from each deterministic step
    3. Validates chain completeness
    4. Outputs ExplainabilityTraceOutput
    """

    REQUIRED_STEPS = [
        "emotion_analysis",
        "cognitive_resolution",
        "runtime_invariant_check",
        "space_matching",
        "recommendation_selection",
        "explainability_build",
        "narrative_generation",
    ]

    def __init__(self, registry: SpecRegistry) -> None:
        self._registry = registry
        self._required_steps = self.REQUIRED_STEPS

    def build(self, context: object) -> ExplainabilityTraceOutput:
        """Build explainability trace from PipelineContext.

        Args:
            context: PipelineContext with all step outputs populated

        Returns:
            ExplainabilityTraceOutput with full reasoning chain
        """
        logger.info("explainability.build.start")

        # Extract data from context
        emotion = self._extract_emotion(context)
        cognitive = self._extract_cognitive(context)
        space_matching = self._extract_space_matching(context)
        recommendation = self._extract_recommendation(context)

        # Build space requirements output
        space_req = self._build_space_requirements(space_matching)

        # Get best archetype match
        archetype_match = self._get_best_archetype(space_matching)

        # Get matching rules
        matching_rules = space_matching.matching_rules_applied if space_matching else []

        # Check chain completeness
        completed_steps = self._determine_completed_steps(context)
        chain_complete = all(s in completed_steps for s in self._required_steps)

        trace = ExplainabilityTraceOutput(
            emotion=emotion or {},
            cognitive_state=cognitive or {},
            space_requirements=space_req,
            matching_rules=matching_rules,
            archetype_match=archetype_match,
            final_recommendation=recommendation or {},
            llm_role="narration_only",
            chain_completeness=chain_complete,
        )

        logger.info(
            "explainability.build.complete",
            chain_complete=chain_complete,
            completed_steps=len(completed_steps),
        )

        return trace

    # -------------------------------------------------------------------
    # Internal: Data extraction
    # -------------------------------------------------------------------

    def _extract_emotion(self, context: object) -> dict | None:
        """Extract emotion analysis from context."""
        emotion = getattr(context, "emotion_analysis", None)
        if emotion is None:
            return None
        return emotion.model_dump() if hasattr(emotion, "model_dump") else None

    def _extract_cognitive(self, context: object) -> dict | None:
        """Extract cognitive resolution from context."""
        cognitive = getattr(context, "cognitive_resolution", None)
        if cognitive is None:
            return None
        return cognitive.model_dump() if hasattr(cognitive, "model_dump") else None

    def _extract_space_matching(self, context: object) -> SpaceMatchingOutput | None:
        """Extract space matching from context."""
        return getattr(context, "space_matching", None)

    def _extract_recommendation(self, context: object) -> dict | None:
        """Extract recommendation from context."""
        rec = getattr(context, "recommendations", None)
        if rec is None:
            return None
        return rec.model_dump() if hasattr(rec, "model_dump") else None

    # -------------------------------------------------------------------
    # Internal: Build outputs
    # -------------------------------------------------------------------

    def _build_space_requirements(
        self, space_matching: SpaceMatchingOutput | None
    ) -> SpaceRequirementsOutput:
        """Convert SpaceMatchingOutput requirements to output format."""
        if space_matching is None:
            return SpaceRequirementsOutput()

        sr = space_matching.space_requirements
        return SpaceRequirementsOutput(
            stimulation_range=sr.stimulation_range,
            social_pressure_range=sr.social_pressure_range,
            recovery_range=sr.recovery_range,
            decision_range=sr.decision_range,
            physical_range=sr.physical_range,
        )

    def _get_best_archetype(
        self, space_matching: SpaceMatchingOutput | None
    ) -> ScoredArchetypeOutput:
        """Get the best (first non-violating) archetype from space matching."""
        if space_matching is None or not space_matching.ranked_archetypes:
            return ScoredArchetypeOutput(
                archetype_id="unknown",
                archetype_name_zh="未知",
                total_score=0,
            )

        for sa in space_matching.ranked_archetypes:
            if not sa.invariant_violated:
                dim_scores = [
                    {
                        "dimension": ds.dimension,
                        "archetype_value": ds.archetype_value,
                        "target_range": ds.target_range,
                        "points": ds.points,
                        "match_type": ds.match_type,
                    }
                    for ds in sa.dimension_scores
                ]
                return ScoredArchetypeOutput(
                    archetype_id=sa.archetype_id,
                    archetype_name_zh=sa.archetype_name_zh,
                    total_score=sa.total_score,
                    dimension_scores=dim_scores,
                    tags=sa.tags,
                    invariant_violated=sa.invariant_violated,
                    violation_reason=sa.violation_reason,
                )

        # All violated — return first anyway
        sa = space_matching.ranked_archetypes[0]
        return ScoredArchetypeOutput(
            archetype_id=sa.archetype_id,
            archetype_name_zh=sa.archetype_name_zh,
            total_score=sa.total_score,
            tags=sa.tags,
            invariant_violated=True,
            violation_reason=sa.violation_reason,
        )

    def _determine_completed_steps(self, context: object) -> list[str]:
        """Determine which pipeline steps have completed based on context."""
        steps = []
        if getattr(context, "emotion_analysis", None) is not None:
            steps.append("emotion_analysis")
        if getattr(context, "cognitive_resolution", None) is not None:
            steps.append("cognitive_resolution")
        if getattr(context, "space_matching", None) is not None:
            steps.append("runtime_invariant_check")
            steps.append("space_matching")
        if getattr(context, "recommendations", None) is not None:
            steps.append("recommendation_selection")
        # Explainability is being built right now
        steps.append("explainability_build")
        if getattr(context, "motivation_message", None) is not None:
            steps.append("narrative_generation")
        return steps
