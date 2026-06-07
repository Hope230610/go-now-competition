"""LearningReportGenerator — produces human-readable behavioral learning reports.

Reports are governance-reviewable, statistically cautious, and never make
causal claims. Language uses "associated with" / "observed" — never "caused".
"""

from __future__ import annotations

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.experiment.experiment_definition import ExperimentDefinition
from app.models.experiment.learning_insight import LearningInsight
from app.services.experiment.behavioral_learning import (
    BehavioralLearningService,
    StratifiedAnalysisResult,
    MIN_CELL_SAMPLE_SIZE,
)

logger = structlog.get_logger(__name__)

# Minimum requirements for report generation
MIN_ACTIVE_DAYS = 14
MIN_USERS_PER_VARIANT = 30

# Forbidden optimization targets — hardcoded, not configurable
FORBIDDEN_METRICS = frozenset({
    "screen_time",
    "session_frequency",
    "session_duration",
    "notification_open_rate",
    "app_open_rate",
})


def validate_metric_allowed(metric_name: str) -> bool:
    """Check if a metric is allowed for optimization insight generation.

    Returns False for forbidden engagement-maximizing metrics.
    """
    return metric_name.lower() not in FORBIDDEN_METRICS


def _format_ci(lower: float, upper: float) -> str:
    """Format confidence interval as readable string."""
    return f"[{lower:.1%}, {upper:.1%}]"


def _format_effect_size(effect: float) -> str:
    """Format effect size with direction indicator."""
    direction = "+" if effect >= 0 else ""
    return f"{direction}{effect:.1%}"


