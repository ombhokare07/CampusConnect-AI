import hashlib
import hmac
import json
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.core.config import settings
from app.models.device import AndroidDevice
from app.models.message import OriginalMessage
from app.models.review import ReviewQueueItem
from app.models.source import MessageSource
from app.services.ai import AIProcessingService
from app.services.ai.service import AIAnalysisResult
from app.services.ingestion.pipeline import (
    is_android_announcement_candidate,
    is_clearly_irrelevant_message,
)


@pytest.mark.parametrize(
    "message",
    [
        "Thanks everyone, nice work today, see you tomorrow!",
        "Great job team, catch you later, take care!",
        "Hello friends, how are you all doing today?",
        "Happy birthday!",
        "Thanks for sharing",
        "Missed voice call",
        "3 new messages",
    ],
)
def test_casual_and_notification_text_is_filtered(message: str):
    assert is_clearly_irrelevant_message(message) is True


@pytest.mark.parametrize(
    "message",
    [
        "Good morning everyone! Google Summer Internship 2027 applications open at https://careers.google.com",
        "Hello students, workshop registration is open. Apply before Friday.",
        "Good afternoon team, placement drive registration starts today.",
    ],
)
def test_greeting_with_real_announcement_is_preserved(message: str):
    assert is_clearly_irrelevant_message(message) is False


@pytest.mark.parametrize(
    "message",
    [
        "Google Summer Internship 2027 applications open",
        "Workshop registration closes Friday",
        "Exam timetable is available",
        "Please attend the official notice meeting",
    ],
)
def test_android_announcement_candidate_requires_recognized_cue(message: str):
    assert is_android_announcement_candidate(message) is True


@pytest.mark.parametrize(
    "message",
    [
        "Happy birthday! See you tomorrow.",
        "The bus is late today",
        "3 new messages",
        "Waiting for this message",
    ],
)
def test_android_non_announcement_is_not_a_candidate(message: str):
    assert is_android_announcement_candidate(message) is False


@pytest.mark.asyncio
async def test_android_ingestion_accepts_unknown_source_and_ignores_non_announcements(
    client: AsyncClient,
    db_session: AsyncSession,
    registered_device: AndroidDevice,
    role_users: dict,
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
                "source_name": "Unlisted Student Group",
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
    assert data["created_count"] == 1
    assert data["results"][0]["status"] == "created"
    assert data["results"][0]["category"] == "Internship"
    assert data["results"][1]["status"] == "ignored_irrelevant"
    assert data["results"][1]["announcement_id"] is None
    assert data["results"][2]["status"] == "ignored_irrelevant"
    assert data["results"][2]["announcement_id"] is None
    assert registered_device.messages_uploaded == 3
    stored_messages = (
        await db_session.execute(select(OriginalMessage).order_by(OriginalMessage.message_text))
    ).scalars().all()
    assert len(stored_messages) == 1
    assert stored_messages[0].message_text == payload["messages"][0]["message_text"]

    announcement_detail = await client.get(
        f"/api/v1/announcements/{data['results'][0]['announcement_id']}",
        headers=role_users["faculty"]["headers"],
    )
    assert announcement_detail.status_code == 200
    assert announcement_detail.json()["source_names"] == ["Unlisted Student Group"]
    source = (
        await db_session.execute(
            select(MessageSource).where(
                MessageSource.source_name == "Unlisted Student Group"
            )
        )
    ).scalars().one()
    assert source.is_approved is False

    # Re-sending same external_message_id must be idempotent
    res_dup = await client.post("/api/v1/ingestion/android", json=payload, headers=headers)
    assert res_dup.status_code == 200
    assert res_dup.json()["results"][0]["status"] == "duplicate_merged"
    assert res_dup.json()["created_count"] == 0
    assert res_dup.json()["processed_count"] == 3


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "message_text",
    [
        "Happy birthday!",
        "Thanks for sharing",
        "Good morning everyone!",
        "How are you doing?",
        "😂😂",
        "👍",
        "Nice work today!",
        "See you tomorrow.",
        "Happy birthday, Mom! Hope you have a wonderful day.",
        "I'm on my way",
        "Reacted 👍 to your message",
        "3 new messages",
        "2 unread messages",
        "New messages",
        "Missed voice call",
        "Missed call from Alex",
    ],
)
async def test_casual_message_from_any_group_is_discarded_before_persistence(
    message_text: str,
    client: AsyncClient,
    db_session: AsyncSession,
    registered_device: AndroidDevice,
):
    headers = {
        "X-Device-ID": registered_device.device_id,
        "X-Device-Token": "super-secret-device-token",
    }
    response = await client.post(
        "/api/v1/ingestion/android",
        headers=headers,
        json={
            "device_id": registered_device.device_id,
            "messages": [
                {
                    "source_type": "android_notification",
                    "source_name": "Unfamiliar Family Chat",
                    "message_text": message_text,
                    "external_message_id": "casual-001",
                }
            ],
        },
    )

    assert response.status_code == 200
    assert response.json()["processed_count"] == 1
    assert response.json()["created_count"] == 0
    assert response.json()["results"][0]["status"] == "ignored_irrelevant"
    assert response.json()["results"][0]["announcement_id"] is None
    assert response.json()["results"][0]["original_message_id"] is None
    stored = (
        await db_session.execute(
            select(OriginalMessage).where(OriginalMessage.message_text == message_text)
        )
    ).scalars().first()
    assert stored is None

    listing = await client.get("/api/v1/announcements")
    assert listing.status_code == 200
    assert not any(message_text in item["full_content"] for item in listing.json()["items"])


