"""SceneResolutionLog — 场景解析审计日志。

Records every scene resolution decision for analytics and rule tuning.
Immutable: append-only, never modified or deleted.
"""

from __future__ import annotations

from sqlalchemy import BigInteger, Boolean, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import IDMixin, ImmutableMixin


class SceneResolutionLog(Base, IDMixin, ImmutableMixin):
    """SceneResolutionLog — audit trail for scene resolution decisions.

    Captures input emotion tags, matched rules, output candidates,
    and flags low-confidence resolutions for monitoring.
    """

    __tablename__ = "scene_resolution_logs"

    __table_args__ = (
        Index("idx_scene_resolution_logs_session", "session_id"),
        Index("idx_scene_resolution_logs_low_confidence", "low_confidence"),
        {"comment": "Audit trail for scene resolution decisions"},
    )

    session_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("emotion_sessions.id", ondelete="CASCADE"),
        nullable=False,
        comment="FK to emotion_sessions",
    )
    input_tags: Mapped[list] = mapped_column(
        JSONB, nullable=False, default=list,
        comment="Input emotion tags with intensities",
    )
    input_confidence: Mapped[float | None] = mapped_column(
        String(10), nullable=True,
        comment="Emotion analysis confidence level",
    )
    matched_rules: Mapped[list] = mapped_column(
        JSONB, nullable=False, default=list,
        comment="Rules that matched during resolution",
    )
    output_candidates: Mapped[list] = mapped_column(
        JSONB, nullable=False, default=list,
        comment="Ranked scene candidates with scores",
    )
    top_scene_id: Mapped[str | None] = mapped_column(
        String(50), nullable=True,
        comment="Selected top scene identifier",
    )
    top_confidence: Mapped[float | None] = mapped_column(
        String(10), nullable=True,
        comment="Confidence of top scene candidate",
    )
    low_confidence: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False,
        comment="True if top candidate confidence < 0.3",
    )

    def __repr__(self) -> str:
        return (
            f"<SceneResolutionLog session={self.session_id} "
            f"top={self.top_scene_id!r} low_conf={self.low_confidence}>"
        )
