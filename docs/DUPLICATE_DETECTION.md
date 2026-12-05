# Phase 6 — Duplicate Detection

CampusConnect preserves every `original_messages` row even when an announcement is cross-posted. Exact duplicates use normalized SHA-256 hashes. Non-identical reposts are compared against recent linked source messages using weighted character-sequence and meaningful-token Jaccard similarity.

Automatic merging requires a combined score of at least `DUPLICATE_AUTO_MERGE_THRESHOLD` (default `0.85`), sequence similarity at least `0.84`, and token similarity at least `0.70`. This prevents messages that merely share a company, topic or category from merging.

Candidates at or above `DUPLICATE_REVIEW_THRESHOLD` (default `0.72`) but below the automatic threshold remain separate. Their evidence is stored in `extracted_data`, and they enter the moderator queue as `potential_duplicate`. Every automatic merge creates an `announcement_sources` link and records match evidence in `processing_logs`.
