"""Request-scoped context variables for trace propagation.

Per observability_governance.md §4:
- ContextVars are set once at request start, never modified during request
- ContextVars survive await boundaries without explicit parameter passing
- ContextVars are request-scoped — different requests get different values
"""

from __future__ import annotations

from contextvars import ContextVar
from typing import Generator
from contextlib import contextmanager

trace_id_var: ContextVar[str | None] = ContextVar("trace_id", default=None)
session_id_var: ContextVar[str | None] = ContextVar("session_id", default=None)
spec_version_var: ContextVar[str | None] = ContextVar("spec_version", default=None)


@contextmanager
def request_scope(
    *,
    trace_id: str,
    session_id: str | None = None,
    spec_version: str = "v1",
) -> Generator[None, None, None]:
    """Set request-scoped ContextVars for the duration of this context.

    Usage in middleware:
        with request_scope(trace_id=..., session_id=...):
            response = await call_next(request)
    """
    trace_token = trace_id_var.set(trace_id)
    session_token = session_id_var.set(session_id)
    spec_token = spec_version_var.set(spec_version)
    try:
        yield
    finally:
        trace_id_var.reset(trace_token)
        session_id_var.reset(session_token)
        spec_version_var.reset(spec_token)
