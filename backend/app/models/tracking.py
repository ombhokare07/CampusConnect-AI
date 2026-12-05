import uuid
from enum import Enum
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, DateTime, ForeignKey, UniqueConstraint
from app.core.database import Base
from app.models.base import GUID


class ApplicationStatus(str, Enum):
    INTERESTED = "interested"
    APPLIED = "applied"
    INTERVIEW_SCHEDULED = "interview_scheduled"
    OFFERED = "offered"
    REJECTED = "rejected"


class SavedAnnouncement(Base):
    __tablename__ = "saved_announcements"
    __table_args__ = (UniqueConstraint("user_id", "announcement_id", name="uq_user_saved_announcement"),)

    id = Column(GUID, primary_key=True, default=uuid.uuid4)
    user_id = Column(GUID, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    announcement_id = Column(GUID, ForeignKey("announcements.id", ondelete="CASCADE"), nullable=False)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)


class ApplicationTracking(Base):
    __tablename__ = "application_tracking"
    __table_args__ = (UniqueConstraint("user_id", "announcement_id", name="uq_user_app_tracking"),)

    id = Column(GUID, primary_key=True, default=uuid.uuid4)
    user_id = Column(GUID, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    announcement_id = Column(GUID, ForeignKey("announcements.id", ondelete="CASCADE"), nullable=False)
    status = Column(String(30), default=ApplicationStatus.APPLIED.value, nullable=False)
    applied_date = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    custom_notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)
