from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.models.announcement import Announcement, AnnouncementCategory, AnnouncementPriority, VerificationStatus
from app.models.notification import Notification, NotificationPreference, NotificationType
from app.models.user import User


def _preference_field(category: str, priority: str, pinned: bool) -> str | None:
    if category in {AnnouncementCategory.INTERNSHIP.value, AnnouncementCategory.PLACEMENT.value, AnnouncementCategory.SCHOLARSHIP.value}:
        return "internship_alerts"
    if category in {AnnouncementCategory.HACKATHON.value, AnnouncementCategory.COMPETITION.value}:
        return "hackathon_alerts"
    if category in {AnnouncementCategory.WORKSHOP.value, AnnouncementCategory.SEMINAR.value, AnnouncementCategory.TECHNICAL_EVENT.value}:
        return "workshop_alerts"
    if category in {AnnouncementCategory.ACADEMIC_NOTICE.value, AnnouncementCategory.EXAMINATION.value, AnnouncementCategory.ASSIGNMENT.value} or pinned or priority == AnnouncementPriority.CRITICAL.value:
        return "academic_alerts"
    return None


async def _preferences_for_active_users(db: AsyncSession) -> list[tuple[User, NotificationPreference | None]]:
    return (await db.execute(
        select(User, NotificationPreference)
        .outerjoin(NotificationPreference, NotificationPreference.user_id == User.id)
        .where(User.is_active == True)  # noqa: E712
    )).all()


async def create_new_announcement_notifications(db: AsyncSession, announcement: Announcement) -> int:
    """Create only preference-matched in-app alerts for a newly canonical announcement."""
    if announcement.verification_status != VerificationStatus.VERIFIED.value:
        return 0
    preference_field = _preference_field(announcement.category, announcement.priority, announcement.is_pinned)
    if not preference_field:
        return 0
    notification_type = (
        NotificationType.IMPORTANT_NOTICE.value
        if preference_field == "academic_alerts"
        else NotificationType.NEW_OPPORTUNITY.value
    )
    recipients = await _preferences_for_active_users(db)
    created = 0
    for user, preference in recipients:
        if preference is not None and not getattr(preference, preference_field):
            continue
        db.add(Notification(
            user_id=user.id,
            announcement_id=announcement.id,
            title=("Important: " if notification_type == NotificationType.IMPORTANT_NOTICE.value else "New opportunity: ") + announcement.title[:220],
            message=announcement.summary[:1000],
            notification_type=notification_type,
        ))
        created += 1
    return created


async def create_deadline_reminders(db: AsyncSession, days_ahead: int = 3) -> int:
    """Idempotently create reminders for deadlines in the requested upcoming window."""
    now = datetime.now(timezone.utc)
    cutoff = now + timedelta(days=days_ahead)
    announcements = (await db.execute(
        select(Announcement).where(
            Announcement.is_archived == False,  # noqa: E712
            Announcement.verification_status == VerificationStatus.VERIFIED.value,
            Announcement.deadline.is_not(None),
            Announcement.deadline >= now,
            Announcement.deadline <= cutoff,
        )
    )).scalars().all()
    recipients = await _preferences_for_active_users(db)
    created = 0
    for announcement in announcements:
        marker = f"Deadline reminder: {announcement.id}"
        for user, preference in recipients:
            if preference is not None and not preference.deadline_reminders:
                continue
            existing = (await db.execute(select(Notification.id).where(
                Notification.user_id == user.id,
                Notification.announcement_id == announcement.id,
                Notification.notification_type == NotificationType.DEADLINE_REMINDER.value,
                Notification.title == marker,
            ))).scalar_one_or_none()
            if existing is None:
                db.add(Notification(
                    user_id=user.id,
                    announcement_id=announcement.id,
                    title=marker,
                    message=f"{announcement.title} closes on {announcement.deadline.astimezone(timezone.utc).strftime('%d %b %Y, %H:%M UTC')}.",
                    notification_type=NotificationType.DEADLINE_REMINDER.value,
                ))
                created += 1
    return created
