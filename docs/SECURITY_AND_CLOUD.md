# Master-plan Phases 15 and 16

## Phase 15 — security and privacy

CampusConnect applies the following controls to the collection and dashboard workflow:

- Android collectors require explicit Android notification access, encrypted local credential configuration, HTTPS, and a device-specific token. Group names do not filter ingestion; Android-collected announcements are held for human review. Administrators can rotate or revoke a device.
- The backend enforces JWT authentication, role-based permissions, webhook HMAC validation, input schemas, audit records, and protected web routes.
- An in-process rate limiter returns HTTP `429` with `Retry-After` for excessive API requests. Use a shared CDN/API-gateway rate limit in multi-instance production; the in-process limiter remains defence in depth.
- Text notice uploads are limited to 5 MB and accept only UTF-8 `.txt`, `.md`, `.markdown`, or `.csv` files with an allowed content type. Binary PDF/image OCR is intentionally not accepted without a hardened external worker.
- Retention rules archive old canonical announcements while preserving original-message lineage; they delete expired personal notifications and operational logs. Only an Administrator may execute `POST /api/v1/admin/data-retention/run`, and that action is audit logged.
- The retention executor is the supported administrative data-deletion path. It does not automatically remove source messages because their preservation is an explicit institutional requirement. Colleges should set `DATA_RETENTION_DAYS` and `AUDIT_LOG_RETENTION_DAYS` to their approved policy.

## Phase 16 — cloud deployment

- Production settings reject short/default secrets and SQLite database URLs. Production needs managed PostgreSQL and a unique 32+ character `SECRET_KEY`.
- `/health` is a liveness endpoint. `/ready` and `/api/v1/health` check database reachability and are suitable for load-balancer readiness checks.
- The repository includes backend and frontend container images, an Nginx single-page-app/API proxy, Compose health checks, and a Render Blueprint (`render.yaml`).
- The frontend can be deployed to Vercel with `VITE_API_URL` targeting the HTTPS backend API. The backend's `CORS_ORIGINS` must list the deployed portal origin.
- Schedule the notification and retention endpoints using a protected scheduler/service account, monitor readiness, error logs, device heartbeats, review backlog, and database capacity, and test managed-database restore procedures each term.

See [deployment instructions](DEPLOYMENT.md) and [testing instructions](TESTING.md) for operational commands.
