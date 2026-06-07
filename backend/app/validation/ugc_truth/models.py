"""UGC truth set data models."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.services.ugc.models import UGCFeatureVector


class UGCTruthEntry(BaseModel):
    """A human-annotated ground truth entry for UGC extraction validation."""

    poi_id: str = Field(description="Place identifier")
    poi_name: str = Field(description="Place name")
    poi_category: str = Field(description="Category: cafe, park, restaurant, bookstore, museum, spa")
    reviews: list[str] = Field(min_length=3, max_length=10, description="Raw review texts")
    ground_truth: UGCFeatureVector = Field(description="Human-annotated ground truth scores")
    annotator_count: int = Field(default=3, ge=1, description="Number of annotators")
    inter_annotator_agreement: float = Field(
        default=0.8, ge=0.0, le=1.0,
        description="Cohen's Kappa or Fleiss' Kappa",
    )
