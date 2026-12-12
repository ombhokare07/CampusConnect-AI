from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.core.database import get_db
from app.models.announcement import Announcement, AnnouncementCategory, AnnouncementPriority, AnnouncementSource, VerificationStatus
from app.models.message import OriginalMessage
from app.schemas.analytics import AnalyticsOverviewResponse, CountPoint, MetricResponse, TrendPoint
from app.services.expiry import active_announcement_filter

router = APIRouter(prefix="/analytics", tags=["Analytics"])


def _as_utc(value: datetime) -> datetime:
    """SQLite development databases return naive datetimes for timezone columns."""
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


@router.get("/overview", response_model=AnalyticsOverviewResponse)
async def analytics_overview(days: int = Query(30, ge=7, le=365), db: AsyncSession = Depends(get_db)):
    """Privacy-safe aggregate metrics; no sender or student data is exposed.

    Excludes expired announcements (past 2-day grace period after deadline)
    to align with student-facing views.
    """
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=days - 1)
    announcements = (
        await db.execute(
            select(Announcement).where(
                Announcement.is_archived == False,  # noqa: E712
                Announcement.verification_status == VerificationStatus.VERIFIED.value,
                active_announcement_filter(now),
            )
        )
    ).scalars().all()
    sources = (
        await db.execute(
            select(OriginalMessage.source_name)
            .join(
                AnnouncementSource,
                AnnouncementSource.original_message_id == OriginalMessage.id,
            )
            .join(
                Announcement,
                Announcement.id == AnnouncementSource.announcement_id,
            )
            .where(
                Announcement.is_archived == False,  # noqa: E712
                Announcement.verification_status == VerificationStatus.VERIFIED.value,
                active_announcement_filter(now),
            )
        )
    ).scalars().all()
    category_counts: dict[str, int] = {}
    source_counts: dict[str, int] = {}
    trend_counts: dict = {}
    for announcement in announcements:
        category_counts[announcement.category] = category_counts.get(announcement.category, 0) + 1
        if _as_utc(announcement.created_at) >= start:
            day = _as_utc(announcement.created_at).date()
            trend_counts[day] = trend_counts.get(day, 0) + 1
    for source in sources:
        source_counts[source] = source_counts.get(source, 0) + 1
    metrics = MetricResponse(
        total_announcements=len(announcements),
        new_announcements=sum(1 for item in announcements if _as_utc(item.created_at) >= now - timedelta(days=3)),
        active_internships=sum(1 for item in announcements if item.category == AnnouncementCategory.INTERNSHIP.value),
        upcoming_deadlines=sum(1 for item in announcements if item.deadline and now <= _as_utc(item.deadline) <= now + timedelta(days=21)),
        upcoming_events=sum(1 for item in announcements if item.event_date and _as_utc(item.event_date) >= now),
        important_notices=sum(1 for item in announcements if item.is_pinned or item.priority == AnnouncementPriority.CRITICAL.value),
    )
    return AnalyticsOverviewResponse(
        metrics=metrics,
        category_distribution=[CountPoint(name=name, count=count) for name, count in sorted(category_counts.items(), key=lambda item: (-item[1], item[0]))],
        source_activity=[CountPoint(name=name, count=count) for name, count in sorted(source_counts.items(), key=lambda item: (-item[1], item[0]))[:10]],
        announcement_trend=[TrendPoint(date=date, count=count) for date, count in sorted(trend_counts.items())],
    )
