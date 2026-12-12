# Phase 7 — CampusConnect Collector

The Android collector is a native Kotlin application in `android-collector/`. It uses Android's public `NotificationListenerService` only; it does not use WhatsApp Web, scraping, accessibility automation, cookies or reverse-engineered APIs.

## What it collects

Only notifications from `com.whatsapp` and `com.whatsapp.w4b` are considered. When collection is active, the app queues a preview only if its text contains a recognized campus-announcement cue (for example, internship, placement, scholarship, workshop, exam, deadline, or registration). Other previews and notification placeholders are discarded before they enter the Room queue; the backend repeats the cue check and does not persist non-matching Android previews. There is no group-name allowlist.

Cue matching is a candidate filter, not semantic verification: an unrelated message that happens to contain a cue may still reach backend processing. Android candidates always require human review before students can see them, even when AI confidence is high. Since Android may deliver private one-to-one messages as well as group notifications, use a dedicated device/account, obtain appropriate consent, and understand that notification access exposes previews to the app while enabled.

Eligible messages are stored first in an on-device Room database. `WorkManager` sends pending batches to `POST /api/v1/ingestion/android` over HTTPS with exponential retry. A batch item is removed after the backend acknowledges it as created, merged, or intentionally ignored; accepted messages use a persisted external message ID for idempotent delivery.

## Setup and build

1. Open `android-collector/` in Android Studio (Java 17, Android SDK 35).
2. Build and install the debug APK on the designated college device.
3. In the app, save an **HTTPS** backend URL and the device ID/token returned once by the administrator's device-provisioning workflow. No group-name configuration is needed.
4. Use **Grant notification access** to open Android's system screen and explicitly enable CampusConnect Collector.
5. Keep WhatsApp notifications and their previews enabled for the conversations the dedicated device is authorized to collect. Use **Allow background operation** if the device permits it.

## Limits and privacy

The collector can only receive notifications Android delivers. It cannot recover muted-conversation messages, disabled notifications, hidden preview content, history before installation, deleted/disappearing messages, or original media files. Collection can be paused from the app at any time. Device credentials are held in encrypted Android preferences. The Room queue stores delivered notification previews in app-private storage; message content is not separately encrypted by the app.
