from typing import Optional
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class DeviceRegisterRequest(BaseModel):
    device_name: str = Field(..., max_length=150)
    app_version: Optional[str] = None


class DeviceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    device_id: str
    device_name: str
    is_active: bool
    last_sync_at: Optional[datetime] = None
    app_version: Optional[str] = None
    battery_level: Optional[int] = None
    last_heartbeat_at: Optional[datetime] = None
    last_sync_status: str
    last_sync_error: Optional[str] = None
    messages_uploaded: int
    failed_sync_count: int
    created_at: datetime



class DeviceHeartbeat(BaseModel):
    battery_level: Optional[int] = None
    app_version: Optional[str] = None
    pending_messages: int = Field(default=0, ge=0)
    received_count: int = Field(default=0, ge=0)
    uploaded_count: int = Field(default=0, ge=0)
    failed_sync_count: int = Field(default=0, ge=0)


class DeviceProvisionResponse(BaseModel):
    """The credential is intentionally returned only by provision/rotate calls."""

    device: DeviceResponse
    device_token: str
