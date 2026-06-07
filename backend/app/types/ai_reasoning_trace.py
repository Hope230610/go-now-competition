"""TypedDict definitions for JSONB columns — AIReasoningTrace."""

from typing import TypedDict


class ReasoningInputPayload(TypedDict, total=False):
    """Schema for AIReasoningTrace.input_payload JSONB field.

    Complete snapshot of inputs sent to the AI reasoning pipeline.
    Stored for exact reproducibility of any recommendation.
    """

    emotion_analysis_id: int
    emotion_analysis_snapshot: dict
    scenario_id: int
    scenario_snapshot: dict
    prompt_version_id: int
    prompt_text_snapshot: str
    place_candidates: list[dict]
    user_preferences: dict | None
    model_name: str
    model_parameters: dict


class ReasoningOutputPayload(TypedDict, total=False):
    """Schema for AIReasoningTrace.output_payload JSONB field.

    Complete snapshot of AI output before post-processing.
    """

    raw_llm_response: str
    parsed_recommendations: list[dict]
    motivation_message: str
    token_usage_prompt: int
    token_usage_completion: int
    token_usage_total: int
    finish_reason: str
    model_version: str
