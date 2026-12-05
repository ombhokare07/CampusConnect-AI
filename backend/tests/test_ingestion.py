import hashlib
import hmac
import json
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.device import AndroidDevice


@pytest.mark.asyncio
async def test_android_ingestion_allowlist_idempotency_and_placeholder(
    client: AsyncClient, db_session: AsyncSession, registered_device: AndroidDevice
):
    headers = {
        "X-Device-ID": registered_device.device_id,
        "X-Device-Token": "super-secret-device-token",
    }

    payload = {
        "device_id": registered_device.device_id,
        "battery_level": 82,
        "app_version": "1.0.1",
        "messages": [
            {
                "source_type": "android_notification",
                "source_name": "TE-COMP-OFFICIAL",
                "message_text": "Google Summer Internship 2027 applications open at https://careers.google.com",
                "sender": "Dr. Sharma",
                "external_message_id": "wa-msg-001",
            },
            {
                "source_type": "android_notification",
                "source_name": "Random Family Chat",
                "message_text": "Happy birthday!",
                "sender": "Mom",
                "external_message_id": "wa-msg-002",
            },
            {
                "source_type": "android_notification",
                "source_name": "TPO-2025-BATCH",
                "message_text": "3 new messages",
                "external_message_id": "wa-msg-003",
            },
        ],
    }

    res = await client.post("/api/v1/ingestion/android", json=payload, headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["processed_count"] == 3
    assert data["created_count"] == 2
    assert data["results"][0]["status"] == "created"
    assert data["results"][0]["category"] == "Internship"
    assert data["results"][1]["status"] == "ignored_unapproved"
    assert data["results"][2]["status"] == "created"

    # Re-sending same external_message_id must be idempotent
    res_dup = await client.post("/api/v1/ingestion/android", json=payload, headers=headers)
    assert res_dup.status_code == 200
    assert res_dup.json()["results"][0]["status"] == "duplicate_merged"

    # Placeholder message should be pending_review
    placeholder_ann_id = data["results"][2]["announcement_id"]
    ann_res = await client.get(f"/api/v1/announcements/{placeholder_ann_id}")
    assert ann_res.status_code == 200
    assert ann_res.json()["verification_status"] == "pending_review"
    assert ann_res.json()["extracted_data"]["incomplete_content"] is True


@pytest.mark.asyncio
async def test_exact_duplicate_across_groups_merges_sources(
    client: AsyncClient, registered_device: AndroidDevice
):
    headers = {
        "X-Device-ID": registered_device.device_id,
        "X-Device-Token": "super-secret-device-token",
    }
    text = "TCS Placement Drive for BE 2027 batch. Register before Friday."

    r1 = await client.post(
        "/api/v1/ingestion/android",
        headers=headers,
        json={
            "device_id": registered_device.device_id,
            "messages": [
                {
                    "source_type": "android_notification",
                    "source_name": "TE-COMP-OFFICIAL",
                    "message_text": text,
                    "external_message_id": "g1-1",
                }
            ],
        },
    )
    assert r1.status_code == 200
    ann_id = r1.json()["results"][0]["announcement_id"]

    r2 = await client.post(
        "/api/v1/ingestion/android",
        headers=headers,
        json={
            "device_id": registered_device.device_id,
            "messages": [
                {
                    "source_type": "android_notification",
                    "source_name": "TPO-2025-BATCH",
                    "message_text": "  TCS   Placement Drive for BE 2027 batch. Register before Friday. ",
                    "external_message_id": "g2-1",
                }
            ],
        },
    )
    assert r2.status_code == 200
    assert r2.json()["merged_count"] == 1
    assert r2.json()["results"][0]["announcement_id"] == ann_id

    detail = await client.get(f"/api/v1/announcements/{ann_id}")
    assert detail.status_code == 200
    assert detail.json()["source_count"] == 2
    assert set(detail.json()["source_names"]) == {"TE-COMP-OFFICIAL", "TPO-2025-BATCH"}


@pytest.mark.asyncio
async def test_near_duplicate_merges_but_shared_company_topic_does_not(
    client: AsyncClient, registered_device: AndroidDevice
):
    headers = {
        "X-Device-ID": registered_device.device_id,
        "X-Device-Token": "super-secret-device-token",
    }
    original = "TCS Placement Drive for BE 2027 batch. Register before Friday."
    first = await client.post(
        "/api/v1/ingestion/android",
        headers=headers,
        json={"device_id": registered_device.device_id, "messages": [{
            "source_type": "android_notification", "source_name": "TE-COMP-OFFICIAL",
            "message_text": original, "external_message_id": "near-1",
        }]},
    )
    announcement_id = first.json()["results"][0]["announcement_id"]

    repost = await client.post(
        "/api/v1/ingestion/android",
        headers=headers,
        json={"device_id": registered_device.device_id, "messages": [{
            "source_type": "android_notification", "source_name": "TPO-2025-BATCH",
            "message_text": "TCS Placement Drive for BE 2027 batch. Register before Friday - final reminder.",
            "external_message_id": "near-2",
        }]},
    )
    assert repost.status_code == 200
    assert repost.json()["results"][0]["status"] == "duplicate_merged"
    assert repost.json()["results"][0]["announcement_id"] == announcement_id

    related_but_distinct = await client.post(
        "/api/v1/ingestion/android",
        headers=headers,
        json={"device_id": registered_device.device_id, "messages": [{
            "source_type": "android_notification", "source_name": "TPO-2025-BATCH",
            "message_text": "TCS will conduct a cloud computing workshop for faculty next month.",
            "external_message_id": "near-3",
        }]},
    )
    assert related_but_distinct.status_code == 200
    assert related_but_distinct.json()["results"][0]["status"] == "created"


@pytest.mark.asyncio
async def test_whatsapp_webhook_verification_and_signature(client: AsyncClient, monkeypatch):
    monkeypatch.setattr(settings, "WHATSAPP_WEBHOOK_VERIFY_TOKEN", "verify_123")
    monkeypatch.setattr(settings, "WHATSAPP_APP_SECRET", "app_secret_xyz")

    ok_challenge = await client.get(
        "/api/v1/ingestion/whatsapp/webhook",
        params={"hub.mode": "subscribe", "hub.verify_token": "verify_123", "hub.challenge": "998877"},
    )
    assert ok_challenge.status_code == 200
    assert ok_challenge.text == "998877"

    bad_challenge = await client.get(
        "/api/v1/ingestion/whatsapp/webhook",
        params={"hub.mode": "subscribe", "hub.verify_token": "wrong", "hub.challenge": "998877"},
    )
    assert bad_challenge.status_code == 403

    webhook_body = {
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "metadata": {"display_phone_number": "College TPO Official"},
                            "contacts": [{"wa_id": "919999999999", "profile": {"name": "TPO Bot"}}],
                            "messages": [
                                {
                                    "id": "wamid.12345",
                                    "from": "919999999999",
                                    "timestamp": "1700000000",
                                    "type": "text",
                                    "text": {"body": "Smart India Hackathon 2026 registration deadline extended."},
                                }
                            ],
                        }
                    }
                ]
            }
        ]
    }
    raw = json.dumps(webhook_body).encode("utf-8")
    sig = "sha256=" + hmac.new(b"app_secret_xyz", raw, hashlib.sha256).hexdigest()

    # Invalid signature rejected
    bad_sig_res = await client.post(
        "/api/v1/ingestion/whatsapp/webhook",
        content=raw,
        headers={"Content-Type": "application/json", "X-Hub-Signature-256": "sha256=deadbeef"},
    )
    assert bad_sig_res.status_code == 401

    # Valid signature accepted
    good_res = await client.post(
        "/api/v1/ingestion/whatsapp/webhook",
        content=raw,
        headers={"Content-Type": "application/json", "X-Hub-Signature-256": sig},
    )
    assert good_res.status_code == 200
    assert good_res.json()["created_count"] == 1
    assert good_res.json()["results"][0]["category"] == "Hackathon"


