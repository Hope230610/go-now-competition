"""Identity service — device registration and identity management."""

from __future__ import annotations

import uuid

import structlog
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User
from app.repositories.identity import IdentityRepository
from app.schemas.identity import DeviceRegisterResponse

logger = structlog.get_logger(__name__)


async def register_device(
    db: AsyncSession,
    device_id: uuid.UUID,
    platform: str | None = None,
) -> DeviceRegisterResponse:
    """Register a device and bind it to an identity.

    If device already exists, returns existing identity.
    If new device, creates User + Identity + DeviceIdentity.
    """
    repo = IdentityRepository(db)

    # Check if device already registered
    identity = await repo.get_identity_by_device_id(device_id)
    if identity:
        await repo.update_device_last_seen(device_id)
        return DeviceRegisterResponse(
            identity_id=identity.id,
            user_id=identity.user_id,
        )

    # Create new User
    user = User(nickname="anonymous", is_active=True)
    db.add(user)
    await db.flush()

    # Create Identity + DeviceIdentity
    # Race condition: another concurrent request may have registered this
    # device between our check and this INSERT. Catch the IntegrityError
    # and return the existing identity instead of crashing.
    try:
        identity = await repo.create_identity_with_device(
            user_id=user.id,
            device_id=device_id,
            platform=platform,
        )
    except IntegrityError:
        await db.rollback()
        identity = await repo.get_identity_by_device_id(device_id)
        if identity is None:
            raise
        await repo.update_device_last_seen(device_id)
        return DeviceRegisterResponse(
            identity_id=identity.id,
            user_id=identity.user_id,
        )

    logger.info("identity.device.registered", identity_id=identity.id, user_id=user.id)

    return DeviceRegisterResponse(
        identity_id=identity.id,
        user_id=user.id,
    )
