"""Benchmark case data models."""

from __future__ import annotations

from pydantic import BaseModel, Field


class BenchmarkConstraints(BaseModel):
    """Constraints for a benchmark case."""

    budget_yuan: int | None = Field(default=None, ge=0, le=1000)
    duration_minutes: int | None = Field(default=None, ge=30, le=480)
    queue_tolerance: str | None = Field(default=None)
    walking_preference: str | None = Field(default=None)
    companions: str | None = Field(default=None)
    weather: str | None = Field(default=None)


class ExpectedOutput(BaseModel):
    """Expected output characteristics for validation."""

    min_stops: int = Field(default=2, ge=1)
    max_stops: int = Field(default=5, ge=1)
    required_scene_types: list[str] = Field(default_factory=list)
    forbidden_scene_types: list[str] = Field(default_factory=list)
    min_emotion_fit_score: float = Field(default=0.5, ge=0.0, le=1.0)


class BenchmarkCase(BaseModel):
    """A standardized test case for route quality evaluation."""

    id: str = Field(description="Unique case identifier, format SCENE-NNN")
    scene_type: str = Field(
        description="One of: post_work_stress, date_night, solo_relax, tourist_explore, rainy_day",
    )
    user_input: str = Field(description="Natural language user description (Chinese)")
    emotion_tag: str = Field(description="Primary emotion label")
    constraints: BenchmarkConstraints = Field(default_factory=BenchmarkConstraints)
    expected_output: ExpectedOutput = Field(default_factory=ExpectedOutput)
    difficulty: str = Field(
        default="medium",
        description="One of: easy, medium, hard",
    )


class CaseNotFoundError(Exception):
    """Raised when a benchmark case ID is not found."""

    def __init__(self, case_id: str) -> None:
        self.case_id = case_id
        super().__init__(f"Benchmark case not found: {case_id}")