@pytest.mark.asyncio
async def test_admin_manual_import_upload_and_status_endpoints(client: AsyncClient, role_users: dict):
    # Student cannot publish via /admin
    r_forbidden = await client.post(
        "/api/v1/ingestion/admin",
        headers=role_users["student"]["headers"],
        json={"message_text": "Unauthorized notice"},
    )
    assert r_forbidden.status_code == 403

    # HOD can publish directly
    r_hod = await client.post(
        "/api/v1/ingestion/admin",
        headers=role_users["hod"]["headers"],
        json={
            "title": "Winter 2026 Practical Exam Schedule",
            "category": "Examination",
            "priority": "High",
            "message_text": "Practical exams start 14 Dec 2026.",
            "is_pinned": True,
        },
    )
    assert r_hod.status_code == 201
    assert r_hod.json()["created_count"] == 1

    # Student can submit via /manual (routed to pending_review)
    r_manual = await client.post(
        "/api/v1/ingestion/manual",
        headers=role_users["student"]["headers"],
        json={
            "source_name": "SE-IT-UNOFFICIAL",
            "message_text": "Workshop on Docker & Kubernetes tomorrow at 2 PM in Lab 3.",
        },
    )
    assert r_manual.status_code == 201
    manual_id = r_manual.json()["results"][0]["announcement_id"]
    manual_detail = await client.get(f"/api/v1/announcements/{manual_id}")
    assert manual_detail.json()["verification_status"] == "pending_review"

    # Historical WhatsApp .txt import
    chat_log = (
        "24/11/2026, 10:15 - Dr. Sharma: Scholarship renewal deadline is 18 Dec.\n"
        "Please submit MahaDBT forms.\n"
        "24/11/2026, 10:20 - TPO: Microsoft internship link https://careers.microsoft.com\n"
    )
    r_import = await client.post(
        "/api/v1/ingestion/import",
        headers=role_users["faculty"]["headers"],
        json={"source_name": "TE-COMP-EXPORT", "raw_export_text": chat_log},
    )
    assert r_import.status_code == 200
    assert r_import.json()["processed_count"] == 2
    assert r_import.json()["created_count"] == 2

    # Document upload
    r_upload = await client.post(
        "/api/v1/ingestion/upload",
        headers=role_users["moderator"]["headers"],
        data={"source_name": "Noticeboard Scan"},
        files={"file": ("notice.txt", b"Seminar on Quantum Computing on Friday.", "text/plain")},
    )
    assert r_upload.status_code == 200
    assert r_upload.json()["created_count"] == 1

    # Status & Announcements listing
    status_res = await client.get("/api/v1/ingestion/status", headers=role_users["faculty"]["headers"])
    assert status_res.status_code == 200
    assert status_res.json()["total_messages_ingested"] == 5
    assert status_res.json()["total_announcements_created"] == 5

    list_res = await client.get("/api/v1/announcements")
    assert list_res.status_code == 200
    assert list_res.json()["total"] == 5
