# Local execution audit — 11 December 2026

This audit records the actual workspace state before further service startup, package installation, Android setup, or database mutation.

## Detected architecture

| Component | Actual implementation | Entry point / configuration |
| --- | --- | --- |
| Backend | Python 3.11 FastAPI, async SQLAlchemy, Alembic | `backend/app/main.py`; `uvicorn app.main:app` |
| Frontend | React 18, Vite, TypeScript | `frontend/src/main.tsx`; Vite port `5173` with `/api` proxy to `http://localhost:8000` |
| Android | Kotlin Android app, AGP 8.7.3, Kotlin 2.0.21 | `android-collector/`; app ID `ai.campusconnect.collector`; min SDK 26, target/compile SDK 35 |
| Local database | PostgreSQL is the active configuration | `backend/app/core/config.py` defaults to `postgresql+asyncpg://postgres:...@127.0.0.1:5433/campusconnect`; `backend/.env` exists |
| Container databases | PostgreSQL 16 in this Compose stack; a separate PostgreSQL 15 container is also running | `docker-compose.yml` publishes host port `5433`; another container exposes port `5432` |
| AI | Gemini when `GEMINI_API_KEY` is set; conservative rule-based fallback otherwise | `backend/app/services/ai/service.py` |
| Collector transport | Retrofit HTTPS batch sync plus heartbeat, Android Room queue and WorkManager | `android-collector/app/src/main/java/.../network/IngestionApi.kt` |

## Environment validation results

| Check | Actual result | Status |
| --- | --- | --- |
| System Python | Python 3.11.9 | Available |
| Backend virtual environment | `backend/venv` exists; Python 3.11.9; `pip check` reports no broken requirements | Ready |
| Timezone support | `Asia/Kolkata` resolves through `zoneinfo` | Ready |
| Node / npm | Node v24.13.0 / npm 11.6.2 | Available; newer than the documented minimum |
| Docker CLI / Compose | Docker 29.9.2 / Compose v5.6.1 | Installed |
| Docker daemon | Docker server is reachable | Ready |
| Docker services | Backend, frontend, and PostgreSQL 16 are running and healthy; a separate PostgreSQL 15 container is also running | Existing state; preserve |
| Java | OpenJDK 17.0.21.1 | Compatible with Android Java 17 target |
| Gradle | Global `gradle` command absent | Not required because the project wrapper exists |
| Gradle wrapper | `gradlew.bat`, `gradlew`, and `gradle-wrapper.properties` exist | Gradle 8.9 / AGP 8.7.3 |
| Android SDK / ADB | Android SDK exists at `C:\Users\ombho\AppData\Local\Android\Sdk`; ADB exists under `platform-tools` | SDK is present; add Platform Tools to `PATH` or invoke ADB by full path |
| Android Studio | Installed at `C:\Program Files\Android\Android Studio` | Available |
| Android SDK level | Project requires compile/target SDK 35 and min SDK 26 | SDK contents and required platform must be confirmed by Gradle synchronization |
| Backend `.env` | `backend/.env` exists | Existing local override; credentials or secrets must not be disclosed |
| Local SQLite file | `backend/campusconnect.db` is not present | Do not create or switch databases without explicit intent |
| Existing database backup | `backend/campusconnect.demo-backup-20261207-075712.db` exists | Preserve; do not restore or delete |

## Database determination

PostgreSQL is currently the active application configuration and Alembic reports `PostgresqlImpl`. The Compose PostgreSQL 16 stack is already healthy, and the backend container is healthy on port 8000. This host system also has another PostgreSQL 15 container. No migration, conversion, database deletion, or reset was performed. The existing database and backup must be preserved.

## External or physical-device requirements

- Gemini live processing requires a user-supplied `GEMINI_API_KEY`; if absent, the supported rule-based fallback remains active.
- Meta WhatsApp webhook validation requires official Meta credentials and verification; it is not needed for local fallback testing.
- Android execution has Android Studio, SDK, ADB, Java 17, and a compatible wrapper available. A real approved Android device is still required for notification access, offline queue, HTTPS synchronization, and revocation validation.
- Docker Desktop and engine access are available; existing containers must not be recreated or removed without approval.

## Current local startup order

1. Preserve the existing PostgreSQL database and containers.
2. Verify the already-running backend and `/health`, `/api/v1/health`, `/ready`, and Swagger.
3. Verify or start the Vite frontend on port 5173 and confirm its `/api` proxy reaches the backend.
4. Run integration/regression checks with synthetic data only.
5. Synchronize and build the Android project with the existing Gradle wrapper and configured SDK.
6. Complete authorized physical-device testing last.

## First execution set after approval

```powershell
Set-Location 'D:\CAMPUSCONNECT AI'
docker compose ps
curl.exe -i http://127.0.0.1:8000/health
curl.exe -i http://127.0.0.1:8000/api/v1/health
curl.exe -i http://127.0.0.1:8000/ready
```

In a second PowerShell window:

```powershell
Set-Location 'D:\CAMPUSCONNECT AI\frontend'
npm run dev
```

No credentials were read or disclosed, no database was deleted, migrated, reset, converted, or restored, no dependency was installed, no cloud action was performed, and no Android application was installed during this audit.
