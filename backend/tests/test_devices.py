import pytest
from sqlalchemy.future import select

from app.models.device import AndroidDevice


@pytest.mark.asyncio
async def test_admin_can_provision_rotate_and_revoke_a_device(client, db_session, role_users):
    forbidden = await client.post(
        "/api/v1/devices/provision",
        headers=role_users["student"]["headers"],
        json={"device_name": "Lab Phone"},
    )
    assert forbidden.status_code == 403

    provisioned = await client.post(
        "/api/v1/devices/provision",
        headers=role_users["admin"]["headers"],
        json={"device_name": "Lab Phone", "app_version": "1.0.0"},
    )
    assert provisioned.status_code == 201
    payload = provisioned.json()
    raw_token = payload["device_token"]
    device_id = payload["device"]["device_id"]
    device_uuid = payload["device"]["id"]
    assert payload["device"]["last_sync_status"] == "never"

    stored = (await db_session.execute(select(AndroidDevice).where(AndroidDevice.device_id == device_id))).scalars().one()
    assert stored.auth_token != raw_token
    assert "device_token" not in (await client.get("/api/v1/devices", headers=role_users["admin"]["headers"])).json()[0]

    heartbeat = await client.post(
        "/api/v1/devices/heartbeat",
        headers={"X-Device-ID": device_id, "X-Device-Token": raw_token},
        json={"battery_level": 72, "app_version": "1.0.1", "pending_messages": 3, "uploaded_count": 12},
    )
    assert heartbeat.status_code == 200
    assert heartbeat.json()["last_sync_status"] == "healthy"
    assert heartbeat.json()["messages_uploaded"] == 12

    rotated = await client.post(
        f"/api/v1/devices/{device_uuid}/rotate-token",
        headers=role_users["admin"]["headers"],
    )
    assert rotated.status_code == 200
    new_token = rotated.json()["device_token"]
    old_token = await client.post(
        "/api/v1/devices/heartbeat",
        headers={"X-Device-ID": device_id, "X-Device-Token": raw_token},
        json={},
    )
    assert old_token.status_code == 401

    revoke = await client.post(
        f"/api/v1/devices/{device_uuid}/revoke",
        headers=role_users["admin"]["headers"],
    )
    assert revoke.status_code == 200
    assert revoke.json()["is_active"] is False
    revoked = await client.post(
        "/api/v1/devices/heartbeat",
        headers={"X-Device-ID": device_id, "X-Device-Token": new_token},
        json={},
    )
    assert revoked.status_code == 401


@pytest.mark.asyncio
async def test_android_sync_rejects_mismatched_payload_device_id(client, registered_device):
    response = await client.post(
        "/api/v1/ingestion/android",
        headers={"X-Device-ID": registered_device.device_id, "X-Device-Token": "super-secret-device-token"},
        json={"device_id": "another-device", "messages": []},
    )
    assert response.status_code == 403
