from datetime import datetime, timezone
from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.api.deps import get_current_active_user, require_roles
from app.core.audit import record_audit_log
from app.core.database import get_db
from app.models.user import User, UserRole
from app.models.announcement import Announcement
from app.models.tracking import ApplicationTracking, ApplicationStatus, SavedAnnouncement
from app.schemas.tracking import (
    ApplicationTrackingCreate,
    ApplicationTrackingResponse,
    ApplicationTrackingUpdate,
    SavedAnnouncementCreate,
    SavedAnnouncementResponse,
)
from app.schemas.user import (
    UserListResponse,
    UserResponse,
    UserRoleUpdate,
    UserStatusUpdate,
)

router = APIRouter(prefix="/users", tags=["Users & RBAC"])


async def _require_announcement(db: AsyncSession, announcement_id: UUID) -> Announcement:
    announcement = (await db.execute(select(Announcement).where(Announcement.id == announcement_id))).scalars().first()
    if not announcement:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Announcement not found.")
    return announcement


@router.get("/me/saved", response_model=list[SavedAnnouncementResponse])
async def list_saved_announcements(
    current_user: User = Depends(get_current_active_user), db: AsyncSession = Depends(get_db)
):
    return (await db.execute(
        select(SavedAnnouncement).where(SavedAnnouncement.user_id == current_user.id)
        .order_by(SavedAnnouncement.created_at.desc())
    )).scalars().all()


