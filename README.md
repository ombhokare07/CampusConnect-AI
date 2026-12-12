# CAMPUSCONNECT AI
> **Tagline:** Every Opportunity. One Smart Campus.
> Intelligent College Announcement & Opportunity Management System

---

## 🎯 Problem Statement
In universities and colleges, HODs, faculty members, and placement officers share critical updates across dozens of chaotic WhatsApp groups. Students routinely miss internship opportunities, hackathon deadlines, scholarship applications, and examination notices because they are buried in daily group chats.

**CampusConnect AI** automates announcement collection from authorized sources using an Android notification bridge and unified ingestion adapters, categorizes them with Gemini AI, normalizes deadlines, and provides a centralized, real-time dashboard for students and faculty.

---

## 🏛️ System Architecture

1. **Android Collector Companion App:** Native Kotlin application running on a designated college phone with `NotificationListenerService` to capture authorized WhatsApp group announcements with zero unofficial scraping.
2. **Unified Ingestion Bus (FastAPI):** Centralized multi-source ingestion handling Android notifications, Meta WhatsApp Cloud API, direct HOD publishing, manual student submissions, and approved UTF-8 notice-text uploads. Image/PDF OCR awaits a hardened external worker.
3. **AI Intelligence Engine:** Gemini-powered classification (15 categories), structured field extraction, date normalization (Asia/Kolkata), and priority scoring.
4. **Duplicate Detection System:** SHA-256 content hashing and fuzzy similarity matching to merge cross-posted announcements while preserving full multi-group lineage.
5. **Campus Dashboard (React + TypeScript + Tailwind):** Fast, modern, responsive portal for students, faculty, and moderators.
6. **Relational Database (PostgreSQL):** Relational schema tracking users, roles, original raw messages, canonical announcements, and student application pipelines.

## ✅ Completed development phases

- **Phase 1:** Repository structure, architecture documentation, environment configuration, and local container setup.
- **Phase 2:** SQLAlchemy/Alembic schema, JWT authentication, role-based access control, audit logging, and core user/device models.
- **Phase 3:** React/Vite dashboard, responsive category and announcement views, authentication screens, profile, notifications, and administrative UI.
- **Phase 4:** FastAPI unified ingestion APIs, source adapters, secure Android-device authentication, official webhook verification, idempotency, raw-message preservation, and persistence.
- **Phase 5:** Provider-agnostic AI enrichment with Gemini support, safe fallback classification/extraction, date normalization, confidence and moderator-review routing.
- **Phase 6:** Exact and conservative near-duplicate detection, canonical-source lineage, and moderator review for uncertain matches.
- **Phase 7:** Native Kotlin Android notification collector with explicit notification access, encrypted settings, a Room offline queue, source-name-agnostic notification intake, and WorkManager synchronization.
- **Phase 8:** Administrator-controlled device provisioning, bcrypt-protected one-time credentials, heartbeat telemetry, token rotation, revocation, audit logs, and collector-health visibility in the portal.
- **Phase 9:** College administration portal for official publishing, AI-review resolution, canonical announcement curation, processing-failure monitoring, device visibility, and account governance.
- **Phase 10:** Official WhatsApp Business Platform webhook adapter with Meta HMAC verification, idempotent incoming-message conversion, production configuration guardrails, and a credential-safe integration health view.
- **Phase 11:** Preference-controlled in-app opportunity/academic alerts, idempotent deadline reminders, and privacy-safe category, source, and trend analytics.
- **Phase 12:** Expanded automated verification, Alembic migration coverage, container images, reverse-proxy configuration, and cloud deployment/runbook documentation.
- **Master-plan Phase 13:** Authentication and authorization are linked to the live JWT/RBAC/audit implementation, including protected account and staff routes.
- **Master-plan Phase 14:** Notification preferences, canonical-announcement alerts, and idempotent deadline reminders are linked to the live in-app notification system.

See [Master-plan Phases 13 and 14](docs/PHASES_13_14.md) for the requirement-to-component mapping.

- **Master-plan Phase 15:** Security/privacy hardening: rate limiting, upload restrictions, retention controls, production secret validation, and auditability.
- **Master-plan Phase 16:** Cloud readiness: database-aware readiness checks, Docker/Nginx assets, Compose health checks, and a Render deployment blueprint.

