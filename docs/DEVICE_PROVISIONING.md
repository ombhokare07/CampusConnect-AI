# Phase 8 — Device Provisioning and Secure Synchronization

Android collector devices are provisioned by an Administrator, not self-registered. `POST /api/v1/devices/provision` creates a server-generated collector ID and a 256-bit device token. The token appears only in that response; the server stores a bcrypt hash and all device list/status responses omit the secret.

## Lifecycle

1. An administrator provisions a named collector device.
2. The administrator transfers the collector ID and one-time token through an approved secure channel and enters them in the app's encrypted settings.
3. The app sends its authenticated heartbeat to `POST /api/v1/devices/heartbeat` and batches eligible messages to `/api/v1/ingestion/android`.
4. HODs and administrators can inspect status. Only administrators can rotate a token or revoke a device. Rotation invalidates the previous token immediately; revocation blocks both heartbeat and ingestion.

The collector sends app version, battery level, buffered-message count, and local success/failure counters. The backend records heartbeat and sync timestamps, health status, upload count, failure count, and audit events. Ingestion rejects a body whose `device_id` does not match the authenticated device header.

## Existing development devices

The Phase 8 migration invalidates legacy plaintext device credentials rather than retaining them. Re-provision those devices after migration. This applies to old development records only; new devices are bcrypt-protected from creation.