@router.post("/me/saved", response_model=SavedAnnouncementResponse, status_code=status.HTTP_201_CREATED)
async def save_announcement(
    payload: SavedAnnouncementCreate,
    request: Request,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    await _require_announcement(db, payload.announcement_id)
    existing = (await db.execute(select(SavedAnnouncement).where(
        SavedAnnouncement.user_id == current_user.id,
        SavedAnnouncement.announcement_id == payload.announcement_id,
    ))).scalars().first()
    if existing:
        return existing
    saved = SavedAnnouncement(user_id=current_user.id, announcement_id=payload.announcement_id, notes=payload.notes)
    db.add(saved)
    await record_audit_log(db, action="announcement.saved", resource_type="saved_announcement", resource_id=str(payload.announcement_id), actor_user_id=current_user.id, request=request)
    await db.commit()
    await db.refresh(saved)
    return saved


@router.patch("/me/saved/{announcement_id}", response_model=SavedAnnouncementResponse)
async def update_saved_announcement(
    announcement_id: UUID,
    payload: SavedAnnouncementCreate,
    request: Request,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    if payload.announcement_id != announcement_id:
        raise HTTPException(status_code=422, detail="Announcement ID does not match the route.")
    saved = (await db.execute(select(SavedAnnouncement).where(
        SavedAnnouncement.user_id == current_user.id, SavedAnnouncement.announcement_id == announcement_id,
    ))).scalars().first()
    if not saved:
        raise HTTPException(status_code=404, detail="Saved announcement not found.")
    saved.notes = payload.notes
    await record_audit_log(db, action="announcement.saved_note_updated", resource_type="saved_announcement", resource_id=str(announcement_id), actor_user_id=current_user.id, request=request)
    await db.commit()
    await db.refresh(saved)
    return saved


@router.delete("/me/saved/{announcement_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_saved_announcement(
    announcement_id: UUID,
    request: Request,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    saved = (await db.execute(select(SavedAnnouncement).where(
        SavedAnnouncement.user_id == current_user.id, SavedAnnouncement.announcement_id == announcement_id,
    ))).scalars().first()
    if not saved:
        raise HTTPException(status_code=404, detail="Saved announcement not found.")
    await db.delete(saved)
    await record_audit_log(db, action="announcement.unsaved", resource_type="saved_announcement", resource_id=str(announcement_id), actor_user_id=current_user.id, request=request)
    await db.commit()


@router.get("/me/applications", response_model=list[ApplicationTrackingResponse])
async def list_application_tracking(
    current_user: User = Depends(get_current_active_user), db: AsyncSession = Depends(get_db)
):
    return (await db.execute(
        select(ApplicationTracking).where(ApplicationTracking.user_id == current_user.id)
        .order_by(ApplicationTracking.updated_at.desc())
    )).scalars().all()


@router.put("/me/applications/{announcement_id}", response_model=ApplicationTrackingResponse)
async def upsert_application_tracking(
    announcement_id: UUID,
    payload: ApplicationTrackingUpdate,
    request: Request,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    await _require_announcement(db, announcement_id)
    tracking = (await db.execute(select(ApplicationTracking).where(
        ApplicationTracking.user_id == current_user.id, ApplicationTracking.announcement_id == announcement_id,
    ))).scalars().first()
    if tracking is None:
        tracking = ApplicationTracking(
            user_id=current_user.id,
            announcement_id=announcement_id,
            status=(payload.status or ApplicationStatus.INTERESTED).value,
            applied_date=datetime.now(timezone.utc),
            custom_notes=payload.custom_notes,
        )
        db.add(tracking)
    else:
        if payload.status is not None:
            tracking.status = payload.status.value
        if payload.custom_notes is not None:
            tracking.custom_notes = payload.custom_notes
    await record_audit_log(db, action="application_tracking.updated", resource_type="application_tracking", resource_id=str(announcement_id), actor_user_id=current_user.id, request=request)
    await db.commit()
    await db.refresh(tracking)
    return tracking


@router.get("", response_model=UserListResponse)
async def list_users(
    role: Optional[UserRole] = Query(None),
    department: Optional[str] = Query(None),
    is_active: Optional[bool] = Query(None),
    search: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    _: User = Depends(require_roles([UserRole.ADMIN, UserRole.HOD])),
    db: AsyncSession = Depends(get_db),
):
    """List users with optional role, department, status, and search filters (Admin/HOD only)."""
    query = select(User)
    count_query = select(func.count(User.id))

    filters = []
    if role is not None:
        filters.append(User.role == role.value)
    if department is not None:
        filters.append(User.department == department)
    if is_active is not None:
        filters.append(User.is_active == is_active)
    if search:
        pattern = f"%{search.strip()}%"
        filters.append(or_(User.full_name.ilike(pattern), User.email.ilike(pattern)))

    if filters:
        query = query.where(*filters)
        count_query = count_query.where(*filters)

    total = (await db.execute(count_query)).scalar_one()
    result = await db.execute(
        query.order_by(User.created_at.desc()).offset(skip).limit(limit)
    )
    users = result.scalars().all()

    return UserListResponse(
        items=[UserResponse.model_validate(u) for u in users],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/{user_id}", response_model=UserResponse)
async def get_user_by_id(
    user_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """Fetch a user by ID. Students/Faculty can only view their own profile; Admin/HOD can view any."""
    is_privileged = current_user.role in {UserRole.ADMIN.value, UserRole.HOD.value}
    if not is_privileged and current_user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to view another user's profile.",
        )

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalars().first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    return user


@router.patch("/{user_id}/role", response_model=UserResponse)
async def update_user_role(
    user_id: UUID,
    role_in: UserRoleUpdate,
    request: Request,
    current_admin: User = Depends(require_roles([UserRole.ADMIN])),
    db: AsyncSession = Depends(get_db),
):
    """Update a user's role (Administrator only)."""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalars().first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if user.id == current_admin.id and role_in.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot demote their own account.",
        )

    previous_role = user.role
    user.role = role_in.role.value

    await record_audit_log(
        db,
        action="user.role_update",
        resource_type="user",
        resource_id=str(user.id),
        actor_user_id=current_admin.id,
        request=request,
        details={"previous_role": previous_role, "new_role": user.role},
    )
    await db.commit()
    await db.refresh(user)
    return user


@router.patch("/{user_id}/status", response_model=UserResponse)
async def update_user_status(
    user_id: UUID,
    status_in: UserStatusUpdate,
    request: Request,
    current_actor: User = Depends(require_roles([UserRole.ADMIN, UserRole.HOD])),
    db: AsyncSession = Depends(get_db),
):
    """Activate or deactivate a user account (Admin/HOD only)."""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalars().first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if user.id == current_actor.id and not status_in.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot deactivate your own account.",
        )

    if user.role == UserRole.ADMIN.value and current_actor.role != UserRole.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only administrators can modify an administrator account.",
        )

    previous_status = user.is_active
    user.is_active = status_in.is_active

    await record_audit_log(
        db,
        action="user.status_update",
        resource_type="user",
        resource_id=str(user.id),
        actor_user_id=current_actor.id,
        request=request,
        details={"previous_is_active": previous_status, "new_is_active": user.is_active},
    )
    await db.commit()
    await db.refresh(user)
    return user
