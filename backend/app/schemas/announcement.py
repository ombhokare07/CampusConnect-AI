from typing import Optional, Dict, Any, List
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field
from app.models.announcement import (
    AnnouncementCategory,
    AnnouncementPriority,
    VerificationStatus
)


class AnnouncementBase(BaseModel):
    title: str = Field(..., max_length=300)
    category: str = Field(default=AnnouncementCategory.OTHER.value)
    summary: str
    full_content: str
    priority: str = Field(default=AnnouncementPriority.MEDIUM.value)
    deadline: Optional[datetime] = None
    event_date: Optional[datetime] = None
    application_url: Optional[str] = None
    contact_info: Optional[str] = None
    extracted_data: Dict[str, Any] = Field(default_factory=dict)
    confidence_score: float = 1.0
    verification_status: str = Field(default=VerificationStatus.VERIFIED.value)
    is_pinned: bool = False
    is_archived: bool = False


class AnnouncementCreate(AnnouncementBase):
    pass


class AnnouncementUpdate(BaseModel):
    title: Optional[str] = None
    category: Optional[str] = None
    summary: Optional[str] = None
    full_content: Optional[str] = None
    priority: Optional[str] = None
    deadline: Optional[datetime] = None
    event_date: Optional[datetime] = None
    application_url: Optional[str] = None
    contact_info: Optional[str] = None
    extracted_data: Optional[Dict[str, Any]] = None
    verification_status: Optional[str] = None
    is_pinned: Optional[bool] = None
    is_archived: Optional[bool] = None


class OriginalMessageBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    source_type: str
    source_name: str
    sender: Optional[str] = None
    received_at: datetime



class AnnouncementResponse(AnnouncementBase):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    first_detected_at: datetime
    last_detected_at: datetime
    created_at: datetime
    updated_at: datetime
    source_count: int = 1
    source_names: List[str] = Field(default_factory=list)
    expires_at: Optional[datetime] = None



class PaginatedAnnouncements(BaseModel):
    items: List[AnnouncementResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
