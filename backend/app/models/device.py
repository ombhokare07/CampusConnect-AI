import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, Boolean, DateTime, Integer
from app.core.database import Base
from app.models.base import GUID


class AndroidDevice(Base):
    __tablename__ = "android_devices"

    id = Column(GUID, primary_key=True, default=uuid.uuid4)
    device_id = Column(String(100), unique=True, index=True, nullable=False)
    device_name = Column(String(150), nullable=False)
    # Stores a bcrypt hash. The raw device token is returned once during
    # provisioning/rotation and is never persisted or returned by status APIs.
    auth_token = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    last_sync_at = Column(DateTime(timezone=True), nullable=True)
    app_version = Column(String(30), nullable=True)
    battery_level = Column(Integer, nullable=True)
    last_heartbeat_at = Column(DateTime(timezone=True), nullable=True)
    last_sync_status = Column(String(30), default="never", nullable=False)
    last_sync_error = Column(Text, nullable=True)
    messages_uploaded = Column(Integer, default=0, nullable=False)
    failed_sync_count = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
