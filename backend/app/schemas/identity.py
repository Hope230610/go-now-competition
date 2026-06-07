"""Pydantic schemas for Identity API."""

import uuid
from pydantic import BaseModel, Field


class DeviceRegisterRequest(BaseModel):
    device_id: uuid.UUID
    platform: str | None = Field(None, description="Platform: ios | android | web")


class DeviceRegisterResponse(BaseModel):
    identity_id: int
    user_id: int
