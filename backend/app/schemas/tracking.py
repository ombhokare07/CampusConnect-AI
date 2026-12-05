from typing import Optional
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field
from app.models.tracking import ApplicationStatus


class SavedAnnouncementCreate(BaseModel):
    announcement_id: UUID
    notes: Optional[str] = None


class SavedAnnouncementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    user_id: UUID
    announcement_id: UUID
    notes: Optional[str] = None
    created_at: datetime



class ApplicationTrackingCreate(BaseModel):
    announcement_id: UUID
    status: ApplicationStatus = ApplicationStatus.APPLIED
    applied_date: Optional[datetime] = None
    custom_notes: Optional[str] = None


class ApplicationTrackingUpdate(BaseModel):
    status: Optional[ApplicationStatus] = None
    custom_notes: Optional[str] = None


class ApplicationTrackingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    user_id: UUID
    announcement_id: UUID
    status: str
    applied_date: datetime
    custom_notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime

