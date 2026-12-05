from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.review import ReviewStatus
from app.models.source import IngestionSourceType


class SourceCreate(BaseModel):
    source_type: IngestionSourceType
    source_name: str = Field(..., min_length=2, max_length=255)
    is_approved: bool = True


class SourceUpdate(BaseModel):
    source_name: Optional[str] = Field(None, min_length=2, max_length=255)
    is_approved: Optional[bool] = None


class SourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    source_type: str
    source_name: str
    is_approved: bool
    created_at: datetime



class ReviewResolveRequest(BaseModel):
    status: ReviewStatus
    resolution_notes: Optional[str] = Field(None, max_length=2000)


class ReviewQueueResponse(BaseModel):
    id: UUID
    announcement_id: UUID
    announcement_title: str
    reason: str
    status: str
    resolution_notes: Optional[str]
    created_at: datetime
    resolved_at: Optional[datetime]


class ProcessingFailureResponse(BaseModel):
    id: UUID
    job_type: str
    status: str
    attempts: int
    error_message: Optional[str]
    source_name: str
    created_at: datetime


class WhatsAppIntegrationStatus(BaseModel):
    provider: str = "whatsapp_cloud_api"
    status: str
    configured: bool
    webhook_endpoint: str
    phone_number_id_configured: bool
    access_token_configured: bool
    app_secret_configured: bool
    verification_token_configured: bool
    last_health_check_at: Optional[datetime] = None
    limitations: list[str]


class AdminOverview(BaseModel):
    pending_reviews: int
    active_devices: int
    failed_processing_jobs: int
    approved_sources: int
    whatsapp_status: str
