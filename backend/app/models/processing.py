import uuid
from enum import Enum
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, Integer, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from app.core.database import Base
from app.models.base import GUID


class ProcessingJobStatus(str, Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    RETRYING = "retrying"


class ProcessingJob(Base):
    __tablename__ = "processing_jobs"

    id = Column(GUID, primary_key=True, default=uuid.uuid4)
    original_message_id = Column(
        GUID, ForeignKey("original_messages.id", ondelete="CASCADE"), index=True, nullable=False
    )
    job_type = Column(String(50), default="ai_ingestion", nullable=False)
    status = Column(String(30), default=ProcessingJobStatus.QUEUED.value, index=True, nullable=False)
    attempts = Column(Integer, default=0, nullable=False)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    logs = relationship("ProcessingLog", back_populates="job", cascade="all, delete-orphan")


class ProcessingLog(Base):
    __tablename__ = "processing_logs"

    id = Column(GUID, primary_key=True, default=uuid.uuid4)
    job_id = Column(GUID, ForeignKey("processing_jobs.id", ondelete="CASCADE"), index=True, nullable=False)
    level = Column(String(20), default="INFO", nullable=False)
    stage = Column(String(50), nullable=False)
    message = Column(Text, nullable=False)
    details = Column(JSON, default=dict, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    job = relationship("ProcessingJob", back_populates="logs")
