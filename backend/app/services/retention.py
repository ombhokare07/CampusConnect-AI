"""Retention operations that preserve institutional announcement lineage.

Raw announcements are archived rather than automatically deleted. Expired
personal notifications and operational logs are safely purged according to the
configured retention windows.
"""

from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.announcement import Announcement
from app.models.audit import AuditLog
from app.models.notification import Notification
from app.models.processing import ProcessingLog


async def run_retention(db: AsyncSession) -> dict[str, int]:
    now = datetime.now(timezone.utc)
    data_cutoff = now - timedelta(days=settings.DATA_RETENTION_DAYS)
    audit_cutoff = now - timedelta(days=settings.AUDIT_LOG_RETENTION_DAYS)

    archived = await db.execute(
        update(Announcement)
        .where(Announcement.is_archived == False, Announcement.last_detected_at < data_cutoff)  # noqa: E712
        .values(is_archived=True)
    )
    notifications = await db.execute(delete(Notification).where(Notification.created_at < data_cutoff))
    processing_logs = await db.execute(delete(ProcessingLog).where(ProcessingLog.created_at < data_cutoff))
    audit_logs = await db.execute(delete(AuditLog).where(AuditLog.created_at < audit_cutoff))
    return {
        "announcements_archived": archived.rowcount or 0,
        "notifications_deleted": notifications.rowcount or 0,
        "processing_logs_deleted": processing_logs.rowcount or 0,
        "audit_logs_deleted": audit_logs.rowcount or 0,
    }
