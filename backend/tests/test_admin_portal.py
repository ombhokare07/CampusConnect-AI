import pytest
from sqlalchemy.future import select

from app.models.announcement import Announcement
from app.models.review import ReviewQueueItem


@pytest.mark.asyncio
async def test_staff_can_manage_sources_review_and_curated_announcements(client, db_session, role_users):
    denied = await client.get("/api/v1/admin/sources", headers=role_users["student"]["headers"])
    assert denied.status_code == 403

    create_source = await client.post(
        "/api/v1/admin/sources",
        headers=role_users["faculty"]["headers"],
        json={"source_type": "android_notification", "source_name": "Official Placement Group"},
    )
    assert create_source.status_code == 201
    source = create_source.json()
    disabled = await client.patch(
        f"/api/v1/admin/sources/{source['id']}",
        headers=role_users["faculty"]["headers"],
        json={"is_approved": False},
    )
    assert disabled.status_code == 200
    assert disabled.json()["is_approved"] is False

    published = await client.post(
        "/api/v1/ingestion/admin",
        headers=role_users["hod"]["headers"],
        json={"title": "Verified workshop", "message_text": "Official workshop notice", "is_pinned": True},
    )
    assert published.status_code == 201
    announcement_id = published.json()["results"][0]["announcement_id"]
    updated = await client.patch(
        f"/api/v1/announcements/{announcement_id}",
        headers=role_users["faculty"]["headers"],
        json={"priority": "High", "is_archived": True},
    )
    assert updated.status_code == 200
    assert updated.json()["priority"] == "High"
    assert updated.json()["is_archived"] is True

    verification_bypass = await client.patch(
        f"/api/v1/announcements/{announcement_id}",
        headers=role_users["faculty"]["headers"],
        json={"verification_status": "verified"},
    )
    assert verification_bypass.status_code == 422

    announcement = (await db_session.execute(select(Announcement).where(Announcement.id == announcement_id))).scalars().one()
    review = ReviewQueueItem(announcement_id=announcement.id, reason="manual_verification")
    db_session.add(review)
    await db_session.commit()
    queue = await client.get("/api/v1/admin/review-queue", headers=role_users["moderator"]["headers"])
    assert queue.status_code == 200
    item = next(entry for entry in queue.json() if entry["id"] == str(review.id))
    resolved = await client.post(
        f"/api/v1/admin/review-queue/{item['id']}/resolve",
        headers=role_users["moderator"]["headers"],
        json={"status": "approved", "resolution_notes": "Checked against HOD circular."},
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "approved"

    overview = await client.get("/api/v1/admin/overview", headers=role_users["faculty"]["headers"])
    assert overview.status_code == 200
    assert overview.json()["approved_sources"] >= 0


@pytest.mark.asyncio
async def test_whatsapp_status_never_exposes_credentials(client, role_users, monkeypatch):
    monkeypatch.setattr("app.api.v1.admin.settings.WHATSAPP_CLOUD_API_TOKEN", "private-token")
    monkeypatch.setattr("app.api.v1.admin.settings.WHATSAPP_PHONE_NUMBER_ID", "phone-id")
    monkeypatch.setattr("app.api.v1.admin.settings.WHATSAPP_APP_SECRET", "app-secret")
    response = await client.get("/api/v1/admin/integrations/whatsapp", headers=role_users["faculty"]["headers"])
    assert response.status_code == 200
    payload = response.json()
    assert payload["access_token_configured"] is True
    assert "private-token" not in response.text
    assert "app-secret" not in response.text
