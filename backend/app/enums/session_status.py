"""Session status enum — state machine for EmotionSession lifecycle."""

import enum


class SessionStatus(str, enum.Enum):
    """Tracks the lifecycle state of an EmotionSession.

    State machine:
        created → analyzing → reasoning → generating → completed
                                                         ↘ failed

    Uses str enum for PostgreSQL ENUM compatibility and JSON serialization.
    """

    CREATED = "created"
    ANALYZING = "analyzing"
    REASONING = "reasoning"
    GENERATING = "generating"
    COMPLETED = "completed"
    FAILED = "failed"

    # P2: Behavioral loop states
    ACTIVE = "active"
    FEEDBACK_PENDING = "feedback_pending"
    CLOSED = "closed"
