from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.future import select

from app.core.config import settings
from app.core.config import Settings
from app.core.rate_limit import rate_limiter
from app.models.announcement import Announcement
from app.models.notification import Notification, NotificationType


def test_production_settings_reject_insecure_defaults():
    with pytest.raises(ValueError, match="SECRET_KEY"):
        Settings(ENVIRONMENT="production", DATABASE_URL="postgresql+asyncpg://user:pass@db/campus")
    with pytest.raises(ValueError, match="PostgreSQL"):
        Settings(
            ENVIRONMENT="production",
            SECRET_KEY="this-is-a-unique-test-secret-with-more-than-32-characters",
            DATABASE_URL="sqlite+aiosqlite:///./campusconnect.db",
        )
    with pytest.raises(ValueError, match="CORS_ORIGINS"):
        Settings(
            ENVIRONMENT="production",
            SECRET_KEY="this-is-a-unique-test-secret-with-more-than-32-characters",
            DATABASE_URL="postgresql+asyncpg://user:pass@db/campus",
            CORS_ORIGINS="*",
        )


@pytest.mark.asyncio
async def test_rate_limit_rejects_excess_requests(client, monkeypatch):
    rate_limiter._visits.clear()
    monkeypatch.setattr(settings, "RATE_LIMIT_REQUESTS", 2)
    monkeypatch.setattr(settings, "RATE_LIMIT_WINDOW_SECONDS", 60)
    try:
        assert (await client.get("/api/v1/announcements")).status_code == 200
        assert (await client.get("/api/v1/announcements")).status_code == 200
        blocked = await client.get("/api/v1/announcements")
        assert blocked.status_code == 429
        assert blocked.headers["retry-after"]
    finally:
        rate_limiter._visits.clear()


@pytest.mark.asyncio
async def test_upload_allowlist_and_retention_archives_institutional_content(client, db_session, role_users, monkeypatch):
    unsafe_upload = await client.post(
        "/api/v1/ingestion/upload",
        headers=role_users["moderator"]["headers"],
        data={"source_name": "Campus Noticeboard"},
        files={"file": ("notice.pdf", b"not a PDF", "application/pdf")},
    )
    assert unsafe_upload.status_code == 415

    published = await client.post(
        "/api/v1/ingestion/admin",
        headers=role_users["faculty"]["headers"],
        json={"message_text": "Old official college announcement for retention testing."},
    )
    assert published.status_code == 201
    announcement_id = published.json()["results"][0]["announcement_id"]
    announcement = (await db_session.execute(select(Announcement).where(Announcement.id == announcement_id))).scalars().one()
    announcement.last_detected_at = datetime.now(timezone.utc) - timedelta(days=400)
    db_session.add(Notification(
        user_id=role_users["student"]["user"].id,
        announcement_id=announcement.id,
        title="Expired personal alert",
        message="This record is eligible for retention cleanup.",
        notification_type=NotificationType.NEW_OPPORTUNITY.value,
        created_at=datetime.now(timezone.utc) - timedelta(days=400),
    ))
    for notification in (await db_session.execute(select(Notification))).scalars().all():
        notification.created_at = datetime.now(timezone.utc) - timedelta(days=400)
    await db_session.commit()

    monkeypatch.setattr(settings, "DATA_RETENTION_DAYS", 365)
    denied = await client.post("/api/v1/admin/data-retention/run", headers=role_users["faculty"]["headers"])
    assert denied.status_code == 403
    completed = await client.post("/api/v1/admin/data-retention/run", headers=role_users["admin"]["headers"])
    assert completed.status_code == 200
    assert completed.json()["announcements_archived"] == 1
    assert completed.json()["notifications_deleted"] >= 1

    retained = await client.get(
        f"/api/v1/announcements/{announcement_id}",
        headers=role_users["admin"]["headers"],
    )
    assert retained.status_code == 200
    assert retained.json()["is_archived"] is True
