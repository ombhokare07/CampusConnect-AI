from typing import Optional
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, ConfigDict
from app.models.review import ReviewStatus


class ReviewItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    announcement_id: UUID
    reason: str
    status: str
    assigned_to: Optional[UUID] = None
    resolution_notes: Optional[str] = None
    created_at: datetime
    resolved_at: Optional[datetime] = None



class ReviewResolveRequest(BaseModel):
    status: ReviewStatus  # 'approved' or 'rejected'
    resolution_notes: Optional[str] = None
