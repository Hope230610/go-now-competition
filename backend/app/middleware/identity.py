"""Identity middleware — resolves device_id to identity context.

Read-only middleware. Injects identity context into request.state.
Returns 401 if device_id is missing or unknown.
"""

from __future__ import annotations

import uuid

import structlog
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.core.identity import resolve_identity_context
from app.db.session import AsyncSessionLocal

logger = structlog.get_logger(__name__)

# Paths that don't require identity
_EXEMPT_PATHS = {"/health", "/docs", "/openapi.json"}
_EXEMPT_PREFIXES = ("/docs", "/redoc", "/api/v1/device/")


class IdentityMiddleware(BaseHTTPMiddleware):
    """Resolve X-Device-ID header to identity context.

    Injects into request.state:
      - identity: Identity model
      - user_id: int
      - runtime_session: RuntimeSession | None
    """

    async def dispatch(self, request: Request, call_next):
        # Skip exempt paths
        path = request.url.path
        if path in _EXEMPT_PATHS or any(path.startswith(p) for p in _EXEMPT_PREFIXES):
            return await call_next(request)

        # Skip OPTIONS (CORS preflight)
        if request.method == "OPTIONS":
            return await call_next(request)

        # Extract device_id from header
        device_id_str = request.headers.get("X-Device-ID")
        if not device_id_str:
            return JSONResponse(
                status_code=401,
                content={"error": {"code": "MISSING_DEVICE_ID", "message": "X-Device-ID header required"}},
            )

        try:
            device_id = uuid.UUID(device_id_str)
        except ValueError:
            return JSONResponse(
                status_code=401,
                content={"error": {"code": "INVALID_DEVICE_ID", "message": "Invalid X-Device-ID format"}},
            )

        # Resolve identity (read-only DB query)
        async with AsyncSessionLocal() as db:
            try:
                ctx = await resolve_identity_context(db, device_id)
            except Exception as e:
                logger.warning("identity.resolution.failed", error=str(e))
                return JSONResponse(
                    status_code=401,
                    content={"error": {"code": "IDENTITY_RESOLUTION_FAILED", "message": "Could not resolve identity"}},
                )

        if ctx is None:
            return JSONResponse(
                status_code=401,
                content={"error": {"code": "UNKNOWN_DEVICE", "message": "Device not registered"}},
            )

        # Inject into request.state
        request.state.identity = ctx.identity
        request.state.user_id = ctx.user_id
        request.state.runtime_session = ctx.runtime_session
        request.state.device_id = device_id_str

        return await call_next(request)