See [Master-plan Phases 15 and 16](docs/SECURITY_AND_CLOUD.md) for operational safeguards and cloud deployment mapping.

- **Master-plan Phase 17:** Automated backend/frontend/deployment verification and documented Android device-test evidence.

See [Master-plan Phase 17 testing](docs/PHASE_17_TESTING.md) for coverage, commands, and the required physical-device validation.

- **Master-plan Phase 18:** Development governance, full phase traceability, and a production release gate.

See [Master-plan Phase 18 release governance](docs/PHASE_18_RELEASE_GOVERNANCE.md) for the implementation map and remaining authorized deployment actions.

- **Master-plan Phase 19:** Engineering-rule enforcement, credential-safe startup, and frontend/backend personalization synchronization.

See [Master-plan Phase 19 engineering quality](docs/PHASE_19_ENGINEERING_QUALITY.md) for the complete rule-to-implementation map.

### Local execution status

The verified Windows setup, commands, and environment limitations are recorded in the [local execution audit](docs/LOCAL_EXECUTION_AUDIT.md), [local startup guide](docs/LOCAL_STARTUP_GUIDE.md), and [test report](docs/LOCAL_EXECUTION_TEST_REPORT.md).

The complete repository-wide acceptance summary is in [Final Acceptance Report](docs/FINAL_ACCEPTANCE_REPORT.md). Controlled Docker Hub publication steps are documented in [Docker Hub Publication Guide](docs/DOCKER_HUB_PUBLICATION.md); no images are published by this repository's automation.

---

## 📂 Repository Structure
```
d:/CAMPUSCONNECT AI/
├── backend/            # FastAPI application (Ingestion, AI Engine, REST API)
├── frontend/           # React + Vite + TypeScript web application
├── android-collector/  # Native Android Kotlin Companion Application
├── docs/               # System architecture, API documentation, deployment guides
├── scripts/            # Database seeders, test utilities, migration helpers
├── docker-compose.yml  # Container orchestration for local / staging environments
└── README.md           # Master documentation
```

---

## 🚀 Quick Start Guide

### 1. Prerequisites
- **Python 3.11+**
- **Node.js 20+**
- **Java 17+ or 21** (for Android build)
- **PostgreSQL** (or SQLite for development)

### 2. Backend Setup
```bash
cd backend
python -m venv venv
# On Windows:
.\venv\Scripts\activate
# On Linux/macOS:
source venv/bin/activate

pip install -r requirements.txt
cp ../.env.example .env
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

### 4. Android Collector
Open the `android-collector` directory in Android Studio, configure your backend server IP, and install the debug APK on the designated Android phone.

For a production collector, an administrator first provisions the device from **Admin Panel → Collector devices**, then enters the returned device ID and one-time token in the collector. Use an HTTPS backend URL; tokens are encrypted on the device and are never returned by device-list APIs.

### 5. Official WhatsApp Business Platform

Set `WHATSAPP_CLOUD_API_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_APP_SECRET`, and a strong `WHATSAPP_WEBHOOK_VERIFY_TOKEN` in the backend deployment environment. Configure Meta to call:

`https://your-backend.example/api/v1/ingestion/whatsapp/webhook`

The webhook accepts only official signed platform events. It is intentionally not a mechanism to read arbitrary existing WhatsApp groups; use the authorized Android notification bridge for groups whose notifications reach the dedicated device.

---

## 🛡️ Privacy & Compliance
- **Zero Unofficial Scraping:** No headless browser sessions, reverse-engineered protocols, or cookie theft.
- **Explicit OS Authorization:** Uses native Android `NotificationListenerService` granted explicitly by the device administrator.
- **Content-filtered intake with moderation:** WhatsApp and WhatsApp Business notifications are accepted regardless of group name only when their text contains a recognized campus-announcement cue. Other previews are discarded before local queueing, and the backend repeats this check before persistence. Cue matches are candidates, not semantic verification; Android-collected candidates require human review before student publication. Use a dedicated, consented device because notification access exposes previews while enabled.
