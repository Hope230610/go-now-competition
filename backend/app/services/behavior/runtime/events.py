"""RuntimeEvent — typed event model for kernel-internal event dispatch."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field


class RuntimeEvent(BaseModel):
    """Event processed by the BehaviorRuntimeKernel.

    Used for kernel-internal and scheduler-internal events.
    NOT used for frontend events (those go through event-backbone endpoint).
    """

    event_type: str
    user_id: int
    action_session_id: str | None = None
    emotion_session_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    source: Literal["frontend", "scheduler", "kernel", "governance"] = "kernel"
