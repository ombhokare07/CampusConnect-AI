import uuid
from enum import Enum
from datetime import datetime, timezone
from sqlalchemy import Column, String, Boolean, DateTime, ForeignKey
from app.core.database import Base
from app.models.base import GUID


class IngestionSourceType(str, Enum):
    ANDROID_NOTIFICATION = "android_notification"
    WHATSAPP_CLOUD_API = "whatsapp_cloud_api"
    COLLEGE_ADMIN = "college_admin"
    MANUAL_SUBMISSION = "manual_submission"
    HISTORICAL_IMPORT = "historical_import"
    OCR_UPLOAD = "ocr_upload"


class MessageSource(Base):
    __tablename__ = "message_sources"

    id = Column(GUID, primary_key=True, default=uuid.uuid4)
    source_type = Column(String(50), nullable=False)
    source_name = Column(String(255), index=True, nullable=False)
    is_approved = Column(Boolean, default=True, nullable=False)
    created_by = Column(GUID, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
