# Master-plan Phase 17 — testing evidence

## Automated backend coverage

The Python test suite covers:

- Android-device authentication, device provisioning, token rotation/revocation, payload-device mismatches, and Android ingestion idempotency.
- Source allowlists, empty/hidden notification previews, exact and near-duplicate handling, raw-message persistence, and canonical source lineage.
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

The native unit tests cover package filtering, incomplete previews, WhatsApp Business notifications, empty payload rejection, and deterministic local duplicate IDs. Run them from Android Studio or with a Gradle wrapper:

```bash
./gradlew testDebugUnitTest
```

This workspace currently has Java 21 but does not have a Gradle executable or a checked-in `gradlew` wrapper, so Android unit tests cannot be executed in this environment. This is recorded rather than treated as a passing test. Before release, open `android-collector/` in Android Studio, run the unit tests, then perform the physical-device checklist below.

## Required physical-device checks

1. Enable notification access and an approved group allowlist on the dedicated device.
2. Send an eligible group announcement, then confirm it appears once in the portal with correct source lineage.
3. Send a duplicate, disable network, re-enable network, and verify Room retry/synchronization behavior.
4. Test hidden previews, muted/disabled notifications, invalid device credentials, token rotation, and revocation.
5. Confirm that private/unapproved chats are never queued or transmitted.

These checks require a real authorized Android device and WhatsApp notification delivery; they cannot be truthfully emulated by the backend test suite.
