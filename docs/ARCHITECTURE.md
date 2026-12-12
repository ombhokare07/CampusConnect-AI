# CAMPUSCONNECT AI — System Architecture & Technical Specifications

**Tagline:** Every Opportunity. One Smart Campus.

---

## 1. System Overview & Problem Statement

College departments, heads of department (HODs), placement cells, training officers, and student club leads communicate primarily via informal messaging groups (WhatsApp). Hundreds of messages are posted daily across academic batches, departmental divisions, and interest clubs. Crucial announcements—internship openings, off-campus drive deadlines, hackathon registrations, university exam schedules, and scholarship forms—frequently get buried in group chats and conversational banter.

**CampusConnect AI** is an enterprise-grade announcement ingestion, processing, classification, and distribution platform designed to ensure **no college announcement is ever missed**.

---

## 2. End-to-End System Architecture

```
[Existing College WhatsApp Groups] 
                 │
                 ▼
 ┌──────────────────────────────────────────────┐
 │   CampusConnect Android Collector Device     │
 │  - NotificationListenerService                │
 │  - Package filter (com.whatsapp, .w4b)       │
 │  - Source-agnostic notification intake       │
 │  - Room offline buffer & retry queue         │
 │  - Device Token HTTPS Mutual Auth            │
 └──────────────────────┬───────────────────────┘
                        │
                        ▼ (POST /api/v1/ingestion/android)
 ┌────────────────────────────────────────────────────────────────────────┐
 │                      FastAPI Backend Ingestion Bus                     │
 │  ┌──────────────────────────────────────────────────────────────────┐  │
 │  │ Source Adapters:                                                 │  │
 │  │ 1. AndroidNotificationAdapter (Primary bridge for WhatsApp)      │  │
 │  │ 2. WhatsAppCloudAPIAdapter (Official Meta webhook)               │  │
 │  │ 3. CollegeAdminAdapter (HOD / Faculty direct authoring portal)   │  │
 │  │ 4. ManualSubmissionAdapter (Student / CR vetted submissions)     │  │
 │  │ 5. HistoricalImportAdapter (Bulk chat exports)                   │  │
 │  │ 6. OCRUploadAdapter (UTF-8 notice-text upload; hardened OCR is future work) │  │
 │  └──────────────────────────────────┬───────────────────────────────┘  │
 │                                     ▼                                  │
 │                      Internal Raw Message Envelope                     │
 │                                     │                                  │
 │                                     ▼                                  │
 │                       Message Ingestion & Validation                   │
 │                                     │                                  │
 │                                     ▼                                  │
 │                           AI Intelligence Engine                       │
 │                    (Gemini 1.5 / 2.0 / Flash / LLM Abstraction)        │
 │                      - Classification (15 Categories)                  │
 │                      - Structured Entity Extraction                    │
 │                      - Summarization (Concise & Actionable)            │
 │                      - Deadline & Timezone Normalization               │
 │                      - Priority & Urgency Scoring                      │
 │                      - Confidence Score & Review Recommendation        │
 │                                     │                                  │
 │                                     ▼                                  │
 │                          Duplicate Detection Engine                    │
 │                      - SHA-256 Normalized Message Hash                 │
 │                      - MinHash / Jaccard & Embedding Cosine Sim       │
 │                      - Canonical Announcement Consolidation            │
 │                      - Multi-source Lineage Preservation               │
 │                                     │                                  │
 │                                     ▼                                  │
 │                         PostgreSQL Database (Asyncpg)                  │
 └─────────────────────────────────────┬──────────────────────────────────┘
                                       │
                                       ▼ (REST API / SSE Notifications)
 ┌────────────────────────────────────────────────────────────────────────┐
 │                      CampusConnect Web Application                     │
 │               (React 18+, Vite, TypeScript, Tailwind CSS, shadcn)      │
 │  - Student Dashboard (Category Feeds, Deadlines, Applications)         │
 │  - HOD / Faculty Portal (Direct Publishing, Source Management)         │
 │  - Moderator Review Queue (Android notices and uncertain AI results)    │
 │  - Android Device Management & Health Diagnostics                      │
 └────────────────────────────────────────────────────────────────────────┘
```

