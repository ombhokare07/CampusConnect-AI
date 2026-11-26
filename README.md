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
2. **Unified Ingestion Bus (FastAPI):** Centralized multi-source ingestion handling Android notifications, Meta WhatsApp Cloud API, direct HOD publishing, manual student submissions, and document OCR.
3. **AI Intelligence Engine:** Gemini-powered classification (15 categories), structured field extraction, date normalization (Asia/Kolkata), and priority scoring.
4. **Duplicate Detection System:** SHA-256 content hashing and fuzzy similarity matching to merge cross-posted announcements while preserving full multi-group lineage.
5. **Campus Dashboard (React + TypeScript + Tailwind):** Fast, modern, responsive portal for students, faculty, and moderators.
6. **Relational Database (PostgreSQL):** Relational schema tracking users, roles, original raw messages, canonical announcements, and student application pipelines.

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

---

## 🛡️ Privacy & Compliance
- **Zero Unofficial Scraping:** No headless browser sessions, reverse-engineered protocols, or cookie theft.
- **Explicit OS Authorization:** Uses native Android `NotificationListenerService` granted explicitly by the device administrator.
- **Group Allowlists:** Only notifications matching approved academic group keywords are processed; personal chats are immediately dropped in memory.
