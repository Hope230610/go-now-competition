"""VariantAssignment — deterministic user-to-variant assignment record."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.mixins import IDMixin, ImmutableMixin


class VariantAssignment(Base, IDMixin, ImmutableMixin):
    """Immutable record of a user's assignment to an experiment variant.

    Assignment is deterministic: SHA256(user_id + experiment_id) % 100.
    Once created, an assignment is never modified or deleted within the experiment.
    """

    __tablename__ = "variant_assignments"

    __table_args__ = (
        UniqueConstraint("public_id", name="uq_variant_assignments_public_id"),
        UniqueConstraint(
            "user_id",
            "experiment_definition_id",
            name="uq_variant_assignments_user_experiment",
        ),
        Index("idx_variant_assignments_user", "user_id"),
        Index("idx_variant_assignments_experiment", "experiment_definition_id"),
        {"comment": "Deterministic user-to-variant assignments for behavioral experiments"},
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        comment="User ID",
    )
    experiment_definition_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("experiment_definitions.id", ondelete="CASCADE"),
        nullable=False,
        comment="FK to experiment definition",
    )
    variant_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Assigned variant name",
    )
    hash_bucket: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Hash bucket (0-99) used for assignment",
    )
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        comment="Timestamp of assignment",
    )

    def __repr__(self) -> str:
        return (
            f"<VariantAssignment id={self.id} "
            f"user_id={self.user_id} "
            f"variant={self.variant_name!r} "
            f"bucket={self.hash_bucket}>"
        )
