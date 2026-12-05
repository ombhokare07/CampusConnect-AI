from datetime import datetime, timezone
from app.services.ai.service import GeminiProvider, RuleBasedProvider
import pytest

from app.core.config import settings
from app.services.ai import AIProcessingService
from app.services.ai.service import GeminiProvider


@pytest.mark.asyncio
async def test_fallback_extracts_supported_internship_fields_without_fabrication():
    result = await AIProcessingService.analyze(
        "Google Summer Internship: apply by 15 Dec 2027 at "
        "https://careers.google.com. Contact tpo@example.edu.",
        datetime(2027, 11, 20, tzinfo=timezone.utc),
    )

    assert result.category == "Internship"
    assert result.application_url == "https://careers.google.com."
    assert result.deadline is not None
    assert result.deadline.isoformat().startswith("2027-12-15")
    assert result.extracted_data["provider"] in {"rule_based_fallback", "gemini"}
    assert "company" in result.extracted_data["missing_fields"]


@pytest.mark.asyncio
async def test_yearless_date_is_flagged_for_review():
    result = await AIProcessingService.analyze(
        "Workshop registration closes on 15 December. Register at https://example.edu/register",
        datetime(2027, 11, 20, tzinfo=timezone.utc),
    )

    assert result.category == "Workshop"
    assert result.deadline is not None
    assert result.needs_review is True
    assert result.review_reason == "ambiguous_date"


@pytest.mark.asyncio
async def test_unavailable_ai_provider_preserves_message_with_reviewable_fallback(monkeypatch):
    async def unavailable(*_args, **_kwargs):
        raise RuntimeError("provider unavailable")

    monkeypatch.setattr(settings, "GEMINI_API_KEY", "configured-for-test")
    monkeypatch.setattr(GeminiProvider, "analyze", unavailable)
    result = await AIProcessingService.analyze(
        "Hackathon registration is open at https://example.edu/register",
        datetime(2027, 11, 20, tzinfo=timezone.utc),
    )
    assert result.extracted_data["provider"] == "rule_based_fallback"
    assert result.extracted_data["provider_error"] == "Gemini unavailable; fallback used."
    assert result.needs_review is True
    assert result.review_reason == "ai_provider_unavailable"


@pytest.mark.asyncio
async def test_explicit_category_and_separate_dates_are_extracted_correctly():
    result = await RuleBasedProvider().analyze(
        "CAMPUSCONNECT AI INTEGRATION TEST\n"
        "Category: Competition\n"
        "Event: National Hackathon\n"
        "Event Date: 15 December 2026\n"
        "Registration Deadline: 10 December 2026\n",
        datetime(2026, 12, 2, tzinfo=timezone.utc),
    )

    assert result.category == "Competition"

    assert result.deadline is not None
    assert result.deadline.date().isoformat() == "2026-12-10"

    assert result.event_date is not None
    assert result.event_date.date().isoformat() == "2026-12-15"