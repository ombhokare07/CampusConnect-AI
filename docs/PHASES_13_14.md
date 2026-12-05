# Master-plan Phases 13 and 14

The original master plan numbers authentication as **Phase 13** and notifications as **Phase 14**. The repository previously delivered the underlying work earlier in its implementation sequence. This document maps those requirements to the finished CampusConnect components so they remain linked to the project plan.

## Phase 13 — authentication and authorization

- Registration defaults to Student after initial bootstrap; public attempts to self-assign a privileged role are rejected by downgrade.
- Login issues a time-limited JWT with a unique ID. Logout revokes that token server-side, and revoked tokens cannot access protected APIs.
- Passwords use bcrypt hashing. Profile editing and password changes require the current authenticated user.
- The backend enforces Student, Moderator, Faculty, HOD, and Administrator role checks for publishing, review, users, devices, sources, and integrations.
- The web client validates the persisted session with `/api/v1/auth/me` before rendering account-only pages. `/saved`, `/notifications`, and `/profile` require login; `/admin` also requires a staff role.
- Audit records capture registration, login successes/failures, logout, profile/password changes, and privileged actions.

Relevant implementation: `backend/app/api/v1/auth.py`, `backend/app/api/deps.py`, `backend/app/api/v1/users.py`, and `frontend/src/components/ProtectedRoute.tsx`.

## Phase 14 — notifications

- New eligible internships/placements/scholarships, hackathons/competitions, workshops/events, and important academic notices create in-app alerts when an announcement becomes a new canonical record.
- Duplicate sightings do not re-notify students.
- Each user can turn alert groups and deadline reminders on or off in the Notifications page.
- An administrator scheduler can invoke the idempotent `POST /api/v1/notifications/dispatch-deadline-reminders` endpoint once per day. Reminders are not duplicated.
- Notification APIs only return the authenticated user's inbox and preferences; no student can retrieve another student's alerts.
- Optional email delivery remains deliberately out of scope until an approved mail provider, sender domain, and consent policy are configured.

Relevant implementation: `backend/app/services/notifications.py`, `backend/app/api/v1/notifications.py`, and `frontend/src/pages/NotificationsPage.tsx`.