@pytest.mark.asyncio
async def test_registered_device_rejects_invalid_credentials(
    client: AsyncClient, registered_device: AndroidDevice
):
    response = await client.post(
        "/api/v1/ingestion/android",
        headers={
            "X-Device-ID": registered_device.device_id,
            "X-Device-Token": "invalid-device-token",
        },
        json={
            "device_id": registered_device.device_id,
            "messages": [
                {
                    "source_type": "android_notification",
                    "source_name": "Unfamiliar Source",
                    "message_text": "Google internship applications are open.",
                    "external_message_id": "invalid-token-001",
                }
            ],
        },
    )
    assert response.status_code == 401
    assert (
        await client.get("/api/v1/announcements")
    ).json()["total"] == 0


@pytest.mark.asyncio
async def test_high_confidence_android_opportunity_requires_moderator_review(
    client: AsyncClient,
    db_session: AsyncSession,
    registered_device: AndroidDevice,
    role_users: dict,
    monkeypatch,
):
    async def confident_classification(*_args, **_kwargs):
        return AIAnalysisResult(
            title="Google Summer Internship 2027",
            category="Internship",
            summary="Applications are open.",
            priority="Medium",
            application_url="https://careers.google.com",
            confidence_score=0.99,
            needs_review=False,
        )

    monkeypatch.setattr(AIProcessingService, "analyze", confident_classification)
    response = await client.post(
        "/api/v1/ingestion/android",
        headers={
            "X-Device-ID": registered_device.device_id,
            "X-Device-Token": "super-secret-device-token",
        },
        json={
            "device_id": registered_device.device_id,
            "messages": [
                {
                    "source_type": "android_notification",
                    "source_name": "Previously Unknown Opportunity Group",
                    "message_text": (
                        "Google Summer Internship 2027 applications open at "
                        "https://careers.google.com"
                    ),
                    "external_message_id": "moderation-required-001",
                }
            ],
        },
    )

    assert response.status_code == 200
    result = response.json()["results"][0]
    assert result["status"] == "created"
    assert result["category"] == "Internship"
    assert result["announcement_id"] is not None

    detail = await client.get(
        f"/api/v1/announcements/{result['announcement_id']}",
        headers=role_users["faculty"]["headers"],
    )
    assert detail.status_code == 200
    assert detail.json()["verification_status"] == "pending_review"
    assert detail.json()["source_names"] == ["Previously Unknown Opportunity Group"]

    review_item = (
        await db_session.execute(
            select(ReviewQueueItem).where(
                ReviewQueueItem.announcement_id == result["announcement_id"]
            )
        )
    ).scalars().one()
    assert review_item.status == "pending"
    assert review_item.reason == "android_notification_requires_moderation"

    student_listing = await client.get(
        "/api/v1/announcements",
        headers=role_users["student"]["headers"],
    )
    assert str(result["announcement_id"]) not in {
        item["id"] for item in student_listing.json()["items"]
    }


@pytest.mark.asyncio
async def test_ambiguous_notice_is_created_for_review_not_auto_published(
    client: AsyncClient,
    db_session: AsyncSession,
    registered_device: AndroidDevice,
    role_users: dict,
):
    response = await client.post(
        "/api/v1/ingestion/android",
        headers={
            "X-Device-ID": registered_device.device_id,
            "X-Device-Token": "super-secret-device-token",
        },
        json={
            "device_id": registered_device.device_id,
            "messages": [
                {
                    "source_type": "android_notification",
                    "source_name": "Unknown Workshop Group",
                    "message_text": "Workshop registration closes on 15 December.",
                    "external_message_id": "ambiguous-notice-001",
                }
            ],
        },
    )
    assert response.status_code == 200
    result = response.json()["results"][0]
    assert result["status"] == "created"
    assert result["category"] == "Workshop"

    detail = await client.get(
        f"/api/v1/announcements/{result['announcement_id']}",
        headers=role_users["faculty"]["headers"],
    )
    assert detail.status_code == 200
    assert detail.json()["verification_status"] == "pending_review"
    review_item = (
        await db_session.execute(
            select(ReviewQueueItem).where(
                ReviewQueueItem.announcement_id == result["announcement_id"]
            )
        )
    ).scalars().first()
    assert review_item is not None
    assert review_item.status == "pending"

    student_listing = await client.get(
        "/api/v1/announcements",
        headers=role_users["student"]["headers"],
    )
    assert str(result["announcement_id"]) not in {
        item["id"] for item in student_listing.json()["items"]
    }


@pytest.mark.asyncio
async def test_exact_duplicate_across_groups_merges_sources(
    client: AsyncClient, registered_device: AndroidDevice, role_users: dict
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

    detail = await client.get(
        f"/api/v1/announcements/{ann_id}",
        headers=role_users["faculty"]["headers"],
    )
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
                            "metadata": {"display_phone_number": "TE-COMP-OFFICIAL"},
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
    manual_detail = await client.get(
        f"/api/v1/announcements/{manual_id}",
        headers=role_users["faculty"]["headers"],
    )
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

    list_res = await client.get(
        "/api/v1/announcements",
        headers=role_users["faculty"]["headers"],
    )
    assert list_res.status_code == 200
    assert list_res.json()["total"] == 5
