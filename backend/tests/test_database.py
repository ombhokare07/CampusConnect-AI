import asyncio
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.security import get_password_hash
from app.models import (
    Announcement,
    AnnouncementSource,
    AndroidDevice,
    ApplicationTracking,
    AuditLog,
    Category,
    IntegrationAccount,
    MessageSource,
    Notification,
    OriginalMessage,
    ProcessingJob,
    ProcessingLog,
    ReviewQueueItem,
    RevokedToken,
    Role,
    SavedAnnouncement,
    User,
)


EXPECTED_TABLES = {
    "users",
    "roles",
    "categories",
    "android_devices",
    "integration_accounts",
    "message_sources",
    "original_messages",
    "processing_jobs",
    "processing_logs",
    "announcements",
    "announcement_sources",
    "saved_announcements",
    "application_tracking",
    "notifications",
    "notification_preferences",
    "review_queue",
    "audit_logs",
    "revoked_tokens",
}


@pytest.mark.asyncio
async def test_alembic_upgrade_creates_all_tables(tmp_path):
    db_file = tmp_path / "alembic_test.db"
    db_url = f"sqlite+aiosqlite:///{db_file}"

    alembic_cfg = Config("alembic.ini")
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)
    await asyncio.to_thread(command.upgrade, alembic_cfg, "head")

    engine = create_async_engine(db_url)
    async with engine.connect() as conn:
        table_names = await conn.run_sync(lambda sync_conn: set(inspect(sync_conn).get_table_names()))
    await engine.dispose()

    assert EXPECTED_TABLES.issubset(table_names)
    async with engine.connect() as conn:
        device_columns = await conn.run_sync(
            lambda sync_conn: {column["name"] for column in inspect(sync_conn).get_columns("android_devices")}
        )
    assert {"last_heartbeat_at", "last_sync_status", "messages_uploaded", "failed_sync_count"}.issubset(device_columns)


@pytest.mark.asyncio
async def test_user_unique_email_constraint(db_session: AsyncSession):
    u1 = User(
        email="dup@campusconnect.edu",
        hashed_password=get_password_hash("Pass1234!"),
        full_name="User One",
    )
    u2 = User(
        email="dup@campusconnect.edu",
        hashed_password=get_password_hash("Pass1234!"),
        full_name="User Two",
    )
    db_session.add(u1)
    await db_session.commit()

    db_session.add(u2)
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()


@pytest.mark.asyncio
async def test_saved_announcement_unique_constraint(db_session: AsyncSession):
    user = User(
        email="saver@campusconnect.edu",
        hashed_password=get_password_hash("Pass1234!"),
        full_name="Saver Student",
    )
    ann = Announcement(
        title="Summer Internship 2026",
        category="Internship",
        summary="Apply for summer internship.",
        full_content="Full internship details here.",
    )
    db_session.add_all([user, ann])
    await db_session.flush()

    s1 = SavedAnnouncement(user_id=user.id, announcement_id=ann.id)
    db_session.add(s1)
    await db_session.commit()

    s2 = SavedAnnouncement(user_id=user.id, announcement_id=ann.id)
    db_session.add(s2)
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()
