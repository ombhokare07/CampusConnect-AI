import hashlib
import hmac
from pathlib import PurePath
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, Request, Response, UploadFile, status
from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from pydantic import BaseModel, Field

from app.api.deps import get_authenticated_device, get_current_active_user, require_roles
from app.core.audit import record_audit_log
from app.core.config import settings
from app.core.database import get_db
from app.models.announcement import Announcement, AnnouncementCategory, AnnouncementPriority
from app.models.device import AndroidDevice
from app.models.message import OriginalMessage
from app.models.source import MessageSource
from app.models.user import User, UserRole
from app.models.integration import IntegrationAccount
from app.schemas.ingestion import (
    AndroidBatchSyncPayload,
    IngestionResponse,
    IngestionResultItem,
    IngestionStatusSummary,
)
from app.services.ingestion import (
    AndroidNotificationAdapter,
    CollegeAdminAdapter,
    HistoricalImportAdapter,
    IngestionPipelineService,
    ManualSubmissionAdapter,
    OCRUploadAdapter,
    WhatsAppCloudAPIAdapter,
)

router = APIRouter(prefix="/ingestion", tags=["Ingestion"])
ALLOWED_UPLOAD_CONTENT_TYPES = {"text/plain", "text/markdown", "text/csv", "application/csv"}
ALLOWED_UPLOAD_SUFFIXES = {".txt", ".md", ".markdown", ".csv"}


class AdminDirectPublishRequest(BaseModel):
    title: Optional[str] = Field(None, max_length=300)
    category: Optional[AnnouncementCategory] = None
    priority: AnnouncementPriority = AnnouncementPriority.MEDIUM
    source_name: str = Field(default="College Administration Portal", max_length=255)
    message_text: str = Field(..., min_length=1)
    deadline: Optional[datetime] = None
    event_date: Optional[datetime] = None
    application_url: Optional[str] = None
    contact_info: Optional[str] = None
    is_pinned: bool = False


class ManualSubmissionRequest(BaseModel):
    source_name: str = Field(..., min_length=2, max_length=255)
    message_text: str = Field(..., min_length=5)
    sender: Optional[str] = None
    original_timestamp: Optional[datetime] = None


class HistoricalImportRequest(BaseModel):
    source_name: str = Field(..., min_length=2, max_length=255)
    raw_export_text: str = Field(..., min_length=5)


def _summarize_results(results: list[IngestionResultItem]) -> IngestionResponse:
    created = sum(1 for r in results if r.status == "created")
    merged = sum(1 for r in results if r.status == "duplicate_merged")
    return IngestionResponse(
        success=True,
        processed_count=len(results),
        created_count=created,
        merged_count=merged,
        results=results,
    )


@router.post("/android", response_model=IngestionResponse)
async def ingest_android_notifications(
    payload: AndroidBatchSyncPayload,
    request: Request,
    device: AndroidDevice = Depends(get_authenticated_device),
    db: AsyncSession = Depends(get_db),
):
    """Ingest a batch of WhatsApp notifications from an authenticated Android collector device."""
    if payload.device_id != device.device_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Payload device_id does not match authenticated device.",
        )
    device.last_sync_at = datetime.now(timezone.utc)
    device.last_heartbeat_at = device.last_sync_at
    device.last_sync_status = "healthy"
    device.last_sync_error = None
    if payload.battery_level is not None:
        device.battery_level = payload.battery_level
    if payload.app_version is not None:
        device.app_version = payload.app_version

    results: list[IngestionResultItem] = []
    for raw_msg in payload.messages:
        envelope = AndroidNotificationAdapter.to_envelope(raw_msg, device.device_id)
        res = await IngestionPipelineService.ingest_envelope(db, envelope, device_uuid=device.id)
        results.append(res)

    await record_audit_log(
        db,
        action="ingestion.android_sync",
        resource_type="android_device",
        resource_id=device.device_id,
        actor_device_id=device.id,
        request=request,
        details={"batch_size": len(payload.messages)},
    )
    device.messages_uploaded = (device.messages_uploaded or 0) + sum(
        1
        for result in results
        if result.status
        in {"created", "duplicate_merged", "ignored_unapproved", "ignored_irrelevant"}
    )
    await db.commit()
    return _summarize_results(results)


