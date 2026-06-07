"""Device registration API — POST /device/register."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_async_session
from app.schemas.identity import DeviceRegisterRequest, DeviceRegisterResponse
from app.services.identity import register_device

router = APIRouter()


@router.post("/register", response_model=DeviceRegisterResponse)
async def device_register(
    body: DeviceRegisterRequest,
    db: AsyncSession = Depends(get_async_session),
):
    """Register a device and bind it to an identity.

    First call: creates User + Identity + DeviceIdentity.
    Subsequent calls: returns existing identity, updates last_seen_at.
    """
    return await register_device(db, body.device_id, body.platform)
