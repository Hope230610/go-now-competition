"""Mixin providing auto-generated primary key and public UUID."""

import uuid

from sqlalchemy import BigInteger
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column


class IDMixin:
    """Provides id (BIGSERIAL) and public_id (UUIDv4) columns.

    Every entity inherits this mixin to ensure:
    - id: internal primary key for optimal B-Tree indexing and JOIN performance
    - public_id: externally-facing UUID for API exposure and distributed uniqueness

    Note: the public_id UNIQUE constraint must be declared in each model's
    __table_args__ explicitly (e.g. UniqueConstraint("public_id", name="uq_{table}_public_id")).
    Mixins cannot define __table_args__ because Python's MRO replaces
    the value when the consuming class defines its own __table_args__.
    """

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )
    public_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        default=uuid.uuid4,
        nullable=False,
        comment="Public-facing UUID for API and external references",
    )
