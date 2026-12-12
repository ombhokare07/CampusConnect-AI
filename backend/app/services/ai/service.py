"""Provider-agnostic announcement intelligence for the ingestion pipeline.

Gemini is used when credentials are configured.  The local analyser is deliberately
conservative: it extracts only text that is present in the source and labels its
result as a fallback so moderators can distinguish it from an LLM result.
"""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, time, timezone
from typing import Any, Protocol
from zoneinfo import ZoneInfo

from app.core.config import settings
from app.models.announcement import AnnouncementCategory, AnnouncementPriority


INDIA_TZ = ZoneInfo("Asia/Kolkata")
URL_RE = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
PHONE_RE = re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)")
DATE_RE = re.compile(
    r"\b(?:(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?|"
    r"(\d{1,2})(?:st|nd|rd|th)?\s+"
    r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)(?:\s+(\d{4}))?)\b",
    re.IGNORECASE,
)
TIME_RE = re.compile(r"\b(\d{1,2})(?::(\d{2}))?\s*(a\.?(?:m)\.?|p\.?(?:m)\.?)\b", re.IGNORECASE)

CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    AnnouncementCategory.INTERNSHIP.value: ("internship", "intern ", "stipend"),
    AnnouncementCategory.PLACEMENT.value: ("placement", "campus drive", "recruitment", "lpa"),
    AnnouncementCategory.HACKATHON.value: ("hackathon", "smart india hackathon", "sih"),
    AnnouncementCategory.COMPETITION.value: ("competition", "contest", "icpc", "coding challenge"),
    AnnouncementCategory.WORKSHOP.value: ("workshop", "bootcamp", "hands-on"),
    AnnouncementCategory.SEMINAR.value: ("seminar", "webinar", "guest lecture"),
    AnnouncementCategory.TECHNICAL_EVENT.value: ("technical event", "tech fest", "techfest"),
    AnnouncementCategory.CULTURAL_ACTIVITY.value: ("cultural", "dance", "music", "festival"),
    AnnouncementCategory.SPORTS.value: ("sports", "cricket", "football", "tournament"),
    AnnouncementCategory.ACADEMIC_NOTICE.value: ("academic", "department notice", "hod"),
    AnnouncementCategory.EXAMINATION.value: ("examination", "exam", "timetable", "hall ticket", "practical"),
    AnnouncementCategory.ASSIGNMENT.value: ("assignment", "submission", "journal"),
    AnnouncementCategory.SCHOLARSHIP.value: ("scholarship", "mahadbt", "fellowship"),
}

MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}


@dataclass(slots=True)
class AIAnalysisResult:
    title: str
    category: str
    summary: str
    priority: str
    extracted_data: dict[str, Any] = field(default_factory=dict)
    deadline: datetime | None = None
    event_date: datetime | None = None
    application_url: str | None = None
    contact_info: str | None = None
    confidence_score: float = 0.0
    needs_review: bool = True
    review_reason: str | None = None


class AIProvider(Protocol):
    async def analyze(self, message_text: str, received_at: datetime) -> AIAnalysisResult: ...


def _first_meaningful_line(text: str) -> str:
    for line in text.splitlines():
        line = line.strip(" -•\t")
        if len(line) >= 6:
            return line[:300]
    return text.strip()[:300] or "Untitled announcement"


def _language(text: str) -> str:
    if re.search(r"[\u0900-\u097f]", text):
        # Hindi and Marathi share Devanagari. Do not claim a more precise result
        # without provider confidence.
        return "Devanagari (Hindi/Marathi possible)"
    return "English or Latin-script"


def _parse_date_match(match: re.Match[str], reference: datetime) -> tuple[datetime | None, bool]:
    """Return Asia/Kolkata datetime and whether the year had to be inferred."""
    try:
        if match.group(1):
            day, month = int(match.group(1)), int(match.group(2))
            raw_year = match.group(3)
        else:
            day = int(match.group(4))
            month = MONTHS[match.group(5).lower()[:3]]
            raw_year = match.group(6)
        inferred_year = raw_year is None
        year = reference.astimezone(INDIA_TZ).year if inferred_year else int(raw_year)
        if year < 100:
            year += 2000
        parsed = datetime(year, month, day, tzinfo=INDIA_TZ)
        # For an unqualified date far in the past, a future deadline is normally
        # next year. It remains reviewable because the source omitted its year.
        if inferred_year and parsed < reference.astimezone(INDIA_TZ).replace(tzinfo=INDIA_TZ):
            parsed = parsed.replace(year=year + 1)
        return parsed, inferred_year
    except (KeyError, ValueError):
        return None, True


