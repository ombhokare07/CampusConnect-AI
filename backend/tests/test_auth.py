import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.core.security import get_password_hash
from app.core.config import settings
from app.models.audit import AuditLog
from app.models.user import User, UserRole


@pytest.mark.asyncio
async def test_register_first_user_and_prevent_privilege_escalation(
    client: AsyncClient, db_session: AsyncSession, monkeypatch
):
    monkeypatch.setattr(settings, "INITIAL_ADMIN_BOOTSTRAP_SECRET", "first-admin-bootstrap")
    # First user in empty DB can bootstrap as admin
    res1 = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "firstadmin@campusconnect.edu",
            "password": "StrongPass123!",
            "full_name": "First Admin",
            "role": "admin",
            "bootstrap_secret": "first-admin-bootstrap",
        },
    )
    assert res1.status_code == 201
    assert res1.json()["role"] == "admin"

    # Subsequent user requesting 'admin' or 'hod' must be downgraded to 'student'
    res2 = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "attacker@campusconnect.edu",
            "password": "StrongPass123!",
            "full_name": "Sneaky Student",
            "role": "admin",
        },
    )
    assert res2.status_code == 201
    assert res2.json()["role"] == "student"

    # Duplicate email rejected
    res_dup = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "attacker@campusconnect.edu",
            "password": "StrongPass123!",
            "full_name": "Duplicate",
        },
    )
    assert res_dup.status_code == 400

    # Weak password rejected
    res_weak = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "weak@campusconnect.edu",
            "password": "short",
            "full_name": "Weak Pass",
        },
    )
    assert res_weak.status_code == 422


@pytest.mark.asyncio
async def test_login_me_profile_update_change_password_and_logout(
    client: AsyncClient, db_session: AsyncSession
):
    user = User(
        email="student1@campusconnect.edu",
        hashed_password=get_password_hash("StudentPass123!"),
        full_name="Riya Patil",
        department="IT",
        academic_year="BE",
        role=UserRole.STUDENT.value,
        is_active=True,
    )
    db_session.add(user)
    await db_session.commit()

    # Invalid password
    bad_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "student1@campusconnect.edu", "password": "WrongPassword1"},
    )
    assert bad_login.status_code == 401

    # Valid login
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": "student1@campusconnect.edu", "password": "StudentPass123!"},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # /me returns user
    me_res = await client.get("/api/v1/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "student1@campusconnect.edu"
    assert me_res.json()["last_login_at"] is not None

    # Update profile
    patch_res = await client.patch(
        "/api/v1/auth/me",
        headers=headers,
        json={"full_name": "Riya A. Patil", "department": "Computer Engineering"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["full_name"] == "Riya A. Patil"
    assert patch_res.json()["department"] == "Computer Engineering"

    # Change password
    pw_res = await client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": "StudentPass123!", "new_password": "NewStrongPass99!"},
    )
    assert pw_res.status_code == 200

    # Password changes invalidate all previously issued tokens.
    old_token_me = await client.get("/api/v1/auth/me", headers=headers)
    assert old_token_me.status_code == 401

    # Login with new password works and the new token can be logged out normally.
    new_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "student1@campusconnect.edu", "password": "NewStrongPass99!"},
    )
    assert new_login.status_code == 200
    new_headers = {"Authorization": f"Bearer {new_login.json()['access_token']}"}

    logout_res = await client.post("/api/v1/auth/logout", headers=new_headers)
    assert logout_res.status_code == 200

    # Revoked token is rejected
    me_after_logout = await client.get("/api/v1/auth/me", headers=new_headers)
    assert me_after_logout.status_code == 401

    # Verify audit logs recorded
    logs = (await db_session.execute(select(AuditLog))).scalars().all()
    actions = {log.action for log in logs}
    assert {"auth.login_failed", "auth.login", "auth.profile_update", "auth.password_change", "auth.logout"}.issubset(
        actions
    )


@pytest.mark.asyncio
async def test_inactive_user_cannot_login(client: AsyncClient, db_session: AsyncSession):
    user = User(
        email="inactive@campusconnect.edu",
        hashed_password=get_password_hash("StudentPass123!"),
        full_name="Inactive User",
        role=UserRole.STUDENT.value,
        is_active=False,
    )
    db_session.add(user)
    await db_session.commit()

    res = await client.post(
        "/api/v1/auth/login",
        json={"email": "inactive@campusconnect.edu", "password": "StudentPass123!"},
    )
    assert res.status_code == 400
