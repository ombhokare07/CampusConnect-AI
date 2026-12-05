import uuid
from enum import Enum
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, Boolean, DateTime, Float, ForeignKey, JSON
from sqlalchemy.orm import relationship
from app.core.database import Base
from app.models.base import GUID


class AnnouncementCategory(str, Enum):
    INTERNSHIP = "Internship"
    PLACEMENT = "Placement"
    HACKATHON = "Hackathon"
    COMPETITION = "Competition"
    WORKSHOP = "Workshop"
    SEMINAR = "Seminar"
    TECHNICAL_EVENT = "Technical Event"
    CULTURAL_ACTIVITY = "Cultural Activity"
    SPORTS = "Sports"
    ACADEMIC_NOTICE = "Academic Notice"
    EXAMINATION = "Examination"
    ASSIGNMENT = "Assignment"
    SCHOLARSHIP = "Scholarship"
    GENERAL_ANNOUNCEMENT = "General Announcement"
    OTHER = "Other"


class AnnouncementPriority(str, Enum):
    CRITICAL = "Critical"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


class VerificationStatus(str, Enum):
    VERIFIED = "verified"
    PENDING_REVIEW = "pending_review"
    FLAGGED = "flagged"


class Announcement(Base):
    __tablename__ = "announcements"

    id = Column(GUID, primary_key=True, default=uuid.uuid4)
    title = Column(String(300), nullable=False)
    category = Column(String(50), default=AnnouncementCategory.OTHER.value, index=True, nullable=False)
    summary = Column(Text, nullable=False)
    full_content = Column(Text, nullable=False)
    priority = Column(String(20), default=AnnouncementPriority.MEDIUM.value, index=True, nullable=False)
    deadline = Column(DateTime(timezone=True), index=True, nullable=True)
    event_date = Column(DateTime(timezone=True), nullable=True)
    application_url = Column(Text, nullable=True)
    contact_info = Column(Text, nullable=True)
    extracted_data = Column(JSON, default=dict, nullable=False)
    confidence_score = Column(Float, default=1.0, nullable=False)
    verification_status = Column(String(30), default=VerificationStatus.VERIFIED.value, index=True, nullable=False)
    is_pinned = Column(Boolean, default=False, nullable=False)
    is_archived = Column(Boolean, default=False, nullable=False)
    first_detected_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    last_detected_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    sources = relationship("AnnouncementSource", back_populates="announcement", cascade="all, delete-orphan")


class AnnouncementSource(Base):
    __tablename__ = "announcement_sources"

    id = Column(GUID, primary_key=True, default=uuid.uuid4)
    announcement_id = Column(GUID, ForeignKey("announcements.id", ondelete="CASCADE"), nullable=False)
    original_message_id = Column(GUID, ForeignKey("original_messages.id", ondelete="CASCADE"), nullable=False)
    matched_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    match_confidence = Column(Float, default=1.0, nullable=False)

    announcement = relationship("Announcement", back_populates="sources")
    original_message = relationship("OriginalMessage")
