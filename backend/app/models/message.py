import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, DateTime, ForeignKey
from app.core.database import Base
from app.models.base import GUID


class OriginalMessage(Base):
    __tablename__ = "original_messages"

    id = Column(GUID, primary_key=True, default=uuid.uuid4)
    source_id = Column(GUID, ForeignKey("message_sources.id"), nullable=True)
    source_type = Column(String(50), nullable=False)
    source_name = Column(String(255), nullable=False)
    message_text = Column(Text, nullable=False)
    sender = Column(String(150), nullable=True)
    raw_timestamp = Column(DateTime(timezone=True), nullable=True)
    received_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True, nullable=False)
    device_id = Column(GUID, ForeignKey("android_devices.id"), nullable=True)
    message_hash = Column(String(64), index=True, nullable=False)  # SHA-256 for deduplication
    external_message_id = Column(String(255), nullable=True)
