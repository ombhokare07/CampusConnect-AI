import pytest

from app.models.announcement import Announcement, AnnouncementSource
from app.models.message import OriginalMessage
from app.services.duplicate_detection import DuplicateDetectionService, similarity


def test_similarity_does_not_treat_shared_company_as_duplicate():
    score, sequence, token = similarity(
        "TCS placement drive registration opens for BE students.",
        "TCS announces a cloud computing workshop for faculty next month.",
    )
    assert score < 0.72
    assert sequence < 0.84 or token < 0.70


@pytest.mark.asyncio
async def test_near_duplicate_is_detected_but_topical_message_is_not(db_session):
    first = OriginalMessage(
        source_type="android_notification",
        source_name="TE-COMP-OFFICIAL",
        message_text="TCS Placement Drive for BE 2027 batch. Register before Friday.",
        message_hash="a" * 64,
    )
    canonical = Announcement(
        title="TCS Placement Drive",
        category="Placement",
        summary="TCS drive",
        full_content=first.message_text,
    )
    db_session.add_all([first, canonical])
    await db_session.flush()
    db_session.add(AnnouncementSource(announcement_id=canonical.id, original_message_id=first.id))
    await db_session.commit()

    incoming = OriginalMessage(
        source_type="android_notification",
        source_name="TPO-2025-BATCH",
        message_text="TCS Placement Drive for BE 2027 batch. Register before Friday - final reminder.",
        message_hash="b" * 64,
    )
    db_session.add(incoming)
    await db_session.commit()

    match = await DuplicateDetectionService.find_best_match(
        db_session,
        incoming.message_text,
        exclude_message_id=incoming.id,
    )
    assert match is not None
    assert match.auto_merge is True

    unrelated = await DuplicateDetectionService.find_best_match(
        db_session,
        "TCS will conduct a cloud computing workshop for faculty next month.",
        exclude_message_id=incoming.id,
    )
    assert unrelated is None