def _summary(text: str) -> str:
    normalised = " ".join(text.split())
    if len(normalised) <= 300:
        return normalised
    sentence_end = re.search(r"[.!?](?:\s|$)", normalised[:300])
    return normalised[: sentence_end.end()].strip() if sentence_end else normalised[:297].rstrip() + "..."


class RuleBasedProvider:
    """Safe fallback used in development or when Gemini is temporarily unavailable."""

    async def analyze(self, message_text: str, received_at: datetime) -> AIAnalysisResult:
        text = message_text.strip()
        lower = text.lower()
        hits = {
            category: sum(keyword in lower for keyword in keywords)
            for category, keywords in CATEGORY_KEYWORDS.items()
        }
        # An explicitly stated category takes priority over inferred keywords.
        explicit_category = re.search(
            r"(?im)^\s*category\s*:\s*(.+?)\s*$",
            text,
        )
        category_values = {item.value.lower(): item.value for item in AnnouncementCategory}
        explicit_value = (
            explicit_category.group(1).strip().lower()
            if explicit_category
            else None
        )
        if explicit_value in category_values:
            category = category_values[explicit_value]
            hit_count = max(hits.get(category, 0), 2)
        else:
            category, hit_count = max(hits.items(), key=lambda item: item[1])
            if not hit_count:
                category = AnnouncementCategory.GENERAL_ANNOUNCEMENT.value

        urls = URL_RE.findall(text)
        contacts = list(dict.fromkeys(EMAIL_RE.findall(text) + PHONE_RE.findall(text)))
        date_matches = list(DATE_RE.finditer(text))
        parsed_dates = [_parse_date_match(match, received_at) for match in date_matches]
        valid_dates = [(value, inferred) for value, inferred in parsed_dates if value]
        deadline = None
        event_date = None
        ambiguous_date = any(inferred for _, inferred in valid_dates)
        # Associate each date with its own labelled line.
        for match, (value, _inferred) in zip(date_matches, parsed_dates):
            if not value:
                continue
            line_start = text.rfind("\n", 0, match.start()) + 1
            line_end = text.find("\n", match.end())
            if line_end == -1:
                line_end = len(text)
            line = text[line_start:line_end].lower()
            if any(word in line for word in (
                "deadline", "last date", "apply by", "register by",
                "submit by", "registration closes", "closing date",
            )):
                deadline = value
            elif any(word in line for word in (
                "event date", "event:", "date:",
            )):
                if event_date is None:
                    event_date = value
        # Preserve a sensible fallback when the message has no explicit event-date label.
        if event_date is None and valid_dates:
            event_date = valid_dates[0][0]

        priority = AnnouncementPriority.MEDIUM.value
        if any(word in lower for word in ("urgent", "immediately", "today", "last date", "final reminder")):
            priority = AnnouncementPriority.HIGH.value
        if any(word in lower for word in ("critical", "mandatory", "must attend")):
            priority = AnnouncementPriority.CRITICAL.value
        if deadline and (deadline.astimezone(INDIA_TZ).date() - received_at.astimezone(INDIA_TZ).date()).days <= 2:
            priority = AnnouncementPriority.CRITICAL.value

        fields: dict[str, Any] = {
            "provider": "rule_based_fallback",
            "original_language": _language(text),
            "classification_confidence": round(0.45 + min(hit_count, 3) * 0.12, 2) if hit_count else 0.35,
            "extraction_confidence": 0.6 if (urls or valid_dates or contacts) else 0.4,
            "application_urls": urls,
            "contact_information": contacts,
            "detected_dates": [value.isoformat() for value, _ in valid_dates],
        }
        category_fields = {
            AnnouncementCategory.INTERNSHIP.value: ("company", "role", "required_skills", "eligibility", "location", "stipend", "duration"),
            AnnouncementCategory.HACKATHON.value: ("name", "organizer", "theme", "prize_pool", "team_size", "eligibility"),
            AnnouncementCategory.WORKSHOP.value: ("topic", "speaker", "organizer", "venue", "certification_information"),
            AnnouncementCategory.ACADEMIC_NOTICE.value: ("subject", "department", "instructions", "academic_year"),
        }
        fields["missing_fields"] = list(category_fields.get(category, ()))
        fields["review_recommendation"] = "required" if (ambiguous_date or hit_count < 2) else "recommended"

        confidence = min(fields["classification_confidence"], fields["extraction_confidence"])
        reason = "ambiguous_date" if ambiguous_date else "low_ai_confidence"
        return AIAnalysisResult(
            title=_first_meaningful_line(text),
            category=category,
            summary=_summary(text),
            priority=priority,
            extracted_data=fields,
            deadline=deadline,
            event_date=event_date,
            application_url=urls[0] if urls else None,
            contact_info=", ".join(contacts) or None,
            confidence_score=confidence,
            needs_review=confidence < settings.AI_REVIEW_CONFIDENCE_THRESHOLD or ambiguous_date,
            review_reason=reason,
        )


