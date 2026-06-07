"""Pydantic schemas for behavioral experiment runtime v1."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, field_validator


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------

class DimensionVariantCreate(BaseModel):
    """Schema for creating a dimension variant within an experiment."""

    variant_name: str = Field(..., max_length=100, description="Variant identifier")
    variant_value: str = Field(..., max_length=100, description="Dimension-specific value")
    parameter_overrides: dict = Field(
        ...,
        description="Intervention dial parameter overrides",
    )
    is_control: bool = Field(False, description="Whether this is the control variant")
    description: str | None = Field(None, max_length=500)


class ExperimentDefinitionCreate(BaseModel):
    """Schema for creating a new behavioral experiment."""

    experiment_id: str = Field(
        ...,
        max_length=100,
        description="Unique experiment identifier (e.g. exp_empathy_001)",
    )
    name: str = Field(..., max_length=200, description="Human-readable name")
    hypothesis: str = Field(..., description="What this experiment aims to validate")
    dimension: str = Field(
        ...,
        description="Intervention dimension from the taxonomy",
    )
    start_date: datetime
    end_date: datetime
    min_sample_size: int = Field(30, ge=10, le=1000)
    variants: list[DimensionVariantCreate] = Field(
        ...,
        min_length=2,
        description="At least 2 variants required, exactly 1 must be is_control",
    )
    created_by: str | None = Field(None, max_length=100)

    @field_validator("variants")
    @classmethod
    def validate_control_variant(cls, v: list[DimensionVariantCreate]) -> list[DimensionVariantCreate]:
        control_count = sum(1 for var in v if var.is_control)
        if control_count != 1:
            raise ValueError(
                f"Exactly 1 control variant required, got {control_count}"
            )
        return v

    @field_validator("end_date")
    @classmethod
    def validate_end_after_start(cls, v: datetime, info) -> datetime:
        start = info.data.get("start_date")
        if start and v <= start:
            raise ValueError("end_date must be after start_date")
        return v


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------

class DimensionVariantResponse(BaseModel):
    """Response schema for a dimension variant."""

    id: int
    variant_name: str
    variant_value: str
    parameter_overrides: dict
    is_control: bool
    description: str | None


class ExperimentDefinitionResponse(BaseModel):
    """Response schema for an experiment definition."""

    id: int
    experiment_id: str
    name: str
    hypothesis: str
    dimension: str
    start_date: datetime
    end_date: datetime
    min_sample_size: int
    status: str
    created_by: str | None
    variants: list[DimensionVariantResponse] = Field(default_factory=list)
    created_at: datetime

    model_config = {"from_attributes": True}


class ExperimentLifecycleResponse(BaseModel):
    """Response schema for experiment lifecycle transitions."""

    experiment_id: str
    previous_status: str
    new_status: str
    transitioned_at: datetime


class VariantAssignmentResponse(BaseModel):
    """Response schema for a variant assignment."""

    experiment_id: str
    variant_name: str
    dimension: str
    dimension_value: str | None = None


class ExposureRecordResponse(BaseModel):
    """Response schema for an exposure record."""

    id: int
    session_id: int
    variant_name: str
    applied_parameters: dict
    behavioral_state_snapshot: dict
    policy_applied: str
    pipeline_outcome: str
    created_at: datetime

    model_config = {"from_attributes": True}


class AttributionRecordResponse(BaseModel):
    """Response schema for an attribution record."""

    id: int
    exposure_record_id: int
    outcome_evaluation_record_id: int
    variant_name: str
    dimension: str
    evaluation_window: str
    attribution_confidence: float
    is_low_confidence: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class LearningInsightResponse(BaseModel):
    """Response schema for a learning insight."""

    id: int
    experiment_id: str
    insight_type: str
    dimension: str
    findings: dict
    confidence_level: str
    sample_sizes: dict
    report_markdown: str | None
    review_status: str
    review_reason: str | None
    reviewed_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class InsightReviewRequest(BaseModel):
    """Request schema for governance review of a learning insight."""

    action: str = Field(
        ...,
        pattern="^(approve|reject)$",
        description="Review action: approve or reject",
    )
    reason: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        description="Reason for the review decision",
    )


class ExperimentStatusResponse(BaseModel):
    """Response schema for experiment status query."""

    experiment_id: str
    name: str
    dimension: str
    status: str
    variant_counts: dict[str, int] = Field(default_factory=dict)
    min_sample_size: int
    start_date: datetime
    end_date: datetime