---

## 3. The Android Notification Bridge Deep-Dive

### 3.1 Mechanism of Action
CampusConnect AI employs a **dedicated physical Android device** with official WhatsApp installed and explicit notification access. Use a dedicated, consented device/account and limit its conversations because Android may deliver personal as well as group notifications.

1. **Android Framework Service:** The collector utilizes `android.service.notification.NotificationListenerService`, an official Android OS API that allows an authorized app to receive system callbacks (`onNotificationPosted`, `onNotificationRemoved`).
2. **Explicit Permission Grant:** The OS enforces that the user must explicitly navigate to `Settings > Apps > Special App Access > Notification Access` and grant the CampusConnect Collector access.
3. **Filtering & Package Identification:** The collector inspects `StatusBarNotification.packageName`. Only notifications from `com.whatsapp` and `com.whatsapp.w4b` (WhatsApp Business) are processed.
4. **Source-agnostic intake:** There is no group-name allowlist or source-name rejection. Notifications with a title and body from either supported WhatsApp package enter the local queue and are sent to the authenticated backend. The backend preserves originals, ignores clearly irrelevant chat/placeholders, and requires human review for every Android-collected announcement before student publication.
5. **Bundle Extraction:**
   - `Notification.EXTRA_TITLE`: Group name (or sender in direct chats).
   - `Notification.EXTRA_TEXT`: Announcement body preview.
   - `Notification.EXTRA_BIG_TEXT`: Expanded multi-line announcement body.
   - `Notification.EXTRA_CONVERSATION_TITLE`: Subgroup / Community channel title.
   - `Notification.EXTRA_SUB_TEXT`: Sender identity within group context (e.g. `HOD Computer`, `TPO Coordinator`).
6. **Local Persistence & Resilient Delivery:**
   - Every eligible notification is saved into a local Android Room database with status `PENDING`.
   - A background `WorkManager` worker executes periodic sync tasks with exponential backoff and network constraints.
   - The local record is removed after an accepted result (created, duplicate, or ignored); an Android announcement may still be pending moderator review.

### 3.2 Operating System Restrictions & Mitigation
- **Battery Optimization:** Android's Doze mode restricts network access when idle. CampusConnect Collector requests `REQUEST_IGNORE_BATTERY_OPTIMIZATIONS` and runs a foreground service with a persistent status notification (`CampusConnect Bridge Active`) to prevent process termination.
- **Preview Restrictions:** If WhatsApp notification previews are set to "Hide sensitive content", `EXTRA_TEXT` will only contain "X new messages". The application UI displays a diagnostic checklist prompting the user to ensure preview text is enabled.

---

## 4. WhatsApp Integration Landscape & Policy Compliance

| Integration Route | Capabilities | Limitations | Legal / Policy Status |
| :--- | :--- | :--- | :--- |
| **Android Notification Bridge** | Reads notifications delivered to device from existing group chats | Cannot fetch full media files, messages prior to app install, or muted chats | **100% Compliant**. Operates entirely within Android OS public APIs on a user's dedicated physical phone. No reverse engineering. |
| **Meta WhatsApp Business Platform** | High-volume official REST API for direct alerts, templates, customer service | Does **NOT** allow reading random community or user-created consumer WhatsApp groups | **Official Meta API**. Used for direct college-to-student transactional broadcasts or query bots. |
| **Unofficial Scraping / Web Automations (Puppeteer, Baileys, etc.)** | Attempts to read all web sessions | High risk of permanent phone number bans, session timeouts, QR re-scans, TOS violations | **Strictly Prohibited** in CampusConnect AI. Never used. |

---

## 5. PostgreSQL Relational Database Schema

