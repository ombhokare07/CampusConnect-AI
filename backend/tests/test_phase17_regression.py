import hashlib
import hmac
import json

import pytest

from app.core.config import settings


@pytest.mark.asyncio
async def test_search_filters_and_malformed_webhook_are_handled_safely(client, role_users, monkeypatch):
    first = await client.post(
        "/api/v1/ingestion/admin",
        headers=role_users["faculty"]["headers"],
        json={"message_text": "Quantum Computing Workshop registration is open."},
    )
    second = await client.post(
        "/api/v1/ingestion/admin",
        headers=role_users["faculty"]["headers"],
        json={"message_text": "Annual sports day volunteer registration is open."},
    )
    assert first.status_code == second.status_code == 201

    searched = await client.get("/api/v1/announcements", params={"search": "Quantum", "page_size": 20})
    assert searched.status_code == 200
    assert searched.json()["total"] == 1
    assert searched.json()["items"][0]["title"].lower().startswith("quantum")

    monkeypatch.setattr(settings, "WHATSAPP_APP_SECRET", "test-secret")
    malformed_body = b"not-json"
    signature = "sha256=" + hmac.new(b"test-secret", malformed_body, hashlib.sha256).hexdigest()
    malformed = await client.post(
        "/api/v1/ingestion/whatsapp/webhook",
        content=malformed_body,
        headers={"Content-Type": "application/json", "X-Hub-Signature-256": signature},
    )
    assert malformed.status_code == 400

    unsigned = await client.post(
        "/api/v1/ingestion/whatsapp/webhook",
        content=json.dumps({"entry": []}).encode(),
        headers={"Content-Type": "application/json"},
    )
    assert unsigned.status_code == 401
