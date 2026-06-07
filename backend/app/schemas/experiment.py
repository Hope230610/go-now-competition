"""Pydantic schemas for Experiment API responses."""

from pydantic import BaseModel, Field


class ExperimentStatusResponse(BaseModel):
    """Response for experiment status endpoint."""
    active: bool
    experiment_id: str | None = None
    name: str | None = None
    hypothesis: str | None = None
    variants: list[dict] = Field(default_factory=list)
    min_sample_size: int = 20
    assignment_counts: dict[str, int] = Field(default_factory=dict)
    metrics: dict[str, dict] = Field(default_factory=dict)
