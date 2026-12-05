import pytest


@pytest.mark.asyncio
async def test_saved_items_and_application_tracking_are_private_and_persistent(client, role_users):
    published = await client.post(
        "/api/v1/ingestion/admin",
        headers=role_users["faculty"]["headers"],
        json={"message_text": "Internship opportunity available for eligible students."},
    )
    assert published.status_code == 201
    announcement_id = published.json()["results"][0]["announcement_id"]

    saved = await client.post(
        "/api/v1/users/me/saved",
        headers=role_users["student"]["headers"],
        json={"announcement_id": announcement_id, "notes": "Use resume v3."},
    )
    assert saved.status_code == 201
    assert saved.json()["notes"] == "Use resume v3."

    saved_again = await client.post(
        "/api/v1/users/me/saved",
        headers=role_users["student"]["headers"],
        json={"announcement_id": announcement_id, "notes": "Ignored duplicate create note."},
    )
    assert saved_again.status_code == 201
    assert saved_again.json()["notes"] == "Use resume v3."

    note = await client.patch(
        f"/api/v1/users/me/saved/{announcement_id}",
        headers=role_users["student"]["headers"],
        json={"announcement_id": announcement_id, "notes": "Ask placement cell about eligibility."},
    )
    assert note.status_code == 200
    assert note.json()["notes"] == "Ask placement cell about eligibility."

    tracking = await client.put(
        f"/api/v1/users/me/applications/{announcement_id}",
        headers=role_users["student"]["headers"],
        json={"status": "applied", "custom_notes": "Submitted before deadline."},
    )
    assert tracking.status_code == 200
    assert tracking.json()["status"] == "applied"

    # Another user never sees the student's saved item or application tracking.
    other_saved = await client.get("/api/v1/users/me/saved", headers=role_users["faculty"]["headers"])
    other_tracking = await client.get("/api/v1/users/me/applications", headers=role_users["faculty"]["headers"])
    assert other_saved.json() == []
    assert other_tracking.json() == []

    removed = await client.delete(
        f"/api/v1/users/me/saved/{announcement_id}", headers=role_users["student"]["headers"]
    )
    assert removed.status_code == 204
    assert (await client.get("/api/v1/users/me/saved", headers=role_users["student"]["headers"])).json() == []
