# Master-plan Phase 18 — development governance and release handoff

Section 18 of the master plan defines the development sequence rather than a new end-user module. This document connects that sequence to the implemented CampusConnect system and separates completed code from external launch work.

## Delivery traceability

| Master phase | Delivered capability | Primary evidence |
| --- | --- | --- |
| 1 | Repository structure, configuration, architecture | `README.md`, `docs/ARCHITECTURE.md`, Compose files |
| 2 | Database, migrations, JWT authentication, RBAC | `backend/app/models/`, `alembic/`, auth tests |
| 3 | React dashboard, category pages, responsive layout | `frontend/src/pages/` |
| 4 | Unified FastAPI ingestion adapters and persistence | `backend/app/services/ingestion/` |
| 5 | Gemini/provider abstraction, extraction, date/review behavior | `backend/app/services/ai/` |
| 6 | Exact and conservative near-duplicate handling | `backend/app/services/duplicate_detection.py` |
| 7 | Android notification listener, Room queue, WorkManager sync | `android-collector/` |
| 8 | Provisioning, token rotation/revocation, heartbeat telemetry | `backend/app/api/v1/devices.py` |
| 9 | Administration portal, sources, moderation, governance | `backend/app/api/v1/admin.py`, Admin Panel |
| 10 | Official signed Meta webhook adapter and health status | `backend/app/api/v1/ingestion.py` |
| 11 | In-app alerts, preferences, reminders, analytics | `backend/app/services/notifications.py`, analytics API |
| 12 | Containerization, migration/deploy docs, automated validation | `Dockerfile`s, `docs/DEPLOYMENT.md` |
| 13 | Authentication/authorization linkage and protected client routes | `docs/PHASES_13_14.md` |
| 14 | Notification requirement linkage and personal inbox controls | `docs/PHASES_13_14.md` |
| 15 | Privacy/security hardening and retention | `docs/SECURITY_AND_CLOUD.md` |
| 16 | Cloud-readiness safeguards and deployment blueprint | `render.yaml`, `docs/DEPLOYMENT.md` |
| 17 | Automated and device-test evidence | `docs/PHASE_17_TESTING.md` |

## Release gate

The software implementation is complete. The following external actions remain mandatory before representing it as a live college service:

1. Provision managed PostgreSQL, a production HTTPS domain, and a secret store; set real production values for `SECRET_KEY`, `DATABASE_URL`, CORS, Gemini, and optional Meta variables.
2. Run `alembic upgrade head`, verify `/ready`, and configure backups plus restore testing.
3. Have an authorized administrator provision the dedicated, consented Android device, grant notification access, and complete the physical-device validation in [Phase 17 testing](PHASE_17_TESTING.md). No group-name allowlist is used; Android-collected announcements require moderator review.
4. If Meta is used, complete webhook verification and test a signed event. It remains separate from arbitrary group collection.
5. Obtain institutional consent, set the college-approved retention windows, and schedule the protected deadline-reminder and retention endpoints.
6. Use a shared CDN/API-gateway rate limit before horizontal scaling; the bundled limiter is intentionally a single-process safeguard.

## Completion standard

Do not mark the service as production-live until every release-gate item is evidenced by the college deployment owner. This preserves the project’s core constraints: no unofficial WhatsApp scraping, source-name-agnostic intake with source attribution, original-message preservation, mandatory review of Android-collected announcements, and explicit administrative accountability.
