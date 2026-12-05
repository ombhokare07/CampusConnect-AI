"""Conservative, explainable near-duplicate detection."""

from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from uuid import UUID

from sqlalchemy import desc
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.core.config import settings
from app.models.announcement import Announcement, AnnouncementSource
from app.models.message import OriginalMessage

TOKEN_RE = re.compile(r"[a-z0-9]{2,}", re.IGNORECASE)
STOP_WORDS = {"the", "and", "for", "with", "this", "that", "from", "your", "are", "was", "will", "you"}


@dataclass(slots=True)
class DuplicateMatch:
    announcement: Announcement
    score: float
    sequence_similarity: float
    token_similarity: float
    auto_merge: bool


def normalized_text(text: str) -> str:
    return " ".join(TOKEN_RE.findall(text.lower()))


def meaningful_tokens(text: str) -> set[str]:
    return {token for token in TOKEN_RE.findall(text.lower()) if token not in STOP_WORDS}


def similarity(left: str, right: str) -> tuple[float, float, float]:
    sequence = SequenceMatcher(None, normalized_text(left), normalized_text(right)).ratio()
    left_tokens, right_tokens = meaningful_tokens(left), meaningful_tokens(right)
    token = len(left_tokens & right_tokens) / len(left_tokens | right_tokens) if left_tokens or right_tokens else 0.0
    return round(0.6 * sequence + 0.4 * token, 4), sequence, token


class DuplicateDetectionService:
    @staticmethod
    async def find_best_match(db: AsyncSession, message_text: str, exclude_message_id: UUID) -> DuplicateMatch | None:
        stmt = (
            select(OriginalMessage, Announcement)
            .join(AnnouncementSource, AnnouncementSource.original_message_id == OriginalMessage.id)
            .join(Announcement, Announcement.id == AnnouncementSource.announcement_id)
            .where(OriginalMessage.id != exclude_message_id)
            .order_by(desc(OriginalMessage.received_at))
            .limit(settings.DUPLICATE_CANDIDATE_LIMIT)
        )
        best: DuplicateMatch | None = None
        for original, announcement in (await db.execute(stmt)).all():
            score, sequence, token = similarity(message_text, original.message_text)
            if score < settings.DUPLICATE_REVIEW_THRESHOLD:
                continue
            candidate = DuplicateMatch(
                announcement=announcement,
                score=score,
                sequence_similarity=sequence,
                token_similarity=token,
                auto_merge=(
                    score >= settings.DUPLICATE_AUTO_MERGE_THRESHOLD
                    and sequence >= 0.84
                    and token >= 0.70
                ),
            )
            if best is None or candidate.score > best.score:
                best = candidate
        return best