```sql
-- Core schemas and extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

-- 1. Users and Authentication
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    email VARCHAR(255) UNIQUE NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    department VARCHAR(100),
    academic_year VARCHAR(20),
    role VARCHAR(30) NOT NULL DEFAULT 'student', -- 'student', 'moderator', 'faculty', 'hod', 'admin'
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 2. Registered Devices (Android Collectors)
CREATE TABLE android_devices (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    device_id VARCHAR(100) UNIQUE NOT NULL,
    device_name VARCHAR(150) NOT NULL,
    auth_token VARCHAR(255) NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    last_sync_at TIMESTAMPTZ,
    app_version VARCHAR(30),
    battery_level INT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 3. Ingestion Sources & Source Attribution
CREATE TABLE message_sources (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    source_type VARCHAR(50) NOT NULL, -- 'android_notification', 'whatsapp_cloud_api', 'college_admin', 'manual_submission', 'historical_import', 'ocr_upload'
    source_name VARCHAR(255) NOT NULL, -- e.g. "TE Computer Official", "TPO Notice Channel"
    is_approved BOOLEAN DEFAULT TRUE, -- Administrative metadata; not an ingestion filter.
    created_by UUID REFERENCES users(id),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 4. Original Raw Ingested Messages
CREATE TABLE original_messages (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    source_id UUID REFERENCES message_sources(id),
    source_type VARCHAR(50) NOT NULL,
    source_name VARCHAR(255) NOT NULL,
    message_text TEXT NOT NULL,
    sender VARCHAR(150),
    raw_timestamp TIMESTAMPTZ,
    received_at TIMESTAMPTZ DEFAULT NOW(),
    device_id UUID REFERENCES android_devices(id),
    message_hash VARCHAR(64) NOT NULL, -- SHA-256 for exact deduplication
    external_message_id VARCHAR(255)
);

-- 5. Canonical Announcements
CREATE TABLE announcements (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    title VARCHAR(300) NOT NULL,
    category VARCHAR(50) NOT NULL, -- 'internship', 'placement', 'hackathon', 'workshop', 'academic_notice', etc.
    summary TEXT NOT NULL,
    full_content TEXT NOT NULL,
    priority VARCHAR(20) DEFAULT 'medium', -- 'critical', 'high', 'medium', 'low'
    deadline TIMESTAMPTZ,
    event_date TIMESTAMPTZ,
    application_url TEXT,
    contact_info TEXT,
    extracted_data JSONB DEFAULT '{}'::jsonb, -- dynamic schema per category
    confidence_score NUMERIC(4,3) DEFAULT 1.000,
    verification_status VARCHAR(30) DEFAULT 'verified', -- 'verified', 'pending_review', 'flagged'
    is_pinned BOOLEAN DEFAULT FALSE,
    is_archived BOOLEAN DEFAULT FALSE,
    first_detected_at TIMESTAMPTZ DEFAULT NOW(),
    last_detected_at TIMESTAMPTZ DEFAULT NOW(),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 6. Many-to-Many: Announcement Sources & Deduplication Lineage
CREATE TABLE announcement_sources (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    announcement_id UUID REFERENCES announcements(id) ON DELETE CASCADE,
    original_message_id UUID REFERENCES original_messages(id) ON DELETE CASCADE,
    matched_at TIMESTAMPTZ DEFAULT NOW(),
    match_confidence NUMERIC(4,3) DEFAULT 1.000
);

-- 7. Student Saved Items & Application Tracking
CREATE TABLE saved_announcements (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    announcement_id UUID REFERENCES announcements(id) ON DELETE CASCADE,
    notes TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(user_id, announcement_id)
);

CREATE TABLE application_tracking (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    announcement_id UUID REFERENCES announcements(id) ON DELETE CASCADE,
    status VARCHAR(30) DEFAULT 'applied', -- 'interested', 'applied', 'interview_scheduled', 'offered', 'rejected'
    applied_date DATE DEFAULT CURRENT_DATE,
    custom_notes TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(user_id, announcement_id)
);

-- 8. Notifications & Alerts
CREATE TABLE notifications (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    announcement_id UUID REFERENCES announcements(id) ON DELETE SET NULL,
    title VARCHAR(255) NOT NULL,
    message TEXT NOT NULL,
    is_read BOOLEAN DEFAULT FALSE,
    notification_type VARCHAR(50) NOT NULL, -- 'new_opportunity', 'deadline_reminder', 'important_notice'
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 9. Moderator Review Queue
CREATE TABLE review_queue (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    announcement_id UUID REFERENCES announcements(id) ON DELETE CASCADE,
    reason VARCHAR(100) NOT NULL, -- 'low_confidence', 'ambiguous_deadline', 'potential_duplicate'
    status VARCHAR(30) DEFAULT 'pending', -- 'pending', 'approved', 'rejected'
    assigned_to UUID REFERENCES users(id),
    resolution_notes TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    resolved_at TIMESTAMPTZ
);

-- Indexes for performance
CREATE INDEX idx_announcements_category ON announcements(category);
CREATE INDEX idx_announcements_deadline ON announcements(deadline);
CREATE INDEX idx_announcements_priority ON announcements(priority);
CREATE INDEX idx_announcements_status ON announcements(verification_status);
CREATE INDEX idx_original_messages_hash ON original_messages(message_hash);
CREATE INDEX idx_original_messages_received ON original_messages(received_at DESC);
CREATE INDEX idx_notifications_user_unread ON notifications(user_id, is_read);
```

