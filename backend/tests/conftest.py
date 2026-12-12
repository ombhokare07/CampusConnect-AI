import os
from typing import AsyncGenerator
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Ensure tests never touch production DB
os.environ.setdefault("ENVIRONMENT", "test")

from app.core.database import Base, get_db
from app.core.security import create_access_token, get_password_hash
from app.main import app
from app.models.user import User, UserRole
from app.models.device import AndroidDevice
from app.core.rate_limit import rate_limiter

DEVICE_TEST_TOKEN = "super-secret-device-token"


@pytest.fixture(autouse=True)
def clear_rate_limiter_state():
    rate_limiter._visits.clear()
    yield
    rate_limiter._visits.clear()


@pytest_asyncio.fixture
async def db_session(tmp_path) -> AsyncGenerator[AsyncSession, None]:
    db_file = tmp_path / "test_campusconnect.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}", echo=False, future=True)
    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with session_factory() as session:
        yield session

    await engine.dispose()


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def role_users(db_session: AsyncSession) -> dict[str, dict]:
    """Create one active user per role and return their User objects + Bearer headers."""
    users_data = {}
    for role in UserRole:
        user = User(
            email=f"{role.value}@campusconnect.edu",
            hashed_password=get_password_hash("TestPass123!"),
            full_name=f"Test {role.value.title()}",
            department="Computer Engineering",
            academic_year="TE" if role == UserRole.STUDENT else None,
            role=role.value,
            is_active=True,
        )
        db_session.add(user)
        await db_session.flush()
        token = create_access_token(subject=str(user.id), extra_claims={"role": user.role})
        users_data[role.value] = {
            "user": user,
            "token": token,
            "headers": {"Authorization": f"Bearer {token}"},
        }
    await db_session.commit()
    return users_data


@pytest_asyncio.fixture
async def registered_device(db_session: AsyncSession) -> AndroidDevice:
    device = AndroidDevice(
        device_id="test-android-01",
        device_name="Test Collector Device",
        auth_token=get_password_hash(DEVICE_TEST_TOKEN),
        is_active=True,
        app_version="1.0.0",
    )
    db_session.add(device)
    await db_session.commit()
    await db_session.refresh(device)
    return device
