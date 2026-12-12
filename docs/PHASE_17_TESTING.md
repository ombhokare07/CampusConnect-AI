# Master-plan Phase 17 — testing evidence

## Automated backend coverage

The Python test suite covers:

- Android-device authentication, device provisioning, token rotation/revocation, payload-device mismatches, and Android ingestion idempotency.
- Acceptance of unfamiliar source names without a group allowlist, casual/placeholder filtering, mandatory Android-announcement review, exact and near-duplicate handling, raw-message persistence, and canonical source lineage.
- Official WhatsApp webhook verification, invalid/missing signatures, malformed requests, and adapter ingestion.
- AI fallback extraction, ambiguous deadline review routing, and a simulated Gemini-provider outage.
- Schema migrations, uniqueness constraints, authentication, revoked sessions, protected roles/routes, notification preference behavior, idempotent deadline alerts, analytics privacy, upload restrictions, retention, and rate limiting.
- Search behavior and administrative workflows.

Run from `backend/`:

```bash
pytest -q
```

## Frontend and deployment verification

Run from `frontend/`:

```bash
npm run build
```

The production build type-checks the React application and generates the deployable bundle. Validate container definitions with `docker compose config --quiet` and the migration chain with `alembic heads` from `backend/`.

## Android collector verification

The native unit tests cover package filtering, incomplete previews, WhatsApp Business notifications, empty payload rejection, and deterministic local duplicate IDs. Run them from `android-collector/` in PowerShell:

```powershell
.\gradlew.bat testDebugUnitTest
```

The checked-in Gradle wrapper can run the Android unit tests and assemble the debug APK. These checks do not replace the physical-device checklist below.

## Required physical-device checks

1. Enable notification access on the dedicated, consented device; no group-name allowlist is configured.
2. Send an eligible announcement from an unfamiliar group name, then confirm it is ingested once with correct source lineage and remains pending moderator review.
3. Send a duplicate, disable network, re-enable network, and verify Room retry/synchronization behavior.
4. Test hidden previews, muted/disabled notifications, invalid device credentials, token rotation, and revocation.
5. Confirm casual chat and placeholders do not create announcements, and verify that notification previews are collected only on the designated device/account.

These checks require a real authorized Android device and WhatsApp notification delivery; they cannot be truthfully emulated by the backend test suite.
