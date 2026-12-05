import uuid
from enum import Enum
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, DateTime, ForeignKey
from app.core.database import Base
from app.models.base import GUID


class ReviewStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class ReviewQueueItem(Base):
    __tablename__ = "review_queue"

    id = Column(GUID, primary_key=True, default=uuid.uuid4)
    announcement_id = Column(GUID, ForeignKey("announcements.id", ondelete="CASCADE"), nullable=False)
    reason = Column(String(100), nullable=False)  # 'low_confidence', 'ambiguous_deadline', 'potential_duplicate'
    status = Column(String(30), default=ReviewStatus.PENDING.value, index=True, nullable=False)
    assigned_to = Column(GUID, ForeignKey("users.id"), nullable=True)
    resolution_notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
