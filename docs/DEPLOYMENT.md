# Deployment guide

## Production prerequisites

- Managed PostgreSQL with a daily backup policy and point-in-time recovery if available.
- HTTPS domain for the backend, including the Android collector and Meta webhook paths.
- A 32+ character random `SECRET_KEY`; do not use the example or compose fallback value.
- A managed secret store/environment-variable facility for database credentials, Gemini, and optional Meta credentials.

Required production backend variables:

```text
ENVIRONMENT=production
DATABASE_URL=postgresql+asyncpg://USER:PASSWORD@HOST:5432/campusconnect
SECRET_KEY=long-random-secret
CORS_ORIGINS=https://portal.example.edu
```

If the official WhatsApp Business Platform adapter is enabled, set all four `WHATSAPP_*` variables shown in `.env.example`. Production refuses unsigned webhook delivery when `WHATSAPP_APP_SECRET` is absent.

## Docker deployment

1. Copy `.env.example` to a protected deployment environment and supply real secrets.
2. Run `docker compose up -d --build`.
3. Verify `GET /health`, `GET /ready`, `GET /api/v1/health`, the frontend, and `alembic current` from the backend container.
4. Put a TLS-capable reverse proxy/load balancer in front of the frontend and backend. Do not expose PostgreSQL publicly.

The included compose file is appropriate for local/staging use. Its default database password and fallback secret are deliberately unsafe for production. The backend image runs `alembic upgrade head` before starting.

## Render + Vercel alternative

- Deploy `backend/` as a Python web service with start command `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
- Attach a managed PostgreSQL instance and configure `DATABASE_URL` for `asyncpg`.
- Deploy `frontend/` to Vercel. Set `VITE_API_URL=https://api.example.edu/api/v1` during the build and configure the backend's `CORS_ORIGINS` accordingly. `frontend/vercel.json` rewrites deep links to the React application.
- Set Meta's webhook URL to `https://api.example.edu/api/v1/ingestion/whatsapp/webhook` only after its verification challenge succeeds.

## Operations

- Schedule an authenticated daily call to `POST /api/v1/notifications/dispatch-deadline-reminders` using an administrator service token. The endpoint is idempotent.
- Monitor `/ready`, backend error logs, Android-device heartbeat state, review queue volume, rate-limit events, and database storage.
- Configure a shared CDN/API-gateway rate limit before horizontally scaling the backend; the built-in limiter is per process.
- Schedule `POST /api/v1/admin/data-retention/run` with an Administrator service token after the college approves the configured retention windows.
- Back up PostgreSQL before migrations and test restore procedures at least once per term.
- Rotate collector tokens and Meta/LLM credentials immediately after exposure or staff/device turnover.
