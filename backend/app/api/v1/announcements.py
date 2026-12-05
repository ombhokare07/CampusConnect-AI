import math
from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.api.deps import require_roles
from app.core.audit import record_audit_log
from app.models.announcement import Announcement, AnnouncementSource, AnnouncementCategory, AnnouncementPriority, VerificationStatus
from app.models.user import User, UserRole
from app.schemas.announcement import AnnouncementResponse, AnnouncementUpdate, PaginatedAnnouncements

router = APIRouter(prefix="/announcements", tags=["Announcements"])


def _to_response(ann: Announcement) -> AnnouncementResponse:
    source_names: list[str] = []
    seen = set()
    for link in ann.sources or []:
        if link.original_message and link.original_message.source_name not in seen:
            seen.add(link.original_message.source_name)
            source_names.append(link.original_message.source_name)

    return AnnouncementResponse(
        id=ann.id,
        title=ann.title,
        category=ann.category,
        summary=ann.summary,
        full_content=ann.full_content,
        priority=ann.priority,
        deadline=ann.deadline,
        event_date=ann.event_date,
        application_url=ann.application_url,
        contact_info=ann.contact_info,
        extracted_data=ann.extracted_data or {},
        confidence_score=ann.confidence_score,
        verification_status=ann.verification_status,
        is_pinned=ann.is_pinned,
        is_archived=ann.is_archived,
        first_detected_at=ann.first_detected_at,
        last_detected_at=ann.last_detected_at,
        created_at=ann.created_at,
        updated_at=ann.updated_at,
        source_count=max(len(source_names), len(ann.sources or []), 1),
        source_names=source_names,
    )


@router.get("", response_model=PaginatedAnnouncements)
async def list_announcements(
    category: Optional[str] = Query(None),
    priority: Optional[str] = Query(None),
    verification_status: Optional[str] = Query(None),
    archived: bool = Query(False),
    search: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """List canonical announcements with filtering, search, and pagination."""
    filters = [Announcement.is_archived == archived]
    if category:
        filters.append(Announcement.category == category)
    if priority:
        filters.append(Announcement.priority == priority)
    if verification_status:
        filters.append(Announcement.verification_status == verification_status)
    if search:
        pattern = f"%{search.strip()}%"
        filters.append(
            or_(
                Announcement.title.ilike(pattern),
                Announcement.summary.ilike(pattern),
                Announcement.full_content.ilike(pattern),
            )
        )

    total = (
        await db.execute(select(func.count(Announcement.id)).where(*filters))
    ).scalar_one()

    stmt = (
        select(Announcement)
        .options(selectinload(Announcement.sources).selectinload(AnnouncementSource.original_message))
        .where(*filters)
        .order_by(Announcement.is_pinned.desc(), Announcement.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = (await db.execute(stmt)).scalars().all()
    total_pages = max(1, math.ceil(total / page_size))

    return PaginatedAnnouncements(
        items=[_to_response(a) for a in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/{announcement_id}", response_model=AnnouncementResponse)
async def get_announcement(
    announcement_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Retrieve full announcement detail with source lineage."""
    stmt = (
        select(Announcement)
        .options(selectinload(Announcement.sources).selectinload(AnnouncementSource.original_message))
        .where(Announcement.id == announcement_id)
    )
    ann = (await db.execute(stmt)).scalars().first()
    if not ann:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Announcement not found.")
    return _to_response(ann)


@router.patch("/{announcement_id}", response_model=AnnouncementResponse)
async def update_announcement(
    announcement_id: UUID,
    payload: AnnouncementUpdate,
    request: Request,
    current_user: User = Depends(require_roles([UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN])),
    db: AsyncSession = Depends(get_db),
):
    """Correct, pin, archive, or otherwise curate a canonical announcement.

    Raw original messages remain immutable; this endpoint changes only the curated
    canonical record and is audit logged.
    """
    stmt = (
        select(Announcement)
        .options(selectinload(Announcement.sources).selectinload(AnnouncementSource.original_message))
        .where(Announcement.id == announcement_id)
    )
    announcement = (await db.execute(stmt)).scalars().first()
    if not announcement:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Announcement not found.")

    updates = payload.model_dump(exclude_unset=True)
    valid_values = {
        "category": {item.value for item in AnnouncementCategory},
        "priority": {item.value for item in AnnouncementPriority},
        "verification_status": {item.value for item in VerificationStatus},
    }
    for field, allowed in valid_values.items():
        if field in updates and updates[field] not in allowed:
            raise HTTPException(status_code=422, detail=f"Invalid {field} value.")
    for field, value in updates.items():
        setattr(announcement, field, value)
    await record_audit_log(
        db, action="announcement.updated", resource_type="announcement",
        resource_id=str(announcement.id), actor_user_id=current_user.id, request=request,
        details={"fields": sorted(updates)},
    )
    await db.commit()
    await db.refresh(announcement)
    # Relationships are still loaded in this request, so the response preserves source lineage.
    return _to_response(announcement)
