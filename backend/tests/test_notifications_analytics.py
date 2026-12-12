from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.future import select

from app.models.announcement import Announcement


@pytest.mark.asyncio
async def test_new_opportunity_notifications_preferences_and_deadline_dispatch(client, db_session, role_users):
    anonymous_inbox = await client.get("/api/v1/notifications")
    assert anonymous_inbox.status_code == 401

    created = await client.post(
        "/api/v1/ingestion/admin",
        headers=role_users["faculty"]["headers"],
        json={
            "title": "Campus internship",
            "category": "Internship",
            "message_text": "Internship applications are open for eligible students.",
        },
    )
    assert created.status_code == 201
    announcement_id = created.json()["results"][0]["announcement_id"]

    inbox = await client.get("/api/v1/notifications", headers=role_users["student"]["headers"])
    assert inbox.status_code == 200
    assert len(inbox.json()) == 1
    notification_id = inbox.json()[0]["id"]

    read = await client.patch(f"/api/v1/notifications/{notification_id}/read", headers=role_users["student"]["headers"])
    assert read.status_code == 200
    assert read.json()["is_read"] is True

    preference = await client.put(
        "/api/v1/notifications/preferences/me",
        headers=role_users["student"]["headers"],
        json={"internship_alerts": False},
    )
    assert preference.status_code == 200
    assert preference.json()["internship_alerts"] is False

    next_opportunity = await client.post(
        "/api/v1/ingestion/admin",
        headers=role_users["faculty"]["headers"],
        json={"category": "Internship", "message_text": "Another internship opportunity is now available."},
    )
    assert next_opportunity.status_code == 201
    no_extra_alert = await client.get("/api/v1/notifications", headers=role_users["student"]["headers"])
    assert len(no_extra_alert.json()) == 1

    announcement = (await db_session.execute(select(Announcement).where(Announcement.id == announcement_id))).scalars().one()
    announcement.deadline = datetime.now(timezone.utc) + timedelta(days=1)
    await db_session.commit()
    dispatched = await client.post("/api/v1/notifications/dispatch-deadline-reminders", headers=role_users["admin"]["headers"])
    assert dispatched.status_code == 200
    assert dispatched.json()["created_count"] >= 1
    repeated = await client.post("/api/v1/notifications/dispatch-deadline-reminders", headers=role_users["admin"]["headers"])
    assert repeated.json()["created_count"] == 0

    student_dispatch = await client.post("/api/v1/notifications/dispatch-deadline-reminders", headers=role_users["student"]["headers"])
    assert student_dispatch.status_code == 403


@pytest.mark.asyncio
async def test_analytics_returns_aggregate_data_without_private_message_content(client, role_users):
    published = await client.post(
        "/api/v1/ingestion/admin",
        headers=role_users["hod"]["headers"],
        json={"category": "Hackathon", "message_text": "Campus hackathon registration opens today."},
    )
    assert published.status_code == 201
    analytics = await client.get("/api/v1/analytics/overview?days=30")
    assert analytics.status_code == 200
    body = analytics.json()
    assert body["metrics"]["total_announcements"] == 1
    assert body["category_distribution"] == [{"name": "Hackathon", "count": 1}]
    assert "full_content" not in analytics.text


@pytest.mark.asyncio
async def test_pending_announcements_do_not_create_notifications_or_public_analytics(
    client, db_session, role_users
):
    submitted = await client.post(
        "/api/v1/ingestion/manual",
        headers=role_users["student"]["headers"],
        json={
            "source_name": "Student Submission",
            "message_text": "An uncertain workshop or personal schedule update.",
        },
    )
    assert submitted.status_code == 201

    inbox = await client.get(
        "/api/v1/notifications",
        headers=role_users["student"]["headers"],
    )
    assert inbox.status_code == 200
    assert inbox.json() == []

    analytics = await client.get("/api/v1/analytics/overview?days=30")
    assert analytics.status_code == 200
    assert analytics.json()["metrics"]["total_announcements"] == 0
