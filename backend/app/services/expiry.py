"""Announcement expiry logic: 2-day grace period after deadline."""

from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import ColumnElement, and_, or_
from sqlalchemy.sql import false

from app.models.announcement import Announcement


GRACE_PERIOD_DAYS = 2


def announcement_expires_at(deadline: Optional[datetime]) -> Optional[datetime]:
    """Compute the expiry timestamp for an announcement given its deadline.

    Returns None if the announcement has no deadline (never expires automatically).
    """
    if deadline is None:
        return None
    if deadline.tzinfo is None:
        deadline = deadline.replace(tzinfo=timezone.utc)
    return deadline + timedelta(days=GRACE_PERIOD_DAYS)


def is_expired(deadline: Optional[datetime], now: Optional[datetime] = None) -> bool:
    """Check if an announcement is expired at the given time (defaults to now)."""
    expires = announcement_expires_at(deadline)
    if expires is None:
        return False
    if now is None:
        now = datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    return now >= expires


def active_announcement_filter(
    now: Optional[datetime] = None,
) -> ColumnElement[bool]:
    """SQLAlchemy filter for announcements that are active (not expired).

    An announcement is active if:
    - It has no deadline (never expires), OR
    - Its deadline + 2 days is in the future (within grace period)

    This filter is intended for student-facing queries.
    Admin/HOD queries should not use this filter.
    """
    if now is None:
        now = datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)

    grace_cutoff = now - timedelta(days=GRACE_PERIOD_DAYS)

    return or_(
        Announcement.deadline.is_(None),
        Announcement.deadline > grace_cutoff,
    )


def expired_announcement_filter(
    now: Optional[datetime] = None,
) -> ColumnElement[bool]:
    """SQLAlchemy filter for announcements that are expired (past grace period).

    An announcement is expired if:
    - It has a deadline, AND
    - Its deadline + 2 days is in the past (grace period ended)
    """
    if now is None:
        now = datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)

    grace_cutoff = now - timedelta(days=GRACE_PERIOD_DAYS)

    return and_(
        Announcement.deadline.is_not(None),
        Announcement.deadline <= grace_cutoff,
    )