@router.get("/whatsapp/webhook")
async def verify_whatsapp_webhook(
    hub_mode: Optional[str] = Query(None, alias="hub.mode"),
    hub_verify_token: Optional[str] = Query(None, alias="hub.verify_token"),
    hub_challenge: Optional[str] = Query(None, alias="hub.challenge"),
):
    """Official Meta WhatsApp Business Platform webhook verification challenge."""
    if hub_mode == "subscribe" and hub_verify_token == settings.WHATSAPP_WEBHOOK_VERIFY_TOKEN:
        return Response(content=hub_challenge or "", media_type="text/plain", status_code=200)
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Webhook verification failed.",
    )


def _verify_meta_signature(raw_body: bytes, signature_header: Optional[str], app_secret: str) -> bool:
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = hmac.new(app_secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    provided = signature_header.split("sha256=", 1)[1]
    return hmac.compare_digest(expected, provided)


@router.post("/whatsapp/webhook", response_model=IngestionResponse)
async def ingest_whatsapp_webhook(
    request: Request,
    x_hub_signature_256: Optional[str] = Header(None, alias="X-Hub-Signature-256"),
    db: AsyncSession = Depends(get_db),
):
    """Receive incoming messages from official Meta WhatsApp Business Cloud API."""
    raw_body = await request.body()
    # A production webhook must always authenticate Meta's request. Development
    # may omit the secret only to support local adapter tests without credentials.
    if settings.ENVIRONMENT.lower() == "production" and not settings.WHATSAPP_APP_SECRET:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="WhatsApp webhook is not securely configured.")
    if settings.WHATSAPP_APP_SECRET and not _verify_meta_signature(raw_body, x_hub_signature_256, settings.WHATSAPP_APP_SECRET):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid X-Hub-Signature-256 signature.",
        )

    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Malformed JSON webhook payload.")

    envelopes = WhatsAppCloudAPIAdapter.to_envelopes(payload)
    results: list[IngestionResultItem] = []
    for envelope in envelopes:
        res = await IngestionPipelineService.ingest_envelope(db, envelope)
        results.append(res)

    account = (await db.execute(select(IntegrationAccount).where(IntegrationAccount.provider == "whatsapp_cloud_api"))).scalars().first()
    if account:
        account.status = "healthy"
        account.last_health_check_at = datetime.now(timezone.utc)

    await db.commit()
    return _summarize_results(results)


@router.post("/admin", response_model=IngestionResponse, status_code=status.HTTP_201_CREATED)
async def ingest_admin_announcement(
    payload: AdminDirectPublishRequest,
    request: Request,
    current_user: User = Depends(require_roles([UserRole.HOD, UserRole.FACULTY, UserRole.ADMIN])),
    db: AsyncSession = Depends(get_db),
):
    """Direct official announcement publishing by HOD, Faculty, or Administrator."""
    metadata = {
        "title": payload.title,
        "category": payload.category.value if payload.category else None,
        "priority": payload.priority.value,
        "deadline": payload.deadline,
        "event_date": payload.event_date,
        "application_url": payload.application_url,
        "contact_info": payload.contact_info,
        "is_pinned": payload.is_pinned,
        "bypass_ai_review": True,
    }
    envelope = CollegeAdminAdapter.to_envelope(
        message_text=payload.message_text,
        source_name=payload.source_name,
        sender=current_user.full_name,
        metadata=metadata,
    )
    res = await IngestionPipelineService.ingest_envelope(db, envelope)
    await record_audit_log(
        db,
        action="ingestion.admin_publish",
        resource_type="announcement",
        resource_id=str(res.announcement_id) if res.announcement_id else None,
        actor_user_id=current_user.id,
        request=request,
    )
    await db.commit()
    return _summarize_results([res])


