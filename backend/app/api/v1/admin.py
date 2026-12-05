from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.api.deps import require_roles
from app.core.audit import record_audit_log
from app.core.config import settings
from app.core.database import get_db
from app.models.announcement import Announcement, VerificationStatus
from app.models.device import AndroidDevice
from app.models.integration import IntegrationAccount
from app.models.message import OriginalMessage
from app.models.processing import ProcessingJob, ProcessingJobStatus
from app.models.review import ReviewQueueItem, ReviewStatus
from app.models.source import MessageSource
from app.models.user import User, UserRole
from app.schemas.admin import (
    AdminOverview,
    ProcessingFailureResponse,
    ReviewQueueResponse,
    ReviewResolveRequest,
    SourceCreate,
    SourceResponse,
    SourceUpdate,
    WhatsAppIntegrationStatus,
)
from app.services.retention import run_retention

router = APIRouter(prefix="/admin", tags=["College Administration"])
STAFF_ROLES = [UserRole.MODERATOR, UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN]
PUBLISHER_ROLES = [UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN]


def _whatsapp_status(account: Optional[IntegrationAccount] = None) -> WhatsAppIntegrationStatus:
    token = bool(settings.WHATSAPP_CLOUD_API_TOKEN)
    phone_id = bool(settings.WHATSAPP_PHONE_NUMBER_ID)
    secret = bool(settings.WHATSAPP_APP_SECRET)
    verify = bool(settings.WHATSAPP_WEBHOOK_VERIFY_TOKEN)
    configured = token and phone_id and secret and verify
    account_status = account.status if account else None
    return WhatsAppIntegrationStatus(
        status=account_status or ("configured" if configured else "not_configured"),
        configured=configured and (account.is_active if account else True),
        webhook_endpoint=f"{settings.API_V1_PREFIX}/ingestion/whatsapp/webhook",
        phone_number_id_configured=phone_id,
        access_token_configured=token,
        app_secret_configured=secret,
        verification_token_configured=verify,
        last_health_check_at=account.last_health_check_at if account else None,
        limitations=[
            "Only messages delivered by the official WhatsApp Business Platform webhook are accepted.",
            "The official API does not provide unrestricted reading of arbitrary existing WhatsApp groups.",
            "No WhatsApp credentials are exposed through this portal; configure them as server environment variables.",
        ],
    )


