import logging
from sqlalchemy.future import select
from app.core.database import engine, AsyncSessionLocal, Base
from app.core.config import settings
from app.models.user import UserRole
from app.models.role import Role
from app.models.category import Category
from app.models.announcement import AnnouncementCategory
from app.models.source import MessageSource, IngestionSourceType

logger = logging.getLogger(__name__)


async def init_models():
    """Create local-development tables only; production uses Alembic migrations."""
    if settings.ENVIRONMENT.lower() == "production":
        logger.info("Skipping metadata create_all in production; Alembic owns schema migrations.")
        return
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables initialized successfully.")


async def seed_initial_data():
    """Seed non-secret reference data for local development only.

    Initial privileged users are created through the protected first-registration
    flow. No demo account, password, or Android device credential is generated.
    """
    if settings.ENVIRONMENT.lower() == "production":
        logger.info("Skipping development seed data in production.")
        return
    async with AsyncSessionLocal() as session:
        # Seed roles if empty
        existing_roles = (await session.execute(select(Role))).scalars().all()
        if not existing_roles:
            role_defs = [
                (UserRole.STUDENT.value, "Standard student account", ["announcements:read", "bookmarks:manage", "applications:manage"]),
                (UserRole.MODERATOR.value, "Content moderator for review queue", ["announcements:read", "review_queue:resolve"]),
                (UserRole.FACULTY.value, "Faculty member", ["announcements:read", "announcements:create", "announcements:edit"]),
                (UserRole.HOD.value, "Head of Department", ["announcements:*", "sources:manage", "devices:read", "users:read"]),
                (UserRole.ADMIN.value, "System Administrator", ["*"]),
            ]
            for name, desc, perms in role_defs:
                session.add(Role(name=name, description=desc, permissions=perms))

        # Seed categories if empty
        existing_cats = (await session.execute(select(Category))).scalars().all()
        if not existing_cats:
            for idx, cat in enumerate(AnnouncementCategory):
                slug = cat.value.lower().replace(" ", "_")
                session.add(Category(name=cat.value, slug=slug, display_order=idx))

        existing_sources = (await session.execute(select(MessageSource))).scalars().all()
        if not existing_sources:
            # These are labels only, not credentials. The college must confirm
            # approved sources before a production collector is provisioned.
            sources = [
                MessageSource(
                    source_type=IngestionSourceType.ANDROID_NOTIFICATION.value,
                    source_name="TE-COMP-OFFICIAL",
                    is_approved=True
                ),
                MessageSource(
                    source_type=IngestionSourceType.ANDROID_NOTIFICATION.value,
                    source_name="TPO-2025-BATCH",
                    is_approved=True
                ),
                MessageSource(
                    source_type=IngestionSourceType.ANDROID_NOTIFICATION.value,
                    source_name="AI-DS-DEPARTMENT",
                    is_approved=True
                ),
                MessageSource(
                    source_type=IngestionSourceType.COLLEGE_ADMIN.value,
                    source_name="College Administration Portal",
                    is_approved=True
                )
            ]
            session.add_all(sources)
        await session.commit()
        logger.info("Local reference data initialized successfully.")
