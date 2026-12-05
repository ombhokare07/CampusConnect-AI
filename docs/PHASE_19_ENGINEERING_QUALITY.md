# Master-plan Phase 19 — engineering quality controls

Section 19 of the master plan is a set of engineering rules. This phase links each rule to enforceable CampusConnect behavior rather than treating it as a separate demo feature.

| Rule | CampusConnect implementation/evidence |
| --- | --- |
| Real working features | FastAPI, React, native Kotlin collector, persistence, and container manifests are implemented and verified through the Phase 17 test/build evidence. |
| No fake integrations | The Meta adapter only accepts official signed webhooks; the Android collector uses Android notification APIs. Unsupported group access is not claimed. |
| No hardcoded credentials | Production rejects default secrets; deployment uses environment variables. Startup no longer creates demo accounts, passwords, or a default Android collector credential. |
| No unofficial scraping | The project contains no WhatsApp Web/session/cookie automation; see `docs/ARCHITECTURE.md`. |
| No fabricated extraction | Gemini prompts require null for missing values; provider failure uses a marked conservative fallback and moderator review. |
| Preserve originals | `original_messages` is immutable source lineage; administrator edits affect only the canonical announcement. |
| Modular architecture | API routers, services, models, schemas, Android modules, and React contexts/components are separated by responsibility. |
| Error handling | Validated schemas, authenticated dependencies, guarded provider fallback, webhook HMAC checks, retryable Android sync, health/readiness endpoints, and client error recovery are present. |
| Migrations | Alembic owns production schema migration; `alembic heads` is part of verification. |
| Critical-feature tests | Auth/RBAC, ingestion, deduplication, AI fallback, webhook, device, notification, privacy/security, personalization, and regression tests run through `pytest -q`. |
| Document decisions | Architecture, Android, AI, device, duplicate, security/cloud, release, and testing decision documents live in `docs/`. |
| Preserve working code | Phase 19 changes are additive or targeted: development seed credentials were removed, and existing personal tracking models were connected to authenticated APIs/UI. |
| Inspect before changes | Each phase was implemented after inspection of the active workspace and its existing tests. |
| Frontend/backend synchronization | Saved announcements and application tracking now persist through authenticated `/api/v1/users/me/*` APIs when online, with browser storage only as an offline fallback. |

## Verification

Run from the repository:

```bash
cd backend
pytest -q
alembic heads

cd ../frontend
npm run build

cd ..
docker compose config --quiet
```

The deployment owner must still complete the real-device checks and production release gate in [Phase 17 testing](PHASE_17_TESTING.md) and [Phase 18 governance](PHASE_18_RELEASE_GOVERNANCE.md).
