"""Identity resolution — resolves device_id to identity context.

Read-only. No DB writes. All mutations happen in service layer.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.identity.identity import Identity
from app.models.identity.runtime_session import RuntimeSession
from app.repositories.identity import IdentityRepository

logger = structlog.get_logger(__name__)

RUNTIME_SESSION_IDLE_MINUTES = 60


@dataclass
class IdentityContext:
    """Resolved identity context for a request."""
    identity: Identity
    user_id: int
    runtime_session: RuntimeSession | None = None


async def resolve_identity_context(
    db: AsyncSession,
    device_id: uuid.UUID,
) -> IdentityContext | None:
    """Resolve a device_id to an IdentityContext.

    Read-only operation. Returns None if device not found.
    Does NOT create or update any records.
    """
    repo = IdentityRepository(db)

    identity = await repo.get_identity_by_device_id(device_id)
    if identity is None:
        return None

    # Find active RuntimeSession
    runtime_session = await repo.get_active_runtime_session(identity.id)

    return IdentityContext(
        identity=identity,
        user_id=identity.user_id,
        runtime_session=runtime_session,
    )
