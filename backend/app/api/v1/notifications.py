from fastapi import APIRouter, Depends, HTTPException, status
from uuid import UUID
from sqlalchemy import and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.api.deps import get_current_active_user, require_roles
from app.core.database import get_db
from app.models.announcement import Announcement, VerificationStatus
from app.models.notification import Notification, NotificationPreference
from app.models.user import User, UserRole
from app.schemas.notification import DeadlineDispatchResponse, NotificationPreferenceResponse, NotificationPreferenceUpdate, NotificationResponse
from app.services.expiry import active_announcement_filter
from app.services.notifications import create_deadline_reminders

router = APIRouter(prefix="/notifications", tags=["Notifications"])


async def _get_or_create_preference(db: AsyncSession, user_id):
    preference = (await db.execute(select(NotificationPreference).where(NotificationPreference.user_id == user_id))).scalars().first()
    if preference is None:
        preference = NotificationPreference(user_id=user_id)
        db.add(preference)
        await db.flush()
    return preference


@router.get("", response_model=list[NotificationResponse])
async def list_notifications(current_user: User = Depends(get_current_active_user), db: AsyncSession = Depends(get_db)):
    stmt = (
        select(Notification)
        .join(Announcement, Announcement.id == Notification.announcement_id, isouter=True)
        .where(
            Notification.user_id == current_user.id,
            or_(
                Notification.announcement_id.is_(None),
                and_(
                    Announcement.verification_status == VerificationStatus.VERIFIED.value,
                    active_announcement_filter(),
                ),
            ),
        )
        .order_by(Notification.created_at.desc())
        .limit(100)
    )
    return (await db.execute(stmt)).scalars().all()


@router.patch("/{notification_id}/read", response_model=NotificationResponse)
async def mark_read(notification_id: UUID, current_user: User = Depends(get_current_active_user), db: AsyncSession = Depends(get_db)):
    notification = (await db.execute(select(Notification).where(Notification.id == notification_id, Notification.user_id == current_user.id))).scalars().first()
    if not notification:
        raise HTTPException(status_code=404, detail="Notification not found.")
    notification.is_read = True
    await db.commit()
    await db.refresh(notification)
    return notification


@router.post("/read-all", status_code=status.HTTP_204_NO_CONTENT)
async def mark_all_read(current_user: User = Depends(get_current_active_user), db: AsyncSession = Depends(get_db)):
    notifications = (await db.execute(select(Notification).where(Notification.user_id == current_user.id, Notification.is_read == False))).scalars().all()  # noqa: E712
    for notification in notifications:
        notification.is_read = True
    await db.commit()


@router.get("/preferences/me", response_model=NotificationPreferenceResponse)
async def get_preferences(current_user: User = Depends(get_current_active_user), db: AsyncSession = Depends(get_db)):
    return await _get_or_create_preference(db, current_user.id)


@router.put("/preferences/me", response_model=NotificationPreferenceResponse)
async def update_preferences(payload: NotificationPreferenceUpdate, current_user: User = Depends(get_current_active_user), db: AsyncSession = Depends(get_db)):
    preference = await _get_or_create_preference(db, current_user.id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(preference, field, value)
    await db.commit()
    await db.refresh(preference)
    return preference


@router.post("/dispatch-deadline-reminders", response_model=DeadlineDispatchResponse)
async def dispatch_deadline_reminders(
    current_user: User = Depends(require_roles([UserRole.ADMIN])), db: AsyncSession = Depends(get_db)
):
    """Safe endpoint for an authenticated scheduler/administrator to invoke daily."""
    created = await create_deadline_reminders(db)
    await db.commit()
    return DeadlineDispatchResponse(created_count=created)
