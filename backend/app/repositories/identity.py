"""Repository for Identity, DeviceIdentity, and RuntimeSession."""

import uuid
from datetime import datetime, timezone, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.identity.identity import Identity
from app.models.identity.device_identity import DeviceIdentity
from app.models.identity.runtime_session import RuntimeSession


class IdentityRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_identity_by_device_id(
        self, device_id: uuid.UUID
    ) -> Identity | None:
        """Resolve a device_id to its Identity."""
        result = await self.db.execute(
            select(Identity)
            .join(DeviceIdentity, DeviceIdentity.identity_id == Identity.id)
            .where(DeviceIdentity.device_id == device_id)
        )
        return result.scalar_one_or_none()

    async def create_identity_with_device(
        self,
        user_id: int,
        device_id: uuid.UUID,
        platform: str | None = None,
    ) -> Identity:
        """Create a new Identity and bind a DeviceIdentity to it."""
        identity = Identity(
            identity_type="anonymous",
            user_id=user_id,
            state="active",
        )
        self.db.add(identity)
        await self.db.flush()

        device = DeviceIdentity(
            device_id=device_id,
            identity_id=identity.id,
            platform=platform,
        )
        self.db.add(device)
        await self.db.flush()

        return identity

    async def bind_device(
        self,
        identity_id: int,
        device_id: uuid.UUID,
        platform: str | None = None,
    ) -> DeviceIdentity:
        """Bind a new device to an existing identity."""
        device = DeviceIdentity(
            device_id=device_id,
            identity_id=identity_id,
            platform=platform,
        )
        self.db.add(device)
        await self.db.flush()
        return device

    async def update_device_last_seen(self, device_id: uuid.UUID) -> None:
        """Update last_seen_at for a device."""
        await self.db.execute(
            update(DeviceIdentity)
            .where(DeviceIdentity.device_id == device_id)
            .values(last_seen_at=datetime.now(timezone.utc))
        )
        await self.db.flush()

    async def get_active_runtime_session(
        self, identity_id: int
    ) -> RuntimeSession | None:
        """Get the active RuntimeSession for an identity."""
        result = await self.db.execute(
            select(RuntimeSession).where(
                RuntimeSession.identity_id == identity_id,
                RuntimeSession.is_active == True,  # noqa: E712
            )
        )
        return result.scalar_one_or_none()

    async def create_runtime_session(
        self, identity_id: int
    ) -> RuntimeSession:
        """Create a new active RuntimeSession."""
        session = RuntimeSession(
            identity_id=identity_id,
            is_active=True,
        )
        self.db.add(session)
        await self.db.flush()
        return session

    async def close_runtime_session(self, session_id: int) -> None:
        """Close a RuntimeSession (set is_active=False)."""
        await self.db.execute(
            update(RuntimeSession)
            .where(RuntimeSession.id == session_id)
            .values(is_active=False)
        )
        await self.db.flush()
