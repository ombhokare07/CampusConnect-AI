# Administration portal and official WhatsApp integration

## Phase 8: secure collector provisioning

Administrators create a collector in `POST /api/v1/devices/provision`. The response contains a generated `device_id` and an opaque device token exactly once. Only a bcrypt hash of the token is stored by the backend. The administrator transfers the values to the approved physical Android device, where the collector stores them in encrypted shared preferences.

The collector sends the credentials in `X-Device-ID` and `X-Device-Token` headers for its heartbeat and batch synchronization requests. Administrators can rotate a token or revoke the device. Revoked devices are rejected immediately. The portal displays heartbeat time, current health state, and upload count; it never displays a stored token.

## Phase 9: college administration portal

The portal calls the following protected APIs:

| Capability | Endpoint | Roles |
| --- | --- | --- |
| Publish official announcement | `POST /api/v1/ingestion/admin` | Faculty, HOD, Administrator |
| Curate/pin/archive canonical announcement | `PATCH /api/v1/announcements/{id}` | Faculty, HOD, Administrator |
| Track source metadata | `GET/POST/PATCH /api/v1/admin/sources` | Staff read; Faculty/HOD/Admin write |
| Resolve review queue | `GET /api/v1/admin/review-queue`, `POST /api/v1/admin/review-queue/{id}/resolve` | Staff |
| Monitor device/processing state | `/api/v1/devices`, `/api/v1/admin/overview`, `/api/v1/admin/processing-failures` | Role protected |

Curating a canonical announcement never edits or deletes `original_messages`; all administrative changes are audit logged. Approving a review marks the announcement verified; rejecting it marks it flagged.

## Phase 10: official Meta WhatsApp Business Platform

The integration endpoint is `GET/POST /api/v1/ingestion/whatsapp/webhook`.

- `GET` handles Meta's `hub.challenge` verification using `WHATSAPP_WEBHOOK_VERIFY_TOKEN`.
- `POST` validates Meta's `X-Hub-Signature-256` HMAC when `WHATSAPP_APP_SECRET` is configured. In production, an unconfigured app secret makes the endpoint unavailable rather than accepting unsigned data.
- Incoming supported message types are converted by `WhatsAppCloudAPIAdapter` into the same internal envelope used by every other source. The official `wamid` becomes the idempotency key.
- The portal reports only whether each credential is configured. Credentials themselves remain environment variables and are never persisted in or returned by the API.

This adapter supports only messages Meta actually delivers to the business account. It does not scrape WhatsApp Web, capture sessions, or claim access to arbitrary existing group chats. The Android collector remains independent and ingests WhatsApp/WhatsApp Business notifications delivered to its dedicated device, regardless of group name; Android-collected announcements require human review before student publication.
