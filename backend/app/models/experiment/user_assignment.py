"""UserAssignment entity — deterministic user-to-variant mapping."""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import IDMixin


class UserAssignment(Base, IDMixin):
    """UserAssignment — maps a user to an experiment variant.

    Assignment is deterministic: hash(user_id) % 100 determines the variant bucket.
    Once assigned, a user keeps the same variant across all sessions (consistency: true).
    """

    __tablename__ = "user_assignments"

    __table_args__ = (
        UniqueConstraint("public_id", name="uq_user_assignments_public_id"),
        UniqueConstraint(
            "user_id", "experiment_config_id",
            name="uq_user_assignments_user_experiment",
        ),
        Index("idx_user_assignments_user", "user_id"),
        Index("idx_user_assignments_experiment", "experiment_config_id"),
        {"comment": "Deterministic user-to-variant assignment for A/B experiments"},
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        comment="Assigned user ID",
    )
    experiment_config_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("experiment_configs.id", ondelete="CASCADE"),
        nullable=False,
        comment="Reference to experiment configuration",
    )
    variant: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="Assigned variant name (e.g. Control, ToneShift)",
    )
    hash_bucket: Mapped[int] = mapped_column(
        nullable=False,
        comment="Hash bucket used for assignment (0-99)",
    )
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        comment="When the assignment was created",
    )

    # --- Relationships ---

    experiment_config: Mapped["ExperimentConfig"] = relationship(
        "ExperimentConfig",
        lazy="select",
    )

    def __repr__(self) -> str:
        return (
            f"<UserAssignment user={self.user_id} "
            f"variant={self.variant!r} "
            f"bucket={self.hash_bucket}>"
        )
