"""Base declarative class and mixins for all SQLAlchemy models."""

from sqlalchemy import MetaData, event
from sqlalchemy.orm import DeclarativeBase

NAMING_CONVENTION = {
    "pk": "pk_%(table_name)s",
    "ix": "ix_%(table_name)s_%(column_0_name)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
}


class Base(DeclarativeBase):
    """Base class for all Go Now database models.

    All models must inherit from this class.
    Provides the declarative registry for SQLAlchemy 2.0 Typed ORM.
    """

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class ImmutableRecordError(RuntimeError):
    """Raised when an UPDATE or DELETE is attempted on an immutable ORM row."""

    def __init__(self, model_name: str, operation: str, pk_value: object) -> None:
        self.model_name = model_name
        self.operation = operation
        self.pk_value = pk_value
        super().__init__(
            f"ImmutableRecordError: {operation} blocked on {model_name} (pk={pk_value}). "
            f"This record is append-only and cannot be modified or deleted."
        )


def _block_update_or_delete(mapper, connection, target):
    """ORM event listener that blocks UPDATE/DELETE on immutable models.

    Attached via ImmutableRecordMixin._setup_listeners().
    Uses mapper-level before_update and before_delete events.
    """
    pk = getattr(target, "id", None)
    model_name = target.__class__.__name__
    raise ImmutableRecordError(model_name, "UPDATE/DELETE", pk)


class ImmutableRecordMixin:
    """Mixin that makes a SQLAlchemy model append-only (INSERT only).

    Blocks UPDATE and DELETE operations at the ORM level by registering
    SQLAlchemy flush listeners. Models inheriting this mixin cannot be
    modified or deleted via the ORM session.

    Usage::

        class MyAuditLog(Base, ImmutableRecordMixin):
            __tablename__ = "my_audit_log"
            ...
    """

    _immutable_registered: bool = False

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        cls._setup_listeners()

    @classmethod
    def _setup_listeners(cls):
        """Register mapper listeners to block UPDATE/DELETE operations."""
        if cls._immutable_registered:
            return
        event.listen(cls, "before_update", _block_update_or_delete)
        event.listen(cls, "before_delete", _block_update_or_delete)
        cls._immutable_registered = True
