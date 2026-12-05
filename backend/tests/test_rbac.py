import pytest
from fastapi import Depends, FastAPI
from httpx import ASGITransport, AsyncClient

from app.api.deps import get_authenticated_device
from app.models.device import AndroidDevice


@pytest.mark.asyncio
async def test_users_list_rbac(client: AsyncClient, role_users: dict):
    # Student, Moderator, Faculty are forbidden
    for denied_role in ["student", "moderator", "faculty"]:
        res = await client.get("/api/v1/users", headers=role_users[denied_role]["headers"])
        assert res.status_code == 403, f"Expected 403 for {denied_role}"

    # HOD and Admin are allowed
    for allowed_role in ["hod", "admin"]:
        res = await client.get("/api/v1/users", headers=role_users[allowed_role]["headers"])
        assert res.status_code == 200
        assert res.json()["total"] == 5


@pytest.mark.asyncio
async def test_user_profile_isolation_and_role_management(client: AsyncClient, role_users: dict):
    student = role_users["student"]["user"]
    faculty = role_users["faculty"]["user"]

    # Student can view self
    res_self = await client.get(
        f"/api/v1/users/{student.id}", headers=role_users["student"]["headers"]
    )
    assert res_self.status_code == 200

    # Student cannot view faculty
    res_other = await client.get(
        f"/api/v1/users/{faculty.id}", headers=role_users["student"]["headers"]
    )
    assert res_other.status_code == 403

    # HOD cannot change user roles (Admin only)
    res_hod_role = await client.patch(
        f"/api/v1/users/{student.id}/role",
        headers=role_users["hod"]["headers"],
        json={"role": "moderator"},
    )
    assert res_hod_role.status_code == 403

    # Admin can promote student to moderator
    res_admin_role = await client.patch(
        f"/api/v1/users/{student.id}/role",
        headers=role_users["admin"]["headers"],
        json={"role": "moderator"},
    )
    assert res_admin_role.status_code == 200
    assert res_admin_role.json()["role"] == "moderator"

    # Admin cannot demote self
    admin = role_users["admin"]["user"]
    res_self_demote = await client.patch(
        f"/api/v1/users/{admin.id}/role",
        headers=role_users["admin"]["headers"],
        json={"role": "student"},
    )
    assert res_self_demote.status_code == 400

    # HOD can deactivate student, but cannot deactivate admin
    res_hod_deact = await client.patch(
        f"/api/v1/users/{student.id}/status",
        headers=role_users["hod"]["headers"],
        json={"is_active": False},
    )
    assert res_hod_deact.status_code == 200
    assert res_hod_deact.json()["is_active"] is False

    res_hod_admin = await client.patch(
        f"/api/v1/users/{admin.id}/status",
        headers=role_users["hod"]["headers"],
        json={"is_active": False},
    )
    assert res_hod_admin.status_code == 403


@pytest.mark.asyncio
async def test_android_device_auth_dependency(db_session, registered_device: AndroidDevice):
    from app.core.database import get_db

    probe_app = FastAPI()

    @probe_app.get("/device-ping")
    async def device_ping(device: AndroidDevice = Depends(get_authenticated_device)):
        return {"device_id": device.device_id}

    async def override_db():
        yield db_session

    probe_app.dependency_overrides[get_db] = override_db

    async with AsyncClient(transport=ASGITransport(app=probe_app), base_url="http://test") as ac:
        # Missing headers
        r1 = await ac.get("/device-ping")
        assert r1.status_code == 401

        # Wrong token
        r2 = await ac.get(
            "/device-ping",
            headers={"X-Device-ID": "test-android-01", "X-Device-Token": "wrong-token"},
        )
        assert r2.status_code == 401

        # Valid device credentials
        r3 = await ac.get(
            "/device-ping",
            headers={
                "X-Device-ID": "test-android-01",
                "X-Device-Token": "super-secret-device-token",
            },
        )
        assert r3.status_code == 200
        assert r3.json()["device_id"] == "test-android-01"
