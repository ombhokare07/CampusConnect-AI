# Phase 5 — AI Classification and Structured Extraction

Every new, non-duplicate message is analysed after its original source record is persisted and before its canonical announcement is created. The original message remains unchanged in `original_messages`; derived values live on `announcements` and in `extracted_data`.

## Provider and fallback behavior

`AIProcessingService` is provider-agnostic. When `GEMINI_API_KEY` is configured it requests structured JSON from Gemini using `GEMINI_MODEL`. The prompt requires null values for unsupported fields, the fixed CampusConnect category and priority vocabularies, Asia/Kolkata date handling, and a review recommendation.

If no key is configured, or Gemini fails, the service uses a conservative local fallback. It only derives category, URLs, contact details and dates that are visibly present in the message. Its records are marked `provider: rule_based_fallback` (and, after provider failure, `provider_error`) and are routed for review when confidence is below `AI_REVIEW_CONFIDENCE_THRESHOLD`.

## Stored intelligence

The announcement stores title, category, concise summary, priority, application URL, contact information, deadline and event date. `extracted_data` also preserves the provider, language signal, classification and extraction confidence, missing fields, detected dates, and review recommendation. Missing fields remain null/absent; no field is fabricated.

## Date and language policy

Dates are normalized with `Asia/Kolkata`. A date without a year is inferred only to make it usable and is explicitly sent to review as ambiguous. The source text is never translated or overwritten. The current fallback detects Devanagari separately from Latin-script text; Gemini can generate a translated summary only when this is added as an explicit user-facing request in a later phase.
