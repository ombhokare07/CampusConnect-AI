import uuid
from enum import Enum
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, Boolean, DateTime, ForeignKey
from app.core.database import Base
from app.models.base import GUID


class NotificationType(str, Enum):
    NEW_OPPORTUNITY = "new_opportunity"
    DEADLINE_REMINDER = "deadline_reminder"
    IMPORTANT_NOTICE = "important_notice"


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(GUID, primary_key=True, default=uuid.uuid4)
    user_id = Column(GUID, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    announcement_id = Column(GUID, ForeignKey("announcements.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    is_read = Column(Boolean, default=False, nullable=False)
    notification_type = Column(String(50), default=NotificationType.NEW_OPPORTUNITY.value, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)


class NotificationPreference(Base):
    """Per-user controls for in-app alerts. Email delivery is intentionally not implied."""

    __tablename__ = "notification_preferences"

    id = Column(GUID, primary_key=True, default=uuid.uuid4)
    user_id = Column(GUID, ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True, nullable=False)
    internship_alerts = Column(Boolean, default=True, nullable=False)
    hackathon_alerts = Column(Boolean, default=True, nullable=False)
    workshop_alerts = Column(Boolean, default=True, nullable=False)
    academic_alerts = Column(Boolean, default=True, nullable=False)
    deadline_reminders = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)
