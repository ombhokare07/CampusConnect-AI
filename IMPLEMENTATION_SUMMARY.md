# CampusConnect AI — Automatic Announcement Expiry (2-Day Grace Period)

## Implementation Summary

This feature implements automatic announcement expiration so that announcements are removed from the active student dashboard exactly 2 days after their applicable deadline, while preserving institutional records and source lineage.

## Existing Architecture Overview

### Retention vs Expiry
- **Retention Service** (`backend/app/services/retention.py`): Archives announcements based on `DATA_RETENTION_DAYS` (default 365 days) using `last_detected_at`. This is a data governance policy for institutional records.
- **Expiry Logic** (new): Hides announcements from students 48 hours after `deadline`. This is a student-facing visibility policy.
- The two are independent: an announcement can be "expired" (hidden from students) but not "archived" (still in active institutional records).

### Key Components
- **Announcement Model**: `deadline`, `event_date`, `is_archived`, `created_at`, `updated_at` — no `expires_at` field.
- **Announcement API**: Public read access with optional authentication; staff-only write access.
- **Frontend**: React context fetches announcements on mount; filters by `is_archived` client-side.

## Files Changed

### Backend

1. **`backend/app/services/expiry.py`** (NEW)
   - Reusable expiry logic: `announcement_expires_at()`, `is_expired()`, `active_announcement_filter()`, `expired_announcement_filter()`
   - `GRACE_PERIOD_DAYS = 2` constant
   - Timezone-aware, SQLite-compatible

2. **`backend/app/schemas/announcement.py`**
   - Added `expires_at: Optional[datetime] = None` to `AnnouncementResponse`

3. **`backend/app/api/v1/announcements.py`**
   - Updated `_to_response()` to compute `expires_at` from deadline
   - `list_announcements`: Added `include_expired` query param; applies `active_announcement_filter()` for students by default
   - `get_announcement`: Returns 404 for students requesting expired announcements; staff can access all

4. **`backend/app/api/v1/analytics.py`**
   - Updated `analytics_overview` to use `active_announcement_filter()` for public metrics

5. **`backend/app/api/v1/notifications.py`**
   - Updated `list_notifications` to filter out notifications for expired announcements

6. **`backend/app/api/deps.py`**
   - Added `get_optional_current_user()` dependency (no 401 on missing/invalid token)
   - Added `oauth2_scheme_optional` with `auto_error=False`

7. **`backend/app/services/retention.py`**
   - Fixed naive/aware datetime comparison bug by adding `_as_utc()` helper and iterating announcements in Python

### Frontend

8. **`frontend/src/types/index.ts`**
   - Added `expires_at: string | null` to `Announcement` interface

9. **`frontend/src/contexts/AnnouncementsContext.tsx`**
   - Added periodic refresh (5 min) and focus-event refresh for authenticated users to clear expired announcements automatically
   - Refreshes active and staff-visible archived records and clears account-specific saved items, applications, and notifications on logout/account changes

10. **`frontend/src/lib/sampleData.ts`**
    - Added `expires_at` to all sample announcements (deadline + 2 days)

11. **Frontend authentication and detail integration**
    - [api.ts] stores the bearer token, parses 401/403/404 API errors, and emits a session-expiration event on 401 responses
    - [AuthContext.tsx] clears expired/revoked sessions and does not discard a valid token for unrelated network failures
    - [AnnouncementDetailPage.tsx] fetches the detail endpoint directly instead of relying only on the cached announcement list
    - [App.tsx] and [Layout.tsx] hide and protect staff-only archive routes

### Tests

11. **`backend/tests/test_announcement_expiry.py`** (NEW)
    - 29 regression tests covering public access, all 11 required test cases, and additional edge cases

## Behavior Details

### Expiry Rules
- **No deadline**: Never expires automatically (visible until manually archived)
- **Future deadline**: Visible
- **Deadline within 48 hours (grace period)**: Visible
- **Deadline exactly 48 hours ago**: **Hidden** (boundary uses `>=` comparison: `now >= deadline + 2 days`)
- **Deadline > 48 hours ago**: Hidden

### Role-Based Access
| Role | List Endpoint | Detail Endpoint |
|------|---------------|-----------------|
| Student (default) | Excludes expired | 404 for expired |
| Student (`include_expired=true`) | Includes expired | 404 for expired |
| Moderator/Faculty/HOD/Admin | Includes expired | 200 for expired |

### Data Preservation
- Expired announcements remain in database with `is_archived=False`
- Source lineage, original messages, audit records untouched
- Retention service continues to archive based on `last_detected_at` independently

## Regression Tests (All Passing)

1. ✅ Announcement without deadline remains visible
2. ✅ Announcement with future deadline remains visible
3. ✅ Announcement within 48-hour grace period remains visible
4. ✅ Announcement exactly at expiry boundary is hidden (documented `>=` rule)
5. ✅ Announcement beyond 48 hours after deadline is hidden from students
6. ✅ Student cannot retrieve expired announcement by ID (404)
7. ✅ Admin/HOD/Faculty/Moderator can retrieve expired records
8. ✅ Manually archived announcements remain hidden from active listings
9. ✅ Pagination totals accurately exclude expired for students
10. ✅ All existing announcement tests continue passing
11. ✅ Retention behavior based on `DATA_RETENTION_DAYS` remains intact

## Limitations & Assumptions

1. **No `expires_at` DB Column**: Expiry computed on-the-fly in SQL (`deadline <= now - 2 days`) and Python. Avoids migration; efficient via index on `deadline`.

2. **Boundary Comparison**: Uses `now >= deadline + 2 days` (expired at the exact moment grace period ends). Alternative (`>`) would keep visible for one extra instant.

3. **Public API Default**: Unauthenticated/public requests receive the same expiry filter as students. Public `include_expired=true` requests cannot override the restriction; authenticated students may use it.

4. **Timezone Handling**: All comparisons use UTC. SQLite stores naive UTC; `_as_utc()` helper normalizes.

5. **Notifications**: Student notification inbox filters expired announcements. Admin dispatch (`/dispatch-deadline-reminders`) creates reminders for all upcoming deadlines regardless of expiry.

6. **Analytics**: Public `/analytics/overview` excludes expired announcements. Admin-specific analytics would need separate endpoint.

7. **Frontend Cache**: Periodic refresh (5 min) + focus refresh ensures expired announcements disappear without manual reload. Stale cache possible for <5 min if tab inactive.

8. **Event Date Ignored**: `event_date` never used for expiry; only `deadline` matters per requirements.

9. **Retention Independence**: `DATA_RETENTION_DAYS` archival unchanged; expired ≠ archived.

10. **Soft Delete Only**: No physical deletion of announcements, sources, or audit logs.

## PowerShell Commands for Local Verification

```powershell
# Backend tests
cd D:\CAMPUSCONNECT AI\backend
python -m pytest tests/ -v --tb=short

# Frontend build
cd D:\CAMPUSCONNECT AI\frontend
npm run build

# Run specific expiry tests
cd D:\CAMPUSCONNECT AI\backend
python -m pytest tests/test_announcement_expiry.py -v
```

## Test Results Summary

- **All 63 backend tests pass**
- **Frontend TypeScript build succeeds** (no type errors)
- **No breaking changes** to existing API contracts
- **Performance**: Expiry filter uses existing `deadline` index; no full-table scans