@router.get("/overview", response_model=AdminOverview)
async def overview(
    _: User = Depends(require_roles(STAFF_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    pending_reviews = (await db.execute(select(func.count(ReviewQueueItem.id)).where(ReviewQueueItem.status == ReviewStatus.PENDING.value))).scalar_one()
    active_devices = (await db.execute(select(func.count(AndroidDevice.id)).where(AndroidDevice.is_active == True))).scalar_one()  # noqa: E712
    failed_jobs = (await db.execute(select(func.count(ProcessingJob.id)).where(ProcessingJob.status == ProcessingJobStatus.FAILED.value))).scalar_one()
    approved_sources = (await db.execute(select(func.count(MessageSource.id)).where(MessageSource.is_approved == True))).scalar_one()  # noqa: E712
    account = (await db.execute(select(IntegrationAccount).where(IntegrationAccount.provider == "whatsapp_cloud_api"))).scalars().first()
    return AdminOverview(
        pending_reviews=pending_reviews,
        active_devices=active_devices,
        failed_processing_jobs=failed_jobs,
        approved_sources=approved_sources,
        whatsapp_status=_whatsapp_status(account).status,
    )


@router.get("/sources", response_model=list[SourceResponse])
async def list_sources(
    _: User = Depends(require_roles(STAFF_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    sources = (await db.execute(select(MessageSource).order_by(MessageSource.created_at.desc()))).scalars().all()
    return [SourceResponse.model_validate(source) for source in sources]


@router.post("/sources", response_model=SourceResponse, status_code=status.HTTP_201_CREATED)
async def create_source(
    payload: SourceCreate,
    request: Request,
    current_user: User = Depends(require_roles(PUBLISHER_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    normalized_name = payload.source_name.strip()
    existing = (await db.execute(select(MessageSource).where(
        MessageSource.source_type == payload.source_type.value,
        MessageSource.source_name == normalized_name,
    ))).scalars().first()
    if existing:
        raise HTTPException(status_code=409, detail="This source already exists.")
    source = MessageSource(
        source_type=payload.source_type.value,
        source_name=normalized_name,
        is_approved=payload.is_approved,
        created_by=current_user.id,
    )
    db.add(source)
    await db.flush()
    await record_audit_log(db, action="source.created", resource_type="message_source", resource_id=str(source.id), actor_user_id=current_user.id, request=request)
    await db.commit()
    await db.refresh(source)
    return SourceResponse.model_validate(source)


@router.patch("/sources/{source_id}", response_model=SourceResponse)
async def update_source(
    source_id: UUID,
    payload: SourceUpdate,
    request: Request,
    current_user: User = Depends(require_roles(PUBLISHER_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    source = (await db.execute(select(MessageSource).where(MessageSource.id == source_id))).scalars().first()
    if not source:
        raise HTTPException(status_code=404, detail="Source not found.")
    if payload.source_name is not None:
        source.source_name = payload.source_name.strip()
    if payload.is_approved is not None:
        source.is_approved = payload.is_approved
    await record_audit_log(db, action="source.updated", resource_type="message_source", resource_id=str(source.id), actor_user_id=current_user.id, request=request)
    await db.commit()
    await db.refresh(source)
    return SourceResponse.model_validate(source)


@router.get("/review-queue", response_model=list[ReviewQueueResponse])
async def list_review_queue(
    review_status: Optional[ReviewStatus] = Query(ReviewStatus.PENDING),
    _: User = Depends(require_roles(STAFF_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(ReviewQueueItem, Announcement.title).join(Announcement, Announcement.id == ReviewQueueItem.announcement_id)
    if review_status:
        stmt = stmt.where(ReviewQueueItem.status == review_status.value)
    rows = (await db.execute(stmt.order_by(ReviewQueueItem.created_at.asc()))).all()
    return [ReviewQueueResponse(
        id=item.id, announcement_id=item.announcement_id, announcement_title=title,
        reason=item.reason, status=item.status, resolution_notes=item.resolution_notes,
        created_at=item.created_at, resolved_at=item.resolved_at,
    ) for item, title in rows]


@router.post("/review-queue/{review_id}/resolve", response_model=ReviewQueueResponse)
async def resolve_review(
    review_id: UUID,
    payload: ReviewResolveRequest,
    request: Request,
    current_user: User = Depends(require_roles(STAFF_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    item = (await db.execute(select(ReviewQueueItem).where(ReviewQueueItem.id == review_id))).scalars().first()
    if not item:
        raise HTTPException(status_code=404, detail="Review item not found.")
    if item.status != ReviewStatus.PENDING.value:
        raise HTTPException(status_code=409, detail="Review item has already been resolved.")
    if payload.status == ReviewStatus.PENDING:
        raise HTTPException(status_code=422, detail="A review must be approved or rejected.")
    announcement = (await db.execute(select(Announcement).where(Announcement.id == item.announcement_id))).scalars().first()
    if not announcement:
        raise HTTPException(status_code=404, detail="Announcement for review item not found.")
    item.status = payload.status.value
    item.assigned_to = current_user.id
    item.resolution_notes = payload.resolution_notes
    item.resolved_at = datetime.now(timezone.utc)
    announcement.verification_status = VerificationStatus.VERIFIED.value if payload.status == ReviewStatus.APPROVED else VerificationStatus.FLAGGED.value
    await record_audit_log(db, action=f"review.{payload.status.value}", resource_type="review_queue", resource_id=str(item.id), actor_user_id=current_user.id, request=request)
    await db.commit()
    return ReviewQueueResponse(
        id=item.id, announcement_id=item.announcement_id, announcement_title=announcement.title,
        reason=item.reason, status=item.status, resolution_notes=item.resolution_notes,
        created_at=item.created_at, resolved_at=item.resolved_at,
    )


@router.get("/processing-failures", response_model=list[ProcessingFailureResponse])
async def processing_failures(
    limit: int = Query(50, ge=1, le=200),
    _: User = Depends(require_roles(STAFF_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(
        select(ProcessingJob, OriginalMessage.source_name)
        .join(OriginalMessage, OriginalMessage.id == ProcessingJob.original_message_id)
        .where(ProcessingJob.status == ProcessingJobStatus.FAILED.value)
        .order_by(ProcessingJob.updated_at.desc()).limit(limit)
    )).all()
    return [ProcessingFailureResponse(
        id=job.id, job_type=job.job_type, status=job.status, attempts=job.attempts,
        error_message=job.error_message, source_name=source_name, created_at=job.created_at,
    ) for job, source_name in rows]


@router.get("/integrations/whatsapp", response_model=WhatsAppIntegrationStatus)
async def whatsapp_integration_status(
    _: User = Depends(require_roles(PUBLISHER_ROLES)),
    db: AsyncSession = Depends(get_db),
):
    account = (await db.execute(select(IntegrationAccount).where(IntegrationAccount.provider == "whatsapp_cloud_api"))).scalars().first()
    return _whatsapp_status(account)


@router.post("/data-retention/run")
async def execute_data_retention(
    request: Request,
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: AsyncSession = Depends(get_db),
):
    """Apply configured retention rules. Intended for an approved admin scheduler."""
    result = await run_retention(db)
    await record_audit_log(
        db, action="retention.executed", resource_type="data_retention", resource_id=None,
        actor_user_id=current_user.id, request=request, details=result,
    )
    await db.commit()
    return result
