"""AB testing data models."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ABTestConfig(BaseModel):
    """Configuration for an AB test."""

    test_id: str
    name: str
    description: str = ""
    baseline_pipeline: str = Field(
        description="One of: scene_recommendation, v1_route, v2_route_optimizer",
    )
    treatment_pipeline: str = Field(
        description="One of: v1_route, v2_route_optimizer",
    )
    benchmark_case_ids: list[str] | str = Field(
        default="all",
        description="List of case IDs or 'all'",
    )
    metrics: list[str] = Field(
        default_factory=lambda: [
            "route_quality_score", "constraint_satisfaction_rate",
            "emotion_fit", "diversity",
        ],
    )

    def model_post_init(self, __context) -> None:
        if self.baseline_pipeline == self.treatment_pipeline:
            raise ValueError("baseline_pipeline and treatment_pipeline must differ")


class MetricStats(BaseModel):
    """Statistics for a single metric."""

    mean: float = 0.0
    std: float = 0.0
    ci_lower: float = 0.0
    ci_upper: float = 0.0


class MetricDelta(BaseModel):
    """Comparison delta for a single metric."""

    delta: float = 0.0
    p_value: float = 1.0
    significant: bool = False
    baseline_stats: MetricStats = Field(default_factory=MetricStats)
    treatment_stats: MetricStats = Field(default_factory=MetricStats)


class ABComparisonReport(BaseModel):
    """Full AB comparison report."""

    test_id: str
    test_name: str
    baseline_pipeline: str
    treatment_pipeline: str
    n_cases: int = 0
    metric_deltas: dict[str, MetricDelta] = Field(default_factory=dict)
    win_counts: dict[str, dict[str, int]] = Field(
        default_factory=dict,
        description="metric -> {wins, ties, losses}",
    )
    per_scene: dict[str, dict[str, float]] = Field(
        default_factory=dict,
        description="scene_type -> metric -> delta",
    )
    recommendation: str = ""
    pipeline_failures: dict[str, int] = Field(
        default_factory=dict,
        description="pipeline -> failure count",
    )
