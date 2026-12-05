# Phase 7 — CampusConnect Collector

The Android collector is a native Kotlin application in `android-collector/`. It uses Android's public `NotificationListenerService` only; it does not use WhatsApp Web, scraping, accessibility automation, cookies or reverse-engineered APIs.

## What it collects

Only notifications from `com.whatsapp` and `com.whatsapp.w4b` are considered. A notification is stored only when notification collection is active and its conversation title matches a locally configured approved-group allowlist. The app captures the title, preview/body text, available sender, and notification time. It marks placeholder previews such as `5 new messages` as incomplete; it does not invent missing text.

Eligible messages are stored first in an on-device Room database. `WorkManager` sends pending batches to `POST /api/v1/ingestion/android` over HTTPS with exponential retry. The source record is removed only after the backend returns `created`, `duplicate_merged`, or `ignored_unapproved`; this makes delivery idempotent through the persisted external message ID.

## Setup and build

1. Open `android-collector/` in Android Studio (Java 17, Android SDK 35).
2. Build and install the debug APK on the designated college device.
3. In the app, save an **HTTPS** backend URL, provisioned device ID/token, and approved group allowlist. The backend device-provisioning workflow belongs to Phase 8.
4. Use **Grant notification access** to open Android's system screen and explicitly enable CampusConnect Collector.
5. Keep WhatsApp notifications and their previews enabled for the approved groups. Use **Allow background operation** if the device permits it.

## Limits and privacy

The collector can only receive notifications Android delivers. It cannot recover muted-group messages, disabled notifications, hidden preview content, history before installation, deleted/disappearing messages, or original media files. Collection can be paused from the app at any time. Credentials are held in encrypted Android preferences and the Room queue contains only allowlisted announcement data.