---

## 6. API Endpoints Specification

### 6.1 Authentication & User Management (`/api/v1/auth`)
- `POST /api/v1/auth/register`: Create user account (Student, Faculty).
- `POST /api/v1/auth/login`: Authenticate and return JWT access token.
- `GET /api/v1/auth/me`: Current user profile and roles.

### 6.2 Ingestion Subsystem (`/api/v1/ingestion`)
- `POST /api/v1/ingestion/android`: Collector node sync endpoint. Authenticated via `X-Device-Token`.
- `POST /api/v1/ingestion/whatsapp/webhook`: Meta Cloud API webhook with SHA-256 HMAC verification.
- `POST /api/v1/ingestion/admin`: Direct announcement posting by HOD/Faculty with instant publishing.
- `POST /api/v1/ingestion/manual`: Student representative submission.
- `POST /api/v1/ingestion/import`: Bulk import for historical WhatsApp chat `.txt` export logs.
- `POST /api/v1/ingestion/upload`: UTF-8 `.txt`, `.md`, `.markdown`, or `.csv` notice upload. Image/PDF OCR is intentionally deferred until a hardened OCR worker is deployed.
- `GET /api/v1/ingestion/status`: Real-time status of all ingestion streams and device health.

### 6.3 Announcements & Search (`/api/v1/announcements`)
- `GET /api/v1/announcements`: Paginated announcements with multi-facet filters (`category`, `priority`, `date_from`, `date_to`, `verified_only`, `search`).
- `GET /api/v1/announcements/{id}`: Detailed announcement view with extracted schema, sources lineage, and original raw messages.
- `PATCH /api/v1/announcements/{id}`: Edit announcement (HOD/Admin/Faculty).
- `DELETE /api/v1/announcements/{id}`: Archive or delete announcement.
- `GET /api/v1/announcements/categories/summary`: Category count distribution and metrics.
- `GET /api/v1/announcements/upcoming-deadlines`: Opportunities closing within 7 days.

### 6.4 Student Personalization (`/api/v1/user`)
- `GET /api/v1/user/saved`: Fetch bookmarked announcements.
- `POST /api/v1/user/saved/{announcement_id}`: Bookmark an announcement.
- `DELETE /api/v1/user/saved/{announcement_id}`: Remove bookmark.
- `GET /api/v1/user/applications`: Fetch tracked job/internship applications.
- `POST /api/v1/user/applications`: Update application status (`applied`, `interview`, etc.).
- `GET /api/v1/user/notifications`: Notification inbox.
- `PATCH /api/v1/user/notifications/{id}/read`: Mark notification as read.

### 6.5 Administration & Governance (`/api/v1/admin`)
- `GET /api/v1/admin/devices`: List all registered Android companion devices and their heartbeat/sync status.
- `POST /api/v1/admin/devices/register`: Provision a new Android device and generate auth token.
- `PATCH /api/v1/admin/devices/{id}/revoke`: Revoke a device's access.
- `GET /api/v1/admin/review-queue`: Low-confidence or flagged items requiring human moderation.
- `POST /api/v1/admin/review-queue/{id}/resolve`: Approve or reject item.
- `GET /api/v1/admin/sources`: List tracked sources. `POST` creates source metadata and `PATCH` updates it; source names do not gate ingestion.

