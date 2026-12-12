import math
from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.api.deps import get_optional_current_user, require_roles
from app.core.audit import record_audit_log
from app.models.announcement import Announcement, AnnouncementSource, AnnouncementCategory, AnnouncementPriority, VerificationStatus
from app.models.user import User, UserRole
from app.schemas.announcement import AnnouncementResponse, AnnouncementUpdate, PaginatedAnnouncements
from app.services.expiry import active_announcement_filter, announcement_expires_at, is_expired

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
        expires_at=announcement_expires_at(ann.deadline),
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
    include_expired: bool = Query(False),
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List canonical announcements with filtering, search, and pagination.

    Public users and students receive student-safe visibility restrictions.
    Staff (moderator, faculty, HOD, admin) can see expired announcements.
    Authenticated students may opt in with include_expired=true.
    """
    is_public = current_user is None
    is_student = current_user is not None and current_user.role == UserRole.STUDENT.value
    apply_expiry_filter = (is_public or is_student) and (is_public or not include_expired)

    if archived and (is_public or is_student):
        return PaginatedAnnouncements(items=[], total=0, page=page, page_size=page_size, total_pages=1)

    filters = [Announcement.is_archived == archived]
    if is_public or is_student:
        filters.append(Announcement.verification_status == VerificationStatus.VERIFIED.value)
    if apply_expiry_filter:
        filters.append(active_announcement_filter())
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
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve full announcement detail with source lineage.

    Public users and students cannot access expired announcements (past 2-day grace period).
    Staff (moderator, faculty, HOD, admin) can access all announcements.
    """
    stmt = (
        select(Announcement)
        .options(selectinload(Announcement.sources).selectinload(AnnouncementSource.original_message))
        .where(Announcement.id == announcement_id)
    )
    ann = (await db.execute(stmt)).scalars().first()
    if not ann:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Announcement not found.")

    is_public = current_user is None
    is_student = current_user is not None and current_user.role == UserRole.STUDENT.value
    if (is_public or is_student) and (
        ann.verification_status != VerificationStatus.VERIFIED.value
        or is_expired(ann.deadline)
    ):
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
    if "verification_status" in updates:
        raise HTTPException(
            status_code=422,
            detail="Verification status must be changed through the review-resolution workflow.",
        )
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
