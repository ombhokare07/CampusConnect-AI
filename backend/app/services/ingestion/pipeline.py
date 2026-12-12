import hashlib
import re
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.models.announcement import (
    Announcement,
    AnnouncementCategory,
    AnnouncementPriority,
    AnnouncementSource,
    VerificationStatus,
)
from app.models.message import OriginalMessage
from app.models.processing import ProcessingJob, ProcessingJobStatus, ProcessingLog
from app.models.review import ReviewQueueItem, ReviewStatus
from app.models.source import IngestionSourceType, MessageSource
from app.schemas.ingestion import IngestionResultItem
from app.services.ingestion.adapters import InternalMessageEnvelope
from app.services.ai import AIProcessingService
from app.services.duplicate_detection import DuplicateDetectionService
from app.services.notifications import create_new_announcement_notifications

URL_RE = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
IRRELEVANT_MESSAGE_PATTERNS = (
    re.compile(
        r"^(?:good\s+(?:morning|afternoon|evening)(?:\s+(?:everyone|all|team|friends))?|hi|hello|hey(?:\s+(?:everyone|all|team|friends))?|thanks?|thank\s+you|ok(?:ay)?|bye|goodbye|welcome)[\s!.]*$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^(?:lol|haha|lmao|joke|emoji|react(?:ed)?|sticker|image|photo|video)[\s!.]*$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^(?:happy\s+(?:birthday|bday)\b[\s\S]*|"
        r"thanks?(?:\s+[^.!?]{1,100})?|thank\s+you(?:\s+[^.!?]{1,100})?|"
        r"congrats?(?:ulations)?(?:\s+[^.!?]{1,100})?|"
        r"how\s+(?:are\s+you|was\s+your\s+day)(?:\s+[^.!?]{1,80})?|"
        r"what(?:'s| is)\s+up|see\s+you(?:\s+[^.!?]{1,80})?|"
        r"take\s+care|good\s+night|have\s+a\s+(?:great|good|nice)\s+day|"
        r"(?:i'?m|im)\s+on\s+my\s+way|"
        r"(?:react(?:ed)?|liked|loved|laughed\s+at)\b[\s\S]{0,80})[\s!.?,]*$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^(?:(?:\d+\s+)?(?:new|unread)\s+messages?(?:\s+\(\d+\))?|"
        r"you\s+have\s+\d+\s+(?:new|unread)\s+messages?|"
        r"checking\s+for\s+(?:new\s+)?messages?\.{0,3}|"
        r"you\s+may\s+have\s+new\s+messages?|"
        r"missed\s+(?:(?:voice|video)\s+)?call(?:\s+from\s+[^.!?]+)?)[\s.!]*$",
        re.IGNORECASE,
    ),
)
ANNOUNCEMENT_CUES = re.compile(
    r"\b(?:internship|internships|placement|placements|hackathon|workshop|"
    r"seminar|scholarship|competition|recruitment|job\s+opportunit(?:y|ies)|"
    r"registration|register|apply|application|applications|deadline|last\s+date|"
    r"eligibility|vacancy|vacancies|exam|examination|assignment|submit|submission|"
    r"official\s+notice|students\s+are\s+required|please\s+attend|"
    r"shortlisted|selected\s+candidates)\b",
    re.IGNORECASE,
)
CASUAL_CONVERSATION_CUES = (
    "thanks",
    "thank you",
    "nice work",
    "great job",
    "well done",
    "see you",
    "catch you",
    "take care",
    "how are you",
    "hope you",
    "good night",
    "have a good day",
    "everyone",
    "friends",
    "today",
    "tomorrow",
)


def is_clearly_irrelevant_message(text: str) -> bool:
    stripped = text.strip()
    if len(stripped) < 6:
        return True
    if not any(character.isalnum() for character in stripped):
        return True
    # Never discard a message that contains recognizable announcement cues.
    if ANNOUNCEMENT_CUES.search(stripped):
        return False
    if any(pattern.fullmatch(stripped) for pattern in IRRELEVANT_MESSAGE_PATTERNS):
        return True
    normalized = " ".join(stripped.lower().split())
    casual_cue_count = sum(
        cue in normalized for cue in CASUAL_CONVERSATION_CUES
    )
    # Treat as irrelevant if multiple casual cues are present without announcement content.
    return casual_cue_count >= 2


