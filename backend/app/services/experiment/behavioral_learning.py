"""BehavioralLearningService — state-stratified variant outcome analysis.

Computes variant-outcome metrics segmented by behavioral state,
answering: "Which intervention works best for which state?"
"""

from __future__ import annotations

from dataclasses import dataclass, field
from math import sqrt

import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.experiment.attribution_record import AttributionRecord
from app.models.experiment.exposure_record import ExposureRecord

logger = structlog.get_logger(__name__)

# Minimum sample size per (variant, state) cell
MIN_CELL_SAMPLE_SIZE = 30

# Minimum sample size for aggregate analysis
MIN_AGGREGATE_SAMPLE_SIZE = 30


def wilson_score_interval(
    successes: int,
    n: int,
    z: float = 1.96,
) -> tuple[float, float]:
    """Compute Wilson score confidence interval for a proportion.

    Appropriate for small samples and bounded proportions (0-1).
    Returns (lower, upper) bounds.
    """
    if n == 0:
        return (0.0, 0.0)
    p_hat = successes / n
    denominator = 1 + z**2 / n
    center = (p_hat + z**2 / (2 * n)) / denominator
    spread = z * sqrt((p_hat * (1 - p_hat) + z**2 / (4 * n)) / n) / denominator
    return (max(0.0, center - spread), min(1.0, center + spread))


@dataclass
class VariantMetrics:
    """Metrics for a single variant within a state segment."""

    variant_name: str
    sample_size: int
    action_rate: float
    action_rate_ci_lower: float
    action_rate_ci_upper: float
    behavioral_completion_rate: float | None = None
    avg_satisfaction: float | None = None
    avg_emotion_delta: float | None = None


@dataclass
class StateSegmentMetrics:
    """Metrics for a behavioral state segment across variants."""

    state_label: str
    variants: dict[str, VariantMetrics] = field(default_factory=dict)
    is_insufficient: bool = False


@dataclass
class StratifiedAnalysisResult:
    """Complete state-stratified analysis for an experiment."""

    experiment_id: str
    dimension: str
    state_segments: dict[str, StateSegmentMetrics] = field(default_factory=dict)
    aggregate_metrics: dict[str, VariantMetrics] = field(default_factory=dict)
    has_sufficient_data: bool = False
    total_users: int = 0
    segment_coverage: float = 0.0  # fraction of states with sufficient data


class BehavioralLearningService:
    """Computes state-stratified variant metrics from attribution data.

    Usage:
        service = BehavioralLearningService(db)
        result = await service.compute_stratified_metrics("exp_empathy_001")
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def compute_stratified_metrics(
        self,
        experiment_id: str,
    ) -> StratifiedAnalysisResult:
        """Compute variant metrics segmented by behavioral state.

        For each (variant, state_label) cell, computes:
        - sample_size, action_rate, Wilson CI, completion rate, etc.

        Cells with N < MIN_CELL_SAMPLE_SIZE are marked as insufficient.
        """
        from app.models.experiment.experiment_definition import ExperimentDefinition

        # Get experiment definition
        defn_result = await self.db.execute(
            select(ExperimentDefinition).where(
                ExperimentDefinition.experiment_id == experiment_id
            )
        )
        definition = defn_result.scalar_one_or_none()
        if definition is None:
            return StratifiedAnalysisResult(
                experiment_id=experiment_id, dimension="unknown"
            )

        # Get all attribution records for this experiment
        attr_result = await self.db.execute(
            select(AttributionRecord).where(
                AttributionRecord.experiment_definition_id == definition.id
            )
        )
        attributions = list(attr_result.scalars().all())

        if not attributions:
            return StratifiedAnalysisResult(
                experiment_id=experiment_id,
                dimension=definition.dimension,
            )

        # Load exposure records to get behavioral state snapshots
        exposure_ids = list({a.exposure_record_id for a in attributions})
        exposure_result = await self.db.execute(
            select(ExposureRecord).where(ExposureRecord.id.in_(exposure_ids))
        )
        exposures = {e.id: e for e in exposure_result.scalars().all()}

        # Group attributions by (variant, state_label)
        cells: dict[tuple[str, str], list[dict]] = {}
        variant_totals: dict[str, list[dict]] = {}

        for attr in attributions:
            exposure = exposures.get(attr.exposure_record_id)
            if not exposure:
                continue

            state_label = "unknown"
            if exposure.behavioral_state_snapshot:
                state_label = exposure.behavioral_state_snapshot.get(
                    "state_label", "unknown"
                ) or "unknown"

            key = (attr.variant_name, state_label)
            entry = {
                "attribution": attr,
                "exposure": exposure,
                "state_label": state_label,
            }
            cells.setdefault(key, []).append(entry)
            variant_totals.setdefault(attr.variant_name, []).append(entry)

        # Compute metrics per cell
        state_segments: dict[str, StateSegmentMetrics] = {}
        sufficient_segments = 0
        total_states = 0

        for (variant_name, state_label), entries in cells.items():
            total_states += 1 if state_label not in state_segments else 0

            if state_label not in state_segments:
                state_segments[state_label] = StateSegmentMetrics(
                    state_label=state_label
                )

            n = len(entries)
            # Count behavioral completions (action = went out)
            completions = sum(
                1 for e in entries
                if e["attribution"].evaluation_window == "7d"
                and e["exposure"].behavioral_state_snapshot
            )
            action_count = sum(
                1 for e in entries
                if e["attribution"].evaluation_window == "24h"
            )

            action_rate = action_count / n if n > 0 else 0.0
            ci_lower, ci_upper = wilson_score_interval(action_count, n)

            metrics = VariantMetrics(
                variant_name=variant_name,
                sample_size=n,
                action_rate=round(action_rate, 4),
                action_rate_ci_lower=round(ci_lower, 4),
                action_rate_ci_upper=round(ci_upper, 4),
            )

            state_segments[state_label].variants[variant_name] = metrics

            if n >= MIN_CELL_SAMPLE_SIZE:
                state_segments[state_label].is_insufficient = False
                sufficient_segments += 1
            else:
                state_segments[state_label].is_insufficient = True

        # Mark segments with insufficient data
        for seg in state_segments.values():
            for v_metrics in seg.variants.values():
                if v_metrics.sample_size < MIN_CELL_SAMPLE_SIZE:
                    seg.is_insufficient = True

        # Compute aggregate (non-stratified) metrics
        aggregate: dict[str, VariantMetrics] = {}
        for variant_name, entries in variant_totals.items():
            n = len(entries)
            action_count = sum(
                1 for e in entries
                if e["attribution"].evaluation_window == "24h"
            )
            action_rate = action_count / n if n > 0 else 0.0
            ci_lower, ci_upper = wilson_score_interval(action_count, n)

            aggregate[variant_name] = VariantMetrics(
                variant_name=variant_name,
                sample_size=n,
                action_rate=round(action_rate, 4),
                action_rate_ci_lower=round(ci_lower, 4),
                action_rate_ci_upper=round(ci_upper, 4),
            )

        total_users = len({a.exposure_record_id for a in attributions})
        coverage = sufficient_segments / total_states if total_states > 0 else 0.0

        return StratifiedAnalysisResult(
            experiment_id=experiment_id,
            dimension=definition.dimension,
            state_segments=state_segments,
            aggregate_metrics=aggregate,
            has_sufficient_data=sufficient_segments > 0,
            total_users=total_users,
            segment_coverage=round(coverage, 2),
        )

    async def compute_variant_comparison(
        self,
        experiment_id: str,
        state_label: str,
    ) -> dict | None:
        """Compare two variants for a specific behavioral state.

        Returns comparison dict with effect size and CI, or None
        if insufficient data.
        """
        result = await self.compute_stratified_metrics(experiment_id)
        segment = result.state_segments.get(state_label)
        if not segment or segment.is_insufficient:
            return None

        variants = list(segment.variants.values())
        if len(variants) < 2:
            return None

        control = next((v for v in variants if v.action_rate is not None), variants[0])
        treatment = next((v for v in variants if v.variant_name != control.variant_name), None)

        if treatment is None:
            return None

        effect_size = treatment.action_rate - control.action_rate

        return {
            "state_label": state_label,
            "control_variant": control.variant_name,
            "treatment_variant": treatment.variant_name,
            "control_action_rate": control.action_rate,
            "treatment_action_rate": treatment.action_rate,
            "effect_size": round(effect_size, 4),
            "control_ci": (control.action_rate_ci_lower, control.action_rate_ci_upper),
            "treatment_ci": (treatment.action_rate_ci_lower, treatment.action_rate_ci_upper),
            "ci_overlap": (
                control.action_rate_ci_lower <= treatment.action_rate_ci_upper
                and treatment.action_rate_ci_lower <= control.action_rate_ci_upper
            ),
            "sufficient_sample": (
                control.sample_size >= MIN_CELL_SAMPLE_SIZE
                and treatment.sample_size >= MIN_CELL_SAMPLE_SIZE
            ),
        }
