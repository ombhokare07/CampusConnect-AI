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

## 11 December 2026 live execution verification

| Area | Command / check | Actual result | Status |
| --- | --- | --- | --- |
| Compose services | `docker compose ps` | PostgreSQL 16, backend, and frontend containers are running and healthy. A separate PostgreSQL 15 container is also running. | Pass |
| Compose syntax | `docker compose config --quiet` | Valid configuration. | Pass |
| Backend health | `GET /health` | HTTP 200, `status: healthy`. | Pass |
| API health | `GET /api/v1/health` | HTTP 200, database reports `connected`. | Pass |
| Readiness | `GET /ready` | HTTP 200, `status: ready`. | Pass |
| Swagger | `GET /docs` | HTTP 200. | Pass |
| Migration current/head | `alembic current` and `alembic heads` | Both report `a7c3e5f9b210 (head)` with PostgreSQL implementation. | Pass |
| Backend tests | `python -m pytest -q` | 97 passed in 89.34 seconds. | Pass |
| Frontend build | `npm run build` | TypeScript and Vite production build completed successfully. | Pass |
| Frontend tests | `npm test` | 2 test files passed; 6 tests passed. | Pass |
| Frontend container | `GET http://127.0.0.1:3000/health` and `/` | HTTP 200 for both. | Pass |
| Android wrapper | `.\gradlew.bat --version` | Gradle 8.9, Java 17.0.21.1. | Pass |
| Android unit tests | `.\gradlew.bat testDebugUnitTest` | `BUILD SUCCESSFUL`. | Pass |
| Android debug APK | `.\gradlew.bat assembleDebug` | `BUILD SUCCESSFUL`. | Pass |
| Live student registration | Synthetic user registration through `/api/v1/auth/register` | HTTP 201; synthetic student created. | Pass |
| Live login | Synthetic login through `/api/v1/auth/login` | HTTP 200; bearer token issued. | Pass |
| Live manual ingestion | Authenticated `POST /api/v1/ingestion/manual` with synthetic announcement text | HTTP 201; `processed_count=1`, `created_count=1`, announcement ID returned. | Pass |
| Live announcement API | `GET /api/v1/announcements` | HTTP 200; public feed shape returned no items during smoke check. | Pass |
| ADB device state | `adb devices` | ADB daemon starts; no physical device is currently attached. | Blocked externally |

### Remaining external validation

- Gemini credentials were not supplied; live provider behavior is therefore not claimed. The supported fallback is covered by the backend tests.
- Meta WhatsApp credentials were not supplied; signed webhook behavior is covered by automated tests, not live Meta verification.
- Android notification access, real WhatsApp delivery, Room retry behavior, and device revocation require an authorized physical Android device. No device was attached during this run.
- No database data was deleted or reset. The live smoke test created one synthetic student and one synthetic announcement in the active PostgreSQL database.

## 11 December 2026 announcement-cue filter verification

| Area | Command / check | Actual result | Status |
| --- | --- | --- | --- |
| Backend regression suite | `backend\venv\Scripts\python.exe -m pytest -q` | 105 passed in 154.21 seconds, including Android candidate acceptance and non-candidate non-persistence checks. | Pass |
| Frontend tests | `npm test` | 3 test files passed; 10 tests passed. | Pass |
| Frontend production build | `npm run build` | TypeScript and Vite build succeeded. Existing large-chunk warning remains. | Pass |
| Android tests and APK | `.\gradlew.bat testDebugUnitTest assembleDebug` | `BUILD SUCCESSFUL`; debug APK assembled. | Pass |
| Local services | Compose status and `/health`, `/api/v1/health`, `/ready`, frontend `/health`, and `/` | Containers healthy; all five URLs returned HTTP 200. | Pass |
| Emulator update | `adb install -r app-debug.apk` and launch | In-place install succeeded; app data was preserved; app reports version `1.0.0`. | Pass |
| Notification privacy state | Android secure notification-listener setting | CampusConnect notification access remains disabled. No real notification previews were collected during this check. | Pass |
| Real WhatsApp notification delivery | Not run | Requires enabling notification access and sending controlled messages from a consented test account; intentionally not enabled during this verification. | Not tested |

Android collection now queues only supported WhatsApp/WhatsApp Business previews containing a recognized announcement cue. The backend applies the same candidate gate before persistence. A cue match is not semantic validation; Android candidates still require moderator review before publication.