def is_android_announcement_candidate(text: str) -> bool:
    return bool(ANNOUNCEMENT_CUES.search(text.strip()))


def normalize_message_text(text: str) -> str:
    return " ".join(text.strip().lower().split())


def compute_message_hash(text: str) -> str:
    normalized = normalize_message_text(text)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _infer_baseline_category(text: str) -> str:
    lower = text.lower()
    keyword_map = [
        (AnnouncementCategory.INTERNSHIP.value, ("internship", "intern ", "stipend")),
        (AnnouncementCategory.PLACEMENT.value, ("placement", "lpa", "campus drive", "recruitment", "tpo")),
        (AnnouncementCategory.HACKATHON.value, ("hackathon", "sih", "smart india")),
        (AnnouncementCategory.WORKSHOP.value, ("workshop", "hands-on", "bootcamp")),
        (AnnouncementCategory.SEMINAR.value, ("seminar", "webinar", "guest lecture")),
        (AnnouncementCategory.SCHOLARSHIP.value, ("scholarship", "mahadbt", "fellowship")),
        (AnnouncementCategory.EXAMINATION.value, ("exam", "timetable", "hall ticket", "oral", "practical")),
        (AnnouncementCategory.ASSIGNMENT.value, ("assignment", "submission", "journal")),
        (AnnouncementCategory.COMPETITION.value, ("competition", "contest", "icpc", "coding")),
        (AnnouncementCategory.ACADEMIC_NOTICE.value, ("notice", "hod", "department", "academic")),
    ]
    for category, keywords in keyword_map:
        if any(kw in lower for kw in keywords):
            return category
    return AnnouncementCategory.GENERAL_ANNOUNCEMENT.value


def _extract_baseline_title(text: str, fallback_source: str) -> str:
    for line in text.splitlines():
        cleaned = line.strip()
        if len(cleaned) >= 6:
            return cleaned[:120]
    return f"Announcement from {fallback_source}"[:120]


