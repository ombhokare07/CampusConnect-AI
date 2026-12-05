# Local execution audit — 29 November 2026

This audit is read-only. It records the actual workspace state before service startup, package installation, Android setup, or database mutation.

## Detected architecture

| Component | Actual implementation | Entry point / configuration |
| --- | --- | --- |
| Backend | Python 3.11 FastAPI, async SQLAlchemy, Alembic | `backend/app/main.py`; `uvicorn app.main:app` |
| Frontend | React 18, Vite, TypeScript, Tailwind | `frontend/src/main.tsx`; Vite port `5173` with `/api` proxy to `http://localhost:8000` |
| Android | Kotlin Android app, AGP 8.7.3, Kotlin 2.0.21 | `android-collector/`; app ID `ai.campusconnect.collector`; min SDK 26, target/compile SDK 35 |
| Local database | SQLite is the active default | `backend/alembic.ini` and `Settings.DATABASE_URL` both point to `sqlite+aiosqlite:///./campusconnect.db` |
| Optional container database | PostgreSQL 16 in Compose | `docker-compose.yml`, port `5432`; backend container is configured for PostgreSQL |
| AI | Gemini when `GEMINI_API_KEY` is set; conservative rule-based fallback otherwise | `backend/app/services/ai/service.py` |
| Collector transport | Retrofit HTTPS batch sync plus heartbeat, Android Room queue and WorkManager | `android-collector/app/src/main/java/.../network/IngestionApi.kt` |

## Environment validation results

| Check | Actual result | Status |
| --- | --- | --- |
| System Python | Python 3.11.9 | Available |
| Backend virtual environment | `backend/venv` exists; Python 3.11.9; `pip check` reported no broken requirements | Ready |
| Node / npm | Node v24.13.0 / npm 11.6.2 | Available; newer than the documented minimum |
| Docker CLI / Compose | Docker 29.9.2 / Compose v5.6.1 | Installed |
| Docker daemon | Docker API access denied for `dockerDesktopLinuxEngine` | Blocked until Docker Desktop is running and this user has access |
| Java | OpenJDK 21.0.13 | Compatible with the project’s Java 17 bytecode target |
| Gradle | Global `gradle` command absent | Missing |
| Gradle wrapper | No `gradlew.bat`, `gradlew`, or wrapper properties in `android-collector/` | Missing |
| Android SDK / ADB | `ANDROID_HOME` and `ANDROID_SDK_ROOT` unset; `adb` command absent | Missing/unconfigured |
| Android Studio | No installation was discovered under `C:\Program Files\Android` | Not detected |
| Backend `.env` | Not present | Expected for local override; defaults currently select SQLite |

## Database determination

SQLite is intentionally the current local-development database: both the FastAPI default and Alembic configuration target `backend/campusconnect.db`. The Compose stack defines PostgreSQL for container/staging-style execution. No conversion or deletion is appropriate. The next local backend run should preserve and use the existing SQLite file unless you explicitly choose the Docker/PostgreSQL path.

## External or physical-device requirements

- Gemini live processing requires a user-supplied `GEMINI_API_KEY`; without it the supported rule-based fallback remains active.
- Meta WhatsApp webhook validation requires official Meta credentials and verification; it is not needed for local fallback testing.
- Android execution needs Android Studio/SDK platform 35, Build Tools, Platform Tools/ADB, and a compatible Gradle wrapper. A real approved Android device is required for notification-access, offline queue, HTTPS synchronization, and revocation validation.
- Docker execution needs Docker Desktop running and API permission for the current Windows user.

## Current local startup order

1. Preserve the existing SQLite database and start the backend using `backend/venv`.
2. Verify `/health`, `/api/v1/health`, `/ready`, and Swagger.
3. Start the Vite frontend on port 5173 and confirm its `/api` proxy reaches the backend.
4. Run integration/regression checks with synthetic data only.
5. Configure Android Studio/SDK and a compatible Gradle wrapper, then run Android unit tests/build.
6. Complete authorized physical-device testing last.

## First execution set after approval

```powershell
Set-Location 'D:\CAMPUSCONNECT AI\backend'
.\venv\Scripts\Activate.ps1
python -c "from zoneinfo import ZoneInfo; print(ZoneInfo('Asia/Kolkata'))"
alembic current
alembic heads
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

In a second PowerShell window after the backend is healthy:

```powershell
Set-Location 'D:\CAMPUSCONNECT AI\frontend'
npm run dev
```

No credentials, database deletion, migration, Docker startup, dependency installation, cloud action, or Android installation was performed during this audit.
