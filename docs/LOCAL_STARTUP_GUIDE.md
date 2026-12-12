# CampusConnect AI local startup guide (Windows 11)

## Recommended local path

Use the existing SQLite database for local development. It is already configured by default and stored at `backend/campusconnect.db`. Do not switch to Docker/PostgreSQL unless you explicitly intend to test that separate path.

## Prerequisites

- Python 3.11 and the existing `backend/venv`.
- Node.js/npm with the existing frontend dependencies.
- Java 17 or newer for Android builds. This machine has Java 21.
- Android Studio plus Android SDK Platform 35, Build Tools, and Platform Tools (ADB) for Android work.
- Docker Desktop only if you choose the optional Compose/PostgreSQL stack.

## 1. Backend — local SQLite

Open PowerShell window 1:

```powershell
Set-Location 'D:\CAMPUSCONNECT AI\backend'
.\venv\Scripts\Activate.ps1
python -m pip check
alembic current
alembic heads
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open these URLs:

- Backend health: `http://127.0.0.1:8000/health`
- API health: `http://127.0.0.1:8000/api/v1/health`
- Readiness: `http://127.0.0.1:8000/ready`
- Swagger: `http://127.0.0.1:8000/docs`

`GEMINI_API_KEY` is optional locally. Without it, the backend uses its documented rule-based fallback and routes uncertain AI results to review.

## 2. Frontend

Open PowerShell window 2 after the backend reports it is running:

```powershell
Set-Location 'D:\CAMPUSCONNECT AI\frontend'
npm run dev
```

Vite uses `http://127.0.0.1:5173`/`http://localhost:5173` and proxies `/api` to the backend on port 8000. Verify registration, login, dashboard search/filters, saved items, application tracking, notification preferences, and the staff admin portal with locally created test accounts.

## 3. Optional Docker/PostgreSQL path

Do not run this path until Docker Desktop is running and `docker compose ps` succeeds. It uses PostgreSQL instead of local SQLite and is therefore a separate test environment.

```powershell
Set-Location 'D:\CAMPUSCONNECT AI'
docker compose up -d --build
docker compose ps
docker compose logs --tail=100
```

Stop it with:

```powershell
docker compose down
```

Do not add `-v`; that would remove the Compose database volume.

## 4. Android collector

The Android module is `android-collector/` with package `ai.campusconnect.collector`. It requires Android Gradle Plugin 8.7.3, Kotlin 2.0.21, Java 17 bytecode, compile/target SDK 35, and min SDK 26.

Install/configure Android Studio and SDK components first. Then generate or restore the compatible Gradle wrapper before executing:

```powershell
Set-Location 'D:\CAMPUSCONNECT AI\android-collector'
.\gradlew.bat --version
.\gradlew.bat testDebugUnitTest
.\gradlew.bat assembleDebug
```

For a real device, enable Developer Options and USB debugging, then verify `adb devices`. Use an administrator-provisioned device ID/token, grant notification access in Android settings, and set an HTTPS backend URL. There is no group-name allowlist; use a dedicated, consented device/account because eligible personal as well as group notifications may be collected. Android-collected announcements remain pending until moderator review. Do not use WhatsApp Web automation.

## Shutdown

- Stop Uvicorn/Vite with `Ctrl+C` in their respective windows.
- Use `docker compose down` only for the optional Docker stack.
- Do not remove the local SQLite file or Docker volume as part of normal shutdown.

## Troubleshooting

| Symptom | Action |
| --- | --- |
| Port 8000 busy | Identify the intended process with `Get-NetTCPConnection -LocalPort 8000`; stop only a process you recognize, or temporarily use an alternate port and set `VITE_API_URL` for that frontend session. |
| Frontend API error | Ensure Uvicorn is on port 8000 before starting Vite. |
| Docker API denied | Start Docker Desktop and verify engine access with `docker info`. |
| Missing Gradle/ADB | Install/configure Android Studio and its SDK; do not guess SDK paths. |
| No Gemini key | Leave it unset to use the supported conservative fallback. |

## Verified 11 December 2026 state

- Docker Compose is already running with healthy PostgreSQL 16, backend, and frontend containers.
- Backend is available at `http://127.0.0.1:8000`; Swagger is at `http://127.0.0.1:8000/docs`.
- Compose frontend is available at `http://127.0.0.1:3000`.
- Alembic is at head `a7c3e5f9b210` for PostgreSQL.
- Android Studio and SDK are installed. ADB is at `C:\Users\ombho\AppData\Local\Android\Sdk\platform-tools\adb.exe`.
- Gradle wrapper 8.9 is compatible with the existing AGP 8.7.3/JDK 17 configuration.
- Backend 97-test suite, frontend 6-test suite, frontend build, Android unit tests, and Android debug APK build pass.
- `/health`, `/api/v1/health`, `/ready`, and live synthetic registration/login/manual-ingestion smoke checks pass.
- No physical Android device is attached. Notification access and real WhatsApp collection require a dedicated authorized device and user interaction.