@router.post("/manual", response_model=IngestionResponse, status_code=status.HTTP_201_CREATED)
async def ingest_manual_submission(
    payload: ManualSubmissionRequest,
    request: Request,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """Manual announcement submission by an authenticated student or representative."""
    envelope = ManualSubmissionAdapter.to_envelope(
        message_text=payload.message_text,
        source_name=payload.source_name,
        sender=payload.sender or current_user.full_name,
        original_timestamp=payload.original_timestamp,
    )
    res = await IngestionPipelineService.ingest_envelope(db, envelope)
    await record_audit_log(
        db,
        action="ingestion.manual_submit",
        resource_type="announcement",
        resource_id=str(res.announcement_id) if res.announcement_id else None,
        actor_user_id=current_user.id,
        request=request,
    )
    await db.commit()
    return _summarize_results([res])


@router.post("/import", response_model=IngestionResponse)
async def ingest_historical_import(
    payload: HistoricalImportRequest,
    request: Request,
    current_user: User = Depends(
        require_roles([UserRole.HOD, UserRole.FACULTY, UserRole.MODERATOR, UserRole.ADMIN])
    ),
    db: AsyncSession = Depends(get_db),
):
    """Import exported WhatsApp .txt chat logs into the unified ingestion pipeline."""
    envelopes = HistoricalImportAdapter.to_envelopes(payload.raw_export_text, payload.source_name)
    results: list[IngestionResultItem] = []
    for envelope in envelopes:
        res = await IngestionPipelineService.ingest_envelope(db, envelope)
        results.append(res)

    await record_audit_log(
        db,
        action="ingestion.historical_import",
        resource_type="message_source",
        resource_id=payload.source_name,
        actor_user_id=current_user.id,
        request=request,
        details={"imported_count": len(envelopes)},
    )
    await db.commit()
    return _summarize_results(results)


@router.post("/upload", response_model=IngestionResponse)
async def ingest_document_upload(
    request: Request,
    source_name: str = Form(..., min_length=2, max_length=255),
    file: UploadFile = File(...),
    current_user: User = Depends(
        require_roles([UserRole.HOD, UserRole.FACULTY, UserRole.MODERATOR, UserRole.ADMIN])
    ),
    db: AsyncSession = Depends(get_db),
):
    """Upload a text/markdown/CSV notice document for extraction and ingestion."""
    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    if len(raw_bytes) > 5 * 1024 * 1024:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="File exceeds 5MB limit.")

    filename = PurePath(file.filename or "uploaded_notice.txt").name
    if PurePath(filename).suffix.lower() not in ALLOWED_UPLOAD_SUFFIXES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Only UTF-8 .txt, .md, .markdown, and .csv notice files are accepted.",
        )
    if file.content_type and file.content_type.lower() not in ALLOWED_UPLOAD_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported upload content type.",
        )
    try:
        extracted_text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Binary image/PDF OCR requires an external OCR worker; upload UTF-8 text/markdown files.",
        )

    envelope = OCRUploadAdapter.to_envelope(
        extracted_text=extracted_text,
        source_name=source_name,
        filename=filename,
        sender=current_user.full_name,
    )
    res = await IngestionPipelineService.ingest_envelope(db, envelope)
    await record_audit_log(
        db,
        action="ingestion.document_upload",
        resource_type="announcement",
        resource_id=str(res.announcement_id) if res.announcement_id else None,
        actor_user_id=current_user.id,
        request=request,
        details={"filename": filename},
    )
    await db.commit()
    return _summarize_results([res])


@router.get("/status", response_model=IngestionStatusSummary)
async def get_ingestion_status(
    _: User = Depends(require_roles([UserRole.MODERATOR, UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN])),
    db: AsyncSession = Depends(get_db),
):
    """Return operational metrics to authorized campus staff only."""
    total_messages = (await db.execute(select(func.count(OriginalMessage.id)))).scalar_one()
    total_announcements = (await db.execute(select(func.count(Announcement.id)))).scalar_one()
    active_devices = (
        await db.execute(
            select(func.count(AndroidDevice.id)).where(AndroidDevice.is_active == True)  # noqa: E712
        )
    ).scalar_one()
    last_ingestion_time = (
        await db.execute(select(func.max(OriginalMessage.received_at)))
    ).scalar_one()

    sources_res = await db.execute(
        select(MessageSource).where(MessageSource.is_approved == True).order_by(MessageSource.created_at.desc())  # noqa: E712
    )
    sources_active = [
        {
            "id": str(s.id),
            "source_type": s.source_type,
            "source_name": s.source_name,
        }
        for s in sources_res.scalars().all()
    ]

    return IngestionStatusSummary(
        total_messages_ingested=total_messages,
        total_announcements_created=total_announcements,
        active_devices_count=active_devices,
        last_ingestion_time=last_ingestion_time,
        sources_active=sources_active,
    )
