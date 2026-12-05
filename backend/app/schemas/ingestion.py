from typing import Optional, List, Dict, Any
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field


class RawIngestionPayload(BaseModel):
    source_type: str = Field(..., description="e.g. android_notification, whatsapp_cloud_api, college_admin")
    source_name: str = Field(..., description="Group name or official channel name")
    message_text: str = Field(..., min_length=1)
    sender: Optional[str] = None
    received_at: Optional[datetime] = None
    original_timestamp: Optional[datetime] = None
    media_available: bool = False
    device_id: Optional[str] = None
    external_message_id: Optional[str] = None


class AndroidBatchSyncPayload(BaseModel):
    device_id: str
    battery_level: Optional[int] = None
    app_version: Optional[str] = None
    messages: List[RawIngestionPayload]


class IngestionResultItem(BaseModel):
    status: str  # "created", "duplicate_merged", "ignored_unapproved", "failed"
    announcement_id: Optional[UUID] = None
    original_message_id: Optional[UUID] = None
    title: Optional[str] = None
    category: Optional[str] = None
    message: str


class IngestionResponse(BaseModel):
    success: bool
    processed_count: int
    created_count: int
    merged_count: int
    results: List[IngestionResultItem] = Field(default_factory=list)


class IngestionStatusSummary(BaseModel):
    total_messages_ingested: int
    total_announcements_created: int
    active_devices_count: int
    last_ingestion_time: Optional[datetime] = None
    sources_active: List[Dict[str, Any]] = Field(default_factory=list)
