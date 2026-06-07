"""TypedDict definitions for JSONB columns — InteractionLog."""

from typing import TypedDict


class InteractionEventData(TypedDict, total=False):
    """Schema for InteractionLog.event_data JSONB field.

    Flexible event payload that varies by event_type.
    """

    entity_id: int
    entity_type: str
    action: str
    previous_state: str
    new_state: str
    duration_ms: int
    error_message: str
    metadata: dict
