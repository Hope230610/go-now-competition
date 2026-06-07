"""UGC feature vector data model."""

from __future__ import annotations

from pydantic import BaseModel, Field


class UGCFeatureVector(BaseModel):
    """Structured UGC features extracted from user reviews.

    All scores range 0.0-1.0. Higher values indicate stronger presence
    of the described quality.
    """

    quiet_score: float = Field(
        0.5, ge=0.0, le=1.0,
        description="How quiet/peaceful the venue is",
    )
    crowd_score: float = Field(
        0.5, ge=0.0, le=1.0,
        description="How crowded (higher = more crowded)",
    )
    wait_risk: float = Field(
        0.5, ge=0.0, le=1.0,
        description="Risk of queuing/waiting",
    )
    solo_friendly: float = Field(
        0.5, ge=0.0, le=1.0,
        description="Suitability for solo visitors",
    )
    date_friendly: float = Field(
        0.5, ge=0.0, le=1.0,
        description="Suitability for dates/couples",
    )
    recovery_value: float = Field(
        0.5, ge=0.0, le=1.0,
        description="Emotional recovery potential",
    )
    noise_level: float = Field(
        0.5, ge=0.0, le=1.0,
        description="Noise level (0=silent, 1=very noisy)",
    )

    def to_dict(self) -> dict[str, float]:
        return {
            "quiet_score": self.quiet_score,
            "crowd_score": self.crowd_score,
            "wait_risk": self.wait_risk,
            "solo_friendly": self.solo_friendly,
            "date_friendly": self.date_friendly,
            "recovery_value": self.recovery_value,
            "noise_level": self.noise_level,
        }
