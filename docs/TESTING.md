# Testing and release verification

Run backend tests from `backend/`:

```bash
pytest -q
```

Run the frontend production build from `frontend/`:

```bash
npm ci
npm run build
```

The backend suite covers authentication and RBAC, secure device provisioning, Android ingestion/idempotency, official webhook signatures, AI fallback behavior, duplicate handling, administration workflows, notifications/preferences/deadline idempotency, and privacy-safe aggregate analytics.

For the complete Phase 17 coverage map and physical-device checklist, see [Phase 17 testing evidence](PHASE_17_TESTING.md).

Before release, also perform these environment checks:

1. Apply migrations to a copy of production data.
2. Confirm `/health` and `/api/v1/health` behind the real TLS proxy.
3. Provision a test collector, verify one allowed notification reaches the dashboard, then revoke the device and confirm later sync is rejected.
4. Verify Meta's webhook challenge and a signed test event, if enabled.
5. Verify a student cannot see another student's notifications or preference records.
