from typing import Optional
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, ConfigDict
from app.models.notification import NotificationType


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    user_id: UUID
    announcement_id: Optional[UUID] = None
    title: str
    message: str
    is_read: bool
    notification_type: str
    created_at: datetime



class NotificationPreferenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    internship_alerts: bool
    hackathon_alerts: bool
    workshop_alerts: bool
    academic_alerts: bool
    deadline_reminders: bool



class NotificationPreferenceUpdate(BaseModel):
    internship_alerts: Optional[bool] = None
    hackathon_alerts: Optional[bool] = None
    workshop_alerts: Optional[bool] = None
    academic_alerts: Optional[bool] = None
    deadline_reminders: Optional[bool] = None


class DeadlineDispatchResponse(BaseModel):
    created_count: int