class LearningReportGenerator:
    """Generates structured markdown learning reports from attribution data.

    Usage:
        generator = LearningReportGenerator(db)
        insight = await generator.generate_report("exp_empathy_001")
    """

    def __init__(self, db: AsyncSession):
        self.db = db
        self._learning_service = BehavioralLearningService(db)

    async def generate_report(
        self,
        experiment_id: str,
    ) -> LearningInsight | None:
        """Generate a learning report for an experiment.

        Returns a LearningInsight record with report_markdown populated,
        or None if the experiment doesn't meet generation criteria.

        The insight is created with review_status="pending_review" —
        governance review is required before any downstream usage.
        """
        # Get experiment definition
        definition = await self._get_definition(experiment_id)
        if definition is None:
            logger.warning("learning_report.experiment_not_found", experiment_id=experiment_id)
            return None

        # Check minimum duration
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        active_days = (now - definition.start_date).days
        if active_days < MIN_ACTIVE_DAYS:
            logger.info(
                "learning_report.min_duration_not_met",
                experiment_id=experiment_id,
                active_days=active_days,
                required=MIN_ACTIVE_DAYS,
            )
            return None

        # Compute stratified metrics
        analysis = await self._learning_service.compute_stratified_metrics(experiment_id)

        # Check minimum sample size per variant
        for variant, metrics in analysis.aggregate_metrics.items():
            if metrics.sample_size < MIN_USERS_PER_VARIANT:
                logger.info(
                    "learning_report.min_sample_not_met",
                    experiment_id=experiment_id,
                    variant=variant,
                    sample=metrics.sample_size,
                    required=MIN_USERS_PER_VARIANT,
                )
                return None

        # Determine insight type
        insight_type = self._classify_insight(analysis)

        # Generate markdown report
        report_md = self._render_markdown(definition, analysis, insight_type)

        # Compute confidence level
        confidence_level = self._assess_confidence(analysis)

        # Create learning insight record
        insight = LearningInsight(
            experiment_definition_id=definition.id,
            insight_type=insight_type,
            dimension=definition.dimension,
            findings=self._build_findings(analysis),
            confidence_level=confidence_level,
            sample_sizes=self._build_sample_sizes(analysis),
            report_markdown=report_md,
            review_status="pending_review",
        )
        self.db.add(insight)
        await self.db.flush()

        logger.info(
            "learning_report.generated",
            experiment_id=experiment_id,
            insight_type=insight_type,
            confidence=confidence_level,
        )
        return insight

    def _classify_insight(self, analysis: StratifiedAnalysisResult) -> str:
        """Classify the insight type based on analysis results."""
        if not analysis.has_sufficient_data:
            return "insufficient_data"

        # Check for state interactions (different variants win in different states)
        has_interaction = False
        control_name = None
        for segment in analysis.state_segments.values():
            if segment.is_insufficient:
                continue
            variants = list(segment.variants.values())
            if len(variants) < 2:
                continue
            if control_name is None:
                # Identify control as the variant with is_control=True (simplified: use first)
                control_name = variants[0].variant_name

        # Check if aggregate shows a clear winner
        variants = list(analysis.aggregate_metrics.values())
        if len(variants) >= 2:
            sorted_v = sorted(variants, key=lambda v: v.action_rate, reverse=True)
            # Check CI overlap — if CIs don't overlap, likely a winner
            if (
                sorted_v[0].action_rate_ci_lower > sorted_v[1].action_rate_ci_upper
            ):
                return "variant_winner"

        # Check for state interactions
        winning_variants_by_state = []
        for state_label, segment in analysis.state_segments.items():
            if segment.is_insufficient:
                continue
            best = max(segment.variants.values(), key=lambda v: v.action_rate)
            winning_variants_by_state.append(best.variant_name)

        if winning_variants_by_state and len(set(winning_variants_by_state)) > 1:
            return "state_interaction"

        return "no_signal"

    def _assess_confidence(self, analysis: StratifiedAnalysisResult) -> str:
        """Assess overall confidence level."""
        if not analysis.has_sufficient_data:
            return "low"

        sufficient_cells = sum(
            1 for seg in analysis.state_segments.values()
            if not seg.is_insufficient
        )
        total_cells = len(analysis.state_segments)

        if sufficient_cells >= 3 and analysis.segment_coverage >= 0.6:
            return "high"
        elif sufficient_cells >= 1:
            return "medium"
        return "low"

    def _build_findings(self, analysis: StratifiedAnalysisResult) -> dict:
        """Build structured findings dict."""
        findings = {
            "aggregate": {},
            "state_segments": {},
        }

        for variant, metrics in analysis.aggregate_metrics.items():
            findings["aggregate"][variant] = {
                "action_rate": metrics.action_rate,
                "ci": [metrics.action_rate_ci_lower, metrics.action_rate_ci_upper],
                "sample_size": metrics.sample_size,
            }

        for state_label, segment in analysis.state_segments.items():
            if segment.is_insufficient:
                findings["state_segments"][state_label] = {"is_insufficient": True}
                continue
            findings["state_segments"][state_label] = {}
            for variant, metrics in segment.variants.items():
                findings["state_segments"][state_label][variant] = {
                    "action_rate": metrics.action_rate,
                    "ci": [metrics.action_rate_ci_lower, metrics.action_rate_ci_upper],
                    "sample_size": metrics.sample_size,
                }

        return findings

    def _build_sample_sizes(self, analysis: StratifiedAnalysisResult) -> dict:
        """Build sample size summary."""
        sizes = {}
        for variant, metrics in analysis.aggregate_metrics.items():
            sizes[variant] = metrics.sample_size
        return sizes

    def _render_markdown(
        self,
        definition: ExperimentDefinition,
        analysis: StratifiedAnalysisResult,
        insight_type: str,
    ) -> str:
        """Render human-readable markdown report."""
        lines = [
            f"# Behavioral Learning Report: {definition.name}",
            "",
            f"**Experiment ID:** `{definition.experiment_id}`",
            f"**Dimension:** {definition.dimension}",
            f"**Hypothesis:** {definition.hypothesis}",
            f"**Status:** {definition.status}",
            "",
            "---",
            "",
            "## Aggregate Results",
            "",
        ]

        # Aggregate table
        variants = sorted(
            analysis.aggregate_metrics.values(),
            key=lambda v: v.action_rate,
            reverse=True,
        )
        lines.append("| Variant | N | Action Rate | 95% CI |")
        lines.append("|---------|---|-------------|--------|")
        for v in variants:
            ci = _format_ci(v.action_rate_ci_lower, v.action_rate_ci_upper)
            lines.append(
                f"| {v.variant_name} | {v.sample_size} "
                f"| {v.action_rate:.1%} | {ci} |"
            )

        lines.extend(["", "---", "", "## State-Stratified Results", ""])

        # State-stratified table
        insufficient_count = 0
        for state_label, segment in sorted(analysis.state_segments.items()):
            if segment.is_insufficient:
                insufficient_count += 1
                lines.append(f"### {state_label} — Insufficient Data")
                lines.append("")
                continue

            lines.append(f"### {state_label}")
            lines.append("")
            lines.append("| Variant | N | Action Rate | 95% CI |")
            lines.append("|---------|---|-------------|--------|")
            for v in segment.variants.values():
                ci = _format_ci(v.action_rate_ci_lower, v.action_rate_ci_upper)
                lines.append(
                    f"| {v.variant_name} | {v.sample_size} "
                    f"| {v.action_rate:.1%} | {ci} |"
                )
            lines.append("")

        # Key findings
        lines.extend(["---", "", "## Key Findings", ""])

        if insight_type == "variant_winner":
            best = variants[0]
            lines.append(
                f"- The **{best.variant_name}** variant was associated with "
                f"higher action initiation ({best.action_rate:.1%}) compared to "
                f"other variants."
            )
        elif insight_type == "state_interaction":
            lines.append(
                "- Different variants were associated with different outcomes "
                "across behavioral states — a state interaction was observed."
            )
        elif insight_type == "no_signal":
            lines.append(
                "- No statistically distinguishable difference was observed "
                "between variants."
            )
        elif insight_type == "insufficient_data":
            lines.append(
                "- Insufficient data to draw conclusions. "
                "Continue the experiment or increase sample size."
            )

        # Confidence
        lines.extend(["", "---", "", "## Confidence Assessment", ""])
        if analysis.has_sufficient_data:
            covered = sum(
                1 for seg in analysis.state_segments.values()
                if not seg.is_insufficient
            )
            total = len(analysis.state_segments)
            lines.append(
                f"- State segments with sufficient data: {covered}/{total}"
            )
            lines.append(
                f"- Total users in analysis: {analysis.total_users}"
            )
        else:
            lines.append("- Insufficient data for confident assessment.")

        # Limitations
        lines.extend(["", "---", "", "## Limitations", ""])
        lines.append(
            "- This report uses observational data, not controlled experiments. "
            "Findings are **associated with** observed outcomes, not causal."
        )
        if insufficient_count > 0:
            lines.append(
                f"- {insufficient_count} state segments had insufficient data "
                f"and were excluded from analysis."
            )
        lines.append(
            "- Confidence intervals reflect statistical uncertainty. "
            "Overlapping intervals do not prove equivalence."
        )

        # Governance
        lines.extend([
            "", "---", "",
            "## Governance Recommendation",
            "",
            "This report requires governance review before any action. "
            "Findings should be interpreted alongside domain expertise "
            "about user emotional states and intervention ethics.",
        ])

        return "\n".join(lines)

    async def _get_definition(self, experiment_id: str) -> ExperimentDefinition | None:
        result = await self.db.execute(
            select(ExperimentDefinition).where(
                ExperimentDefinition.experiment_id == experiment_id
            )
        )
        return result.scalar_one_or_none()