---

## 7. AI Processing Pipeline & Intelligence Engine

```
[Raw Ingested Text]
        │
        ▼
[Pre-processing & Cleansing] 
(Normalize whitespace, detect phone numbers, strip tracking tokens)
        │
        ▼
[LLM Prompting (Gemini with Structured JSON Schema)]
  ├── Task 1: Classification (15 standardized categories)
  ├── Task 2: Field Extraction (Company, Stipend, Deadlines, Eligibility)
  ├── Task 3: Summarization (Concise executive brief)
  ├── Task 4: Date Normalization (Resolve relative dates like "this Friday" to ISO-8601 in Asia/Kolkata)
  └── Task 5: Priority Assessment (Critical / High / Medium / Low)
        │
        ▼
[Pydantic Validation & Confidence Scoring]
  ├── Android notification -> ALWAYS ROUTED TO HUMAN REVIEW
  ├── Other uncertain/incomplete/possible duplicate -> ROUTED TO REVIEW QUEUE
  └── Authorized direct administration -> May bypass AI review
```

---

## 8. External Services & Cost Analysis

| Component | Recommended Tool | Cost Profile | Fallback / Local Alternative |
| :--- | :--- | :--- | :--- |
| **LLM Provider** | Google Gemini 1.5 Flash | Free tier available (15 RPM, 1M TPM); \$0.075 / 1M input tokens | Ollama / Mistral / LLaMA-3 (Self-hosted) |
| **Database** | Managed PostgreSQL (Neon / Supabase / Render) | Free tier generously covers initial college batches | Self-hosted Docker PostgreSQL / SQLite for tests |
| **Backend API** | Render / Railway / Fly.io | Free tier / \$7 monthly per worker | VPS (Hetzner / DigitalOcean) |
| **Web Frontend** | Vercel / Cloudflare Pages | Free tier for open-source & educational projects | Netlify / Nginx on VPS |
| **Android Device** | Any spare Android 8.0+ smartphone | One-time hardware already available | Android Virtual Device (AVD Emulator) |

---

## 9. 12-Phase Master Implementation Plan

1. **PHASE 1: Architecture and Repository Setup** — Directory scaffolding, shared configurations, docs, environment templates, base docker setups.
2. **PHASE 2: Database and Authentication** — SQLAlchemy / Alembic models, password hashing, JWT authentication, role-based access control (RBAC).
3. **PHASE 3: React Dashboard and Category Pages** — Modern Vite + React + Tailwind + Lucide UI with responsive layout, category views, and data visualization.
4. **PHASE 4: FastAPI Ingestion Backend** — Unified ingestion pipeline with all 6 adapters, idempotency hashing, and validation envelopes.
5. **PHASE 5: AI Classification and Extraction** — Gemini integration with structured JSON extraction, date normalization, and fallback mechanisms.
6. **PHASE 6: Duplicate Detection** — Multi-stage deduplication: SHA-256 hash match, normalized text similarity, and canonical parent-child aggregation.
7. **PHASE 7: Android Notification Collector** — Native Android Kotlin app with NotificationListenerService, local Room DB, and background worker.
8. **PHASE 8: Device Registration & Secure Synchronization** — Mutual authentication via device tokens, heartbeat pings, and battery/sync telemetry.
9. **PHASE 9: College Administration Portal** — HOD direct publishing, moderation review queue, source attribution, and device/account governance.
10. **PHASE 10: Official WhatsApp Business Integration** — Webhook signature verification and incoming Meta message adapter.
11. **PHASE 11: Notifications & Analytics** — Deadline reminder engine, student in-app alerts, category trend statistics.
12. **PHASE 12: Testing and Cloud Deployment** — End-to-end testing, Dockerization, and deployment manuals for Vercel, Render, and APK releases.