class GeminiProvider:
    """Gemini JSON provider. Importing the SDK lazily keeps local development usable."""

    async def analyze(self, message_text: str, received_at: datetime) -> AIAnalysisResult:
        raw = await asyncio.to_thread(self._generate, message_text, received_at)
        return self._parse_response(raw, message_text, received_at)

    def _generate(self, message_text: str, received_at: datetime) -> str:
        from google import genai

        prompt = f"""You are CampusConnect AI. Analyze this college announcement. Preserve the original message and NEVER invent a value. Use null for unsupported or missing data. Dates are in Asia/Kolkata; flag omitted-year or ambiguous dates. Return JSON only with title, category, summary, priority, deadline, event_date, application_url, contact_info, extracted_data, classification_confidence, extraction_confidence, missing_fields, review_recommendation. category must be one of {[c.value for c in AnnouncementCategory]}; priority one of {[p.value for p in AnnouncementPriority]}.\n\nReceived at: {received_at.astimezone(INDIA_TZ).isoformat()}\nMessage:\n{message_text}"""
        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config={"response_mime_type": "application/json"},
        )
        return response.text

    def _parse_response(self, raw: str, original: str, received_at: datetime) -> AIAnalysisResult:
        data = json.loads(raw)
        categories = {item.value for item in AnnouncementCategory}
        priorities = {item.value for item in AnnouncementPriority}
        category = data.get("category") if data.get("category") in categories else AnnouncementCategory.OTHER.value
        priority = data.get("priority") if data.get("priority") in priorities else AnnouncementPriority.MEDIUM.value
        def parse_iso(value: Any) -> datetime | None:
            if not isinstance(value, str):
                return None
            try:
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                return parsed if parsed.tzinfo else parsed.replace(tzinfo=INDIA_TZ)
            except ValueError:
                return None
        extracted = data.get("extracted_data") if isinstance(data.get("extracted_data"), dict) else {}
        extracted.update({
            "provider": "gemini",
            "original_language": _language(original),
            "classification_confidence": float(data.get("classification_confidence", 0)),
            "extraction_confidence": float(data.get("extraction_confidence", 0)),
            "missing_fields": data.get("missing_fields") if isinstance(data.get("missing_fields"), list) else [],
            "review_recommendation": data.get("review_recommendation", "recommended"),
        })
        confidence = min(max(extracted["classification_confidence"], 0), 1, max(extracted["extraction_confidence"], 0))
        uncertain_category = category in {
            AnnouncementCategory.GENERAL_ANNOUNCEMENT.value,
            AnnouncementCategory.OTHER.value,
        }
        return AIAnalysisResult(
            title=str(data.get("title") or _first_meaningful_line(original))[:300],
            category=category,
            summary=str(data.get("summary") or _summary(original)),
            priority=priority,
            extracted_data=extracted,
            deadline=parse_iso(data.get("deadline")),
            event_date=parse_iso(data.get("event_date")),
            application_url=data.get("application_url") if isinstance(data.get("application_url"), str) else None,
            contact_info=data.get("contact_info") if isinstance(data.get("contact_info"), str) else None,
            confidence_score=confidence,
            needs_review=(
                confidence < settings.AI_REVIEW_CONFIDENCE_THRESHOLD
                or uncertain_category
                or extracted["review_recommendation"] == "required"
            ),
            review_reason=(
                "uncertain_category"
                if uncertain_category
                else "low_ai_confidence"
                if confidence < settings.AI_REVIEW_CONFIDENCE_THRESHOLD
                else "required_review"
            ),
        )


class AIProcessingService:
    @staticmethod
    async def analyze(message_text: str, received_at: datetime) -> AIAnalysisResult:
        provider: AIProvider = GeminiProvider() if settings.GEMINI_API_KEY else RuleBasedProvider()
        try:
            return await provider.analyze(message_text, received_at)
        except Exception:
            # A Gemini outage must not discard a preserved source message. The
            # fallback and review marker make this degraded result transparent.
            result = await RuleBasedProvider().analyze(message_text, received_at)
            result.extracted_data["provider_error"] = "Gemini unavailable; fallback used."
            result.needs_review = True
            result.review_reason = "ai_provider_unavailable"
            return result
