"""Mixin for providing trace correlation columns."""

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column


class TraceMixin:
    """Provides trace_id, correlation_id, request_id, and source columns.

    Enables full AI recommendation chain auditing:
    - trace_id: unique per request, 贯穿整个推荐链路
    - correlation_id: links related events across async boundaries
    - request_id: HTTP request identifier
    - source: origin of the request (api / webhook / cron)

    Note: the idx_{table}_trace_id index must be declared in each model's
    __table_args__ explicitly.
    """

    trace_id: Mapped[str] = mapped_column(
        String(36),
        nullable=False,
        comment="Unique request-level trace identifier",
    )
    correlation_id: Mapped[str | None] = mapped_column(
        String(36),
        nullable=True,
        comment="Cross-service correlation identifier",
    )
    request_id: Mapped[str | None] = mapped_column(
        String(36),
        nullable=True,
        comment="HTTP request identifier",
    )
    source: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        server_default="api",
        comment="Request origin: api / webhook / cron",
    )
