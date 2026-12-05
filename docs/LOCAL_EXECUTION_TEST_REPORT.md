# Local execution test report — 29 November 2026

## Scope and database

The local backend configuration is intentionally SQLite: `backend/campusconnect.db` is preserved and Alembic reports `SQLiteImpl`. No database was deleted, reset, converted, or migrated to PostgreSQL. Docker PostgreSQL was not started.

## Executed checks

| Area | Command | Actual result | Status |
| --- | --- | --- | --- |
| Python environment | `backend\\venv\\Scripts\\python.exe --version` | Python 3.11.9 | Pass |
| Python dependencies | `backend\\venv\\Scripts\\python.exe -m pip check` | `No broken requirements found.` | Pass |
| Timezone support | `python -c "from zoneinfo import ZoneInfo; print(ZoneInfo('Asia/Kolkata'))"` | `Asia/Kolkata` | Pass |
| Auth/RBAC/personalization | `pytest -q tests/test_auth.py tests/test_rbac.py tests/test_personalization.py` | 7 passed | Pass |
| Database/device/ingestion/deduplication | `pytest -q tests/test_database.py tests/test_devices.py tests/test_ingestion.py tests/test_duplicate_detection.py` | 12 passed | Pass |
| Admin/AI/notifications/security/regression | `pytest -q tests/test_admin_portal.py tests/test_ai_processing.py tests/test_notifications_analytics.py tests/test_security_privacy.py tests/test_phase17_regression.py` | 11 passed | Pass |
| Full automated backend coverage | The three test commands above | 30 passed total | Pass |
| Migration revision | `alembic current` and `alembic heads` | `6d4f8a3c2b10 (head)` | Pass |
| Frontend production verification | `npm run build` | TypeScript and Vite build completed successfully | Pass |
| Compose syntax | `docker compose config --quiet` | Completed without configuration error | Pass |
| Docker service state | `docker compose ps` | Docker API access denied for `dockerDesktopLinuxEngine` | Blocked: Docker Desktop/permission |
| Android unit/build tasks | `gradlew.bat test`, `assembleDebug` | Cannot execute: no Gradle wrapper or global Gradle | Blocked: Android toolchain |

## Automated test inventory

The 30 passing tests cover the following checks (shown by module to keep this report readable):

- `test_auth.py`: registration/privilege escalation guard, login/profile/password/logout, and inactive-login rejection.
- `test_rbac.py`: staff list access, profile isolation/role management, and Android device authentication.
- `test_personalization.py`: private persisted saved items and application tracking.
- `test_database.py`: Alembic schema creation plus user and saved-item uniqueness constraints.
- `test_devices.py`: device provision/rotate/revoke and payload-device mismatch rejection.
- `test_ingestion.py`: authorized Android ingestion/idempotency, exact and near-duplicate handling, WhatsApp verification/signature, and staff manual import/status APIs.
- `test_duplicate_detection.py`: conservative similarity and near-duplicate behavior.
- `test_admin_portal.py`: staff source/review/curation administration and credential-safe WhatsApp status.
- `test_ai_processing.py`: supported-field fallback extraction, yearless-date review routing, and provider-unavailable fallback preservation.
- `test_notifications_analytics.py`: preferences/deadline dispatch and privacy-safe aggregate analytics.
- `test_security_privacy.py`: production-secret validation, rate limiting, and upload/retention safeguards.
- `test_phase17_regression.py`: search/filter behavior and malformed-webhook handling.

## API startup attempt

The existing backend was started with Uvicorn against the preserved local SQLite configuration. Within the same execution shell, `GET /health` returned HTTP 200 with `status: healthy` on port 8001. The execution sandbox terminates spawned background server processes after a command completes, and port 8000 was also unavailable/unresponsive in this harness. This prevents a durable browser/Swagger check here; it is not evidence of a backend test failure.

Run this from a normal local PowerShell window to retain the server process:

```powershell
Set-Location 'D:\CAMPUSCONNECT AI\backend'
.\venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Then verify `http://127.0.0.1:8000/docs`, `/health`, `/api/v1/health`, and `/ready`.

## Known blocked items and resolution

1. **Docker services:** Start Docker Desktop and ensure the current Windows user can access its Linux engine. Re-run `docker compose ps`, then only use Compose if choosing the PostgreSQL path. The existing SQLite database should remain untouched.
2. **Android tooling:** Android Studio, SDK Platform 35, Build Tools, Platform Tools/ADB, and a compatible Gradle wrapper are not installed/configured. The project uses Android Gradle Plugin 8.7.3, Kotlin 2.0.21, Java 17 bytecode, compile/target SDK 35, and min SDK 26.
3. **Physical device:** Requires an approved Android device, Android notification-access consent, USB debugging, provisioning token, and real WhatsApp notification delivery. It was not attempted.
4. **Live Gemini:** No local `.env`/Gemini key was found. The verified rule-based fallback is the active safe mode.

No production deployment, cloud action, secret exposure, external credential creation, unofficial WhatsApp automation, or destructive database operation occurred.
