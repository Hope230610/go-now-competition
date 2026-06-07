"""OutcomePreferenceBridge — feeds outcome scores to longitudinal preferences.

Translates outcome evaluations into evidence for preference signals.
No individual-type effectiveness ranking — only aggregate weight adjustments.

Governance: no causal claims. Outcome scores provide "associated with"
evidence, not "caused by" proof.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class PreferenceEvidence:
    """Evidence extracted from an outcome evaluation for preference signals."""
    signal_key: str
    evidence_value: float  # 0.0-1.0
    evidence_weight: float  # strength of evidence
    source_recommendation_id: int


def extract_preference_evidence(
    recommendation_id: int,
    environment_type: str | None,
    activity_type: str | None,
    outcome_score: float,
    evaluation_confidence: float,
) -> list[PreferenceEvidence]:
    """Extract preference evidence from an outcome evaluation.

    Args:
        recommendation_id: the recommendation ID
        environment_type: environment type (e.g., "outdoor", "indoor")
        activity_type: activity type (e.g., "walking", "cafe")
        outcome_score: computed outcome score
        evaluation_confidence: confidence in the evaluation

    Returns:
        List of PreferenceEvidence for the longitudinal preference system
    """
    evidence: list[PreferenceEvidence] = []

    if not environment_type and not activity_type:
        return evidence

    # Map environment types to signal keys
    env_signal_map = {
        "outdoor": "outdoor_affinity",
        "indoor": "indoor_affinity",
        "quiet": "quiet_space_affinity",
        "social": "social_space_affinity",
        "nature": "nature_affinity",
    }

    # Map activity types to signal keys
    activity_signal_map = {
        "walking": "walking_recovery",
        "coffee": "coffee_recovery",
        "solitude": "solitude_recovery",
        "ambient": "ambient_recovery",
    }

    # Normalize outcome score to 0.0-1.0 evidence value
    # outcome_score ranges from roughly -1.0 to 1.0
    evidence_value = max(0.0, min(1.0, (outcome_score + 1.0) / 2.0))

    if environment_type and environment_type in env_signal_map:
        evidence.append(PreferenceEvidence(
            signal_key=env_signal_map[environment_type],
            evidence_value=evidence_value,
            evidence_weight=evaluation_confidence,
            source_recommendation_id=recommendation_id,
        ))

    if activity_type and activity_type in activity_signal_map:
        evidence.append(PreferenceEvidence(
            signal_key=activity_signal_map[activity_type],
            evidence_value=evidence_value,
            evidence_weight=evaluation_confidence,
            source_recommendation_id=recommendation_id,
        ))

    return evidence