class IngestionPipelineService:
    """Unified ingestion bus: idempotency, persistence, and canonical linking."""

    @classmethod
    async def ingest_envelope(
        cls,
        db: AsyncSession,
        envelope: InternalMessageEnvelope,
        device_uuid: Optional[UUID] = None,
    ) -> IngestionResultItem:
        if not envelope.message_text or not envelope.message_text.strip():
            return IngestionResultItem(
                status="failed",
                message="Empty message text cannot be ingested.",
            )

        if envelope.source_type == IngestionSourceType.ANDROID_NOTIFICATION.value and (
            envelope.incomplete_content
            or not is_android_announcement_candidate(envelope.message_text)
        ):
            return IngestionResultItem(
                status="ignored_irrelevant",
                message="Android preview did not match announcement cues and was discarded.",
            )

        # Idempotency check on external_message_id
        if envelope.external_message_id:
            existing_ext = await db.execute(
                select(OriginalMessage).where(
                    OriginalMessage.source_type == envelope.source_type,
                    OriginalMessage.source_name == envelope.source_name,
                    OriginalMessage.external_message_id == envelope.external_message_id,
                )
            )
            existing_msg = existing_ext.scalars().first()
            if existing_msg:
                link_res = await db.execute(
                    select(AnnouncementSource).where(
                        AnnouncementSource.original_message_id == existing_msg.id
                    )
                )
                link = link_res.scalars().first()
                return IngestionResultItem(
                    status="duplicate_merged",
                    announcement_id=link.announcement_id if link else None,
                    original_message_id=existing_msg.id,
                    message="Message already ingested (idempotency key match).",
                )

        msg_hash = compute_message_hash(envelope.message_text)

        # Resolve or create MessageSource
        src_res = await db.execute(
            select(MessageSource).where(
                MessageSource.source_type == envelope.source_type,
                MessageSource.source_name == envelope.source_name,
            )
        )
        msg_source = src_res.scalars().first()
        if not msg_source:
            msg_source = MessageSource(
                source_type=envelope.source_type,
                source_name=envelope.source_name,
                is_approved=(
                    envelope.source_type
                    != IngestionSourceType.ANDROID_NOTIFICATION.value
                ),
            )
            db.add(msg_source)
            await db.flush()

        original_msg = OriginalMessage(
            source_id=msg_source.id,
            source_type=envelope.source_type,
            source_name=envelope.source_name,
            message_text=envelope.message_text,
            sender=envelope.sender,
            raw_timestamp=envelope.original_timestamp,
            received_at=envelope.received_at,
            device_id=device_uuid,
            message_hash=msg_hash,
            external_message_id=envelope.external_message_id,
        )
        db.add(original_msg)
        await db.flush()

        job = ProcessingJob(
            original_message_id=original_msg.id,
            job_type="unified_ingestion",
            status=ProcessingJobStatus.PROCESSING.value,
            attempts=1,
            started_at=datetime.now(timezone.utc),
        )
        db.add(job)
        await db.flush()

        if is_clearly_irrelevant_message(envelope.message_text):
            job.status = ProcessingJobStatus.COMPLETED.value
            job.completed_at = datetime.now(timezone.utc)
            db.add(
                ProcessingLog(
                    job_id=job.id,
                    level="INFO",
                    stage="publication_safety",
                    message="Message rejected as clearly irrelevant or casual.",
                    details={"reason": "casual_or_irrelevant"},
                )
            )
            await db.flush()
            return IngestionResultItem(
                status="ignored_irrelevant",
                original_message_id=original_msg.id,
                message="Clearly irrelevant message was preserved in source logs but not published.",
            )

        # Exact hash duplicate check against existing OriginalMessages
        dup_res = await db.execute(
            select(OriginalMessage)
            .where(
                OriginalMessage.message_hash == msg_hash,
                OriginalMessage.id != original_msg.id,
            )
            .order_by(OriginalMessage.received_at.asc())
        )
        prior_msg = dup_res.scalars().first()
        if prior_msg:
            prior_link_res = await db.execute(
                select(AnnouncementSource).where(
                    AnnouncementSource.original_message_id == prior_msg.id
                )
            )
            prior_link = prior_link_res.scalars().first()
            if prior_link:
                ann_res = await db.execute(
                    select(Announcement).where(Announcement.id == prior_link.announcement_id)
                )
                canonical_ann = ann_res.scalars().first()
                if canonical_ann:
                    db.add(
                        AnnouncementSource(
                            announcement_id=canonical_ann.id,
                            original_message_id=original_msg.id,
                            match_confidence=1.0,
                        )
                    )
                    canonical_ann.last_detected_at = datetime.now(timezone.utc)
                    job.status = ProcessingJobStatus.COMPLETED.value
                    job.completed_at = datetime.now(timezone.utc)
                    db.add(
                        ProcessingLog(
                            job_id=job.id,
                            level="INFO",
                            stage="deduplication",
                            message="Exact hash match linked to canonical announcement.",
                            details={"canonical_announcement_id": str(canonical_ann.id)},
                        )
                    )
                    await db.flush()
                    return IngestionResultItem(
                        status="duplicate_merged",
                        announcement_id=canonical_ann.id,
                        original_message_id=original_msg.id,
                        title=canonical_ann.title,
                        category=canonical_ann.category,
                        message="Exact duplicate merged into existing announcement.",
                    )

        # Phase 6 only auto-merges messages that are textually near-identical.
        # A possible, lower-confidence match remains a separate announcement and
        # is routed to a moderator below.
        near_match = await DuplicateDetectionService.find_best_match(
            db, envelope.message_text, original_msg.id
        )
        if near_match and near_match.auto_merge:
            canonical_ann = near_match.announcement
            db.add(
                AnnouncementSource(
                    announcement_id=canonical_ann.id,
                    original_message_id=original_msg.id,
                    match_confidence=near_match.score,
                )
            )
            canonical_ann.last_detected_at = datetime.now(timezone.utc)
            job.status = ProcessingJobStatus.COMPLETED.value
            job.completed_at = datetime.now(timezone.utc)
            db.add(
                ProcessingLog(
                    job_id=job.id,
                    level="INFO",
                    stage="deduplication",
                    message="High-confidence near duplicate linked to canonical announcement.",
                    details={
                        "canonical_announcement_id": str(canonical_ann.id),
                        "match_confidence": near_match.score,
                        "sequence_similarity": near_match.sequence_similarity,
                        "token_similarity": near_match.token_similarity,
                    },
                )
            )
            await db.flush()
            return IngestionResultItem(
                status="duplicate_merged",
                announcement_id=canonical_ann.id,
                original_message_id=original_msg.id,
                title=canonical_ann.title,
                category=canonical_ann.category,
                message="High-confidence near duplicate merged into existing announcement.",
            )

        # Phase 5: enrich each new canonical record through the provider-agnostic
        # AI service. A provider outage returns a transparent conservative fallback,
        # never an invented value or a discarded original message.
        ai_result = await AIProcessingService.analyze(
            envelope.message_text,
            envelope.received_at,
        )
        meta = envelope.metadata or {}
        # Directly supplied faculty metadata is authoritative; it intentionally
        # overrides model output while retaining AI evidence in extracted_data.
        title = meta.get("title") or ai_result.title
        category = meta.get("category") or ai_result.category
        priority = meta.get("priority") or ai_result.priority
        app_url = meta.get("application_url") or ai_result.application_url

        needs_review = (
            bool(meta.get("requires_review"))
            or envelope.incomplete_content
            or envelope.source_type == IngestionSourceType.ANDROID_NOTIFICATION.value
            or (ai_result.needs_review and not bool(meta.get("bypass_ai_review")))
            or near_match is not None
        )
        verification_status = (
            VerificationStatus.PENDING_REVIEW.value
            if needs_review
            else VerificationStatus.VERIFIED.value
        )
        confidence = 0.5 if envelope.incomplete_content else ai_result.confidence_score
        extracted_data = dict(ai_result.extracted_data)
        extracted_data.update(
            {
                "incomplete_content": envelope.incomplete_content,
                "ingestion_source": envelope.source_type,
            }
        )
        if near_match:
            extracted_data["potential_duplicate"] = {
                "canonical_announcement_id": str(near_match.announcement.id),
                "match_confidence": near_match.score,
                "sequence_similarity": near_match.sequence_similarity,
                "token_similarity": near_match.token_similarity,
            }

        announcement = Announcement(
            title=title,
            category=category,
            summary=ai_result.summary,
            full_content=envelope.message_text,
            priority=priority,
            deadline=meta.get("deadline") or ai_result.deadline,
            event_date=meta.get("event_date") or ai_result.event_date,
            application_url=app_url,
            contact_info=meta.get("contact_info") or ai_result.contact_info,
            extracted_data=extracted_data,
            confidence_score=confidence,
            verification_status=verification_status,
            is_pinned=bool(meta.get("is_pinned", False)),
            first_detected_at=envelope.received_at,
            last_detected_at=envelope.received_at,
        )
        db.add(announcement)
        await db.flush()

        db.add(
            AnnouncementSource(
                announcement_id=announcement.id,
                original_message_id=original_msg.id,
                match_confidence=1.0,
            )
        )

        if needs_review:
            if envelope.incomplete_content:
                reason = "incomplete_notification_preview"
            elif meta.get("requires_review"):
                reason = "manual_submission_review"
            elif near_match:
                reason = "potential_duplicate"
            elif envelope.source_type == IngestionSourceType.ANDROID_NOTIFICATION.value:
                reason = "android_notification_requires_moderation"
            else:
                reason = ai_result.review_reason or "low_ai_confidence"
            db.add(
                ReviewQueueItem(
                    announcement_id=announcement.id,
                    reason=reason,
                    status=ReviewStatus.PENDING.value,
                )
            )

        job.status = ProcessingJobStatus.COMPLETED.value
        job.completed_at = datetime.now(timezone.utc)
        db.add(
            ProcessingLog(
                job_id=job.id,
                level="INFO",
                stage="ai_processing",
                message="Created canonical announcement with AI enrichment.",
                details={
                    "announcement_id": str(announcement.id),
                    "category": category,
                    "provider": extracted_data.get("provider"),
                    "confidence": confidence,
                    "needs_review": needs_review,
                    "potential_duplicate": near_match is not None,
                },
            )
        )
        await db.flush()

        # Phase 11: notifications are generated only for a newly created
        # canonical announcement; duplicate source sightings do not spam users.
        await create_new_announcement_notifications(db, announcement)

        return IngestionResultItem(
            status="created",
            announcement_id=announcement.id,
            original_message_id=original_msg.id,
            title=announcement.title,
            category=announcement.category,
            message="Announcement ingested and persisted.",
        )
