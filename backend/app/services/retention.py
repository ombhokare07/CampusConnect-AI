"""Retention operations that preserve institutional announcement lineage.

Raw announcements are archived rather than automatically deleted. Expired
personal notifications and operational logs are safely purged according to the
configured retention windows.
"""

from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.announcement import Announcement
from app.models.audit import AuditLog
from app.models.notification import Notification
from app.models.processing import ProcessingLog


def _as_utc(value: datetime) -> datetime:
    """SQLite development databases return naive datetimes for timezone columns."""
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


async def run_retention(db: AsyncSession) -> dict[str, int]:
    now = datetime.now(timezone.utc)
    data_cutoff = now - timedelta(days=settings.DATA_RETENTION_DAYS)
    audit_cutoff = now - timedelta(days=settings.AUDIT_LOG_RETENTION_DAYS)

    announcements = (await db.execute(
        select(Announcement).where(Announcement.is_archived == False)  # noqa: E712
    )).scalars().all()

    archived_count = 0
    for ann in announcements:
        last_detected = _as_utc(ann.last_detected_at)
        if last_detected < data_cutoff:
            ann.is_archived = True
            archived_count += 1

    notifications = await db.execute(delete(Notification).where(Notification.created_at < data_cutoff))
    processing_logs = await db.execute(delete(ProcessingLog).where(ProcessingLog.created_at < data_cutoff))
    audit_logs = await db.execute(delete(AuditLog).where(AuditLog.created_at < audit_cutoff))
    return {
        "announcements_archived": archived_count,
        "notifications_deleted": notifications.rowcount or 0,
        "processing_logs_deleted": processing_logs.rowcount or 0,
        "audit_logs_deleted": audit_logs.rowcount or 0,
    }
