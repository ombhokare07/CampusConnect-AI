import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from app.models.source import IngestionSourceType
from app.schemas.ingestion import RawIngestionPayload

PLACEHOLDER_NOTIFICATION_PATTERNS = (
    re.compile(r"^\d+\s+new\s+messages?$", re.IGNORECASE),
    re.compile(r"^checking\s+for\s+(new\s+)?messages?\.{0,3}$", re.IGNORECASE),
    re.compile(r"^you\s+may\s+have\s+new\s+messages?$", re.IGNORECASE),
)

WHATSAPP_EXPORT_LINE_RE = re.compile(
    r"^\[?(\d{1,2}/\d{1,2}/\d{2,4}),\s+(\d{1,2}:\d{2}(?::\d{2})?(?:\s*[APap][Mm])?)\]?\s*[-–]\s*([^:]+):\s*(.+)$"
)


class InternalMessageEnvelope(BaseModel):
    """Unified internal message format produced by all ingestion source adapters."""

    source_type: str
    source_name: str
    message_text: str
    sender: Optional[str] = None
    received_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    original_timestamp: Optional[datetime] = None
    media_available: bool = False
    device_id: Optional[str] = None
    external_message_id: Optional[str] = None
    incomplete_content: bool = False
    metadata: Dict[str, Any] = Field(default_factory=dict)


def _is_placeholder_preview(text: str) -> bool:
    stripped = text.strip()
    return any(p.match(stripped) for p in PLACEHOLDER_NOTIFICATION_PATTERNS)


class AndroidNotificationAdapter:
    """Converts Android NotificationListenerService payloads into the unified envelope."""

    @staticmethod
    def to_envelope(
        payload: RawIngestionPayload,
        authenticated_device_id: str,
    ) -> InternalMessageEnvelope:
        text = payload.message_text.strip()
        incomplete = _is_placeholder_preview(text)
        return InternalMessageEnvelope(
            source_type=IngestionSourceType.ANDROID_NOTIFICATION.value,
            source_name=payload.source_name.strip(),
            message_text=text,
            sender=payload.sender.strip() if payload.sender else None,
            received_at=payload.received_at or datetime.now(timezone.utc),
            original_timestamp=payload.original_timestamp,
            media_available=payload.media_available,
            device_id=authenticated_device_id,
            external_message_id=payload.external_message_id,
            incomplete_content=incomplete,
        )


class WhatsAppCloudAPIAdapter:
    """Converts official Meta WhatsApp Cloud API webhook payloads into unified envelopes."""

    @staticmethod
    def to_envelopes(webhook_payload: Dict[str, Any]) -> List[InternalMessageEnvelope]:
        envelopes: List[InternalMessageEnvelope] = []
        entries = webhook_payload.get("entry") or []
        for entry in entries:
            for change in entry.get("changes") or []:
                value = change.get("value") or {}
                metadata = value.get("metadata") or {}
                channel_name = (
                    metadata.get("display_phone_number")
                    or metadata.get("phone_number_id")
                    or "WhatsApp Business Channel"
                )
                contacts = {
                    c.get("wa_id"): (c.get("profile") or {}).get("name")
                    for c in (value.get("contacts") or [])
                    if c.get("wa_id")
                }

                for msg in value.get("messages") or []:
                    msg_type = msg.get("type", "text")
                    body_text: Optional[str] = None
                    media_available = False

                    if msg_type == "text":
                        body_text = (msg.get("text") or {}).get("body")
                    elif msg_type in {"image", "document", "video"}:
                        media_available = True
                        body_text = (msg.get(msg_type) or {}).get("caption")
                    elif msg_type == "interactive":
                        interactive = msg.get("interactive") or {}
                        body_text = (
                            (interactive.get("button_reply") or {}).get("title")
                            or (interactive.get("list_reply") or {}).get("title")
                        )

                    if not body_text or not body_text.strip():
                        continue

                    ts_raw = msg.get("timestamp")
                    orig_ts: Optional[datetime] = None
                    if ts_raw is not None:
                        try:
                            orig_ts = datetime.fromtimestamp(int(ts_raw), tz=timezone.utc)
                        except (ValueError, TypeError):
                            orig_ts = None

                    wa_from = msg.get("from")
                    sender_name = contacts.get(wa_from) or wa_from

                    envelopes.append(
                        InternalMessageEnvelope(
                            source_type=IngestionSourceType.WHATSAPP_CLOUD_API.value,
                            source_name=str(channel_name),
                            message_text=body_text.strip(),
                            sender=sender_name,
                            received_at=datetime.now(timezone.utc),
                            original_timestamp=orig_ts,
                            media_available=media_available,
                            external_message_id=msg.get("id"),
                        )
                    )
        return envelopes


class CollegeAdminAdapter:
    """Converts direct HOD/Faculty portal announcements into unified envelopes."""

    @staticmethod
    def to_envelope(
        message_text: str,
        source_name: str,
        sender: Optional[str],
        metadata: Optional[Dict[str, Any]] = None,
    ) -> InternalMessageEnvelope:
        now = datetime.now(timezone.utc)
        return InternalMessageEnvelope(
            source_type=IngestionSourceType.COLLEGE_ADMIN.value,
            source_name=source_name.strip(),
            message_text=message_text.strip(),
            sender=sender,
            received_at=now,
            original_timestamp=now,
            media_available=False,
            metadata=metadata or {},
        )


class ManualSubmissionAdapter:
    """Converts student/CR manual submissions into unified envelopes."""

    @staticmethod
    def to_envelope(
        message_text: str,
        source_name: str,
        sender: Optional[str],
        original_timestamp: Optional[datetime] = None,
    ) -> InternalMessageEnvelope:
        return InternalMessageEnvelope(
            source_type=IngestionSourceType.MANUAL_SUBMISSION.value,
            source_name=source_name.strip(),
            message_text=message_text.strip(),
            sender=sender,
            received_at=datetime.now(timezone.utc),
            original_timestamp=original_timestamp,
            media_available=False,
            metadata={"requires_review": True},
        )


class HistoricalImportAdapter:
    """Parses exported WhatsApp .txt chat logs into unified envelopes."""

    @staticmethod
    def to_envelopes(
        raw_export_text: str,
        source_name: str,
    ) -> List[InternalMessageEnvelope]:
        envelopes: List[InternalMessageEnvelope] = []
        current_sender: Optional[str] = None
        current_lines: List[str] = []
        current_ts: Optional[datetime] = None

        def _flush() -> None:
            if not current_lines:
                return
            combined = "\n".join(current_lines).strip()
            if not combined or combined == "<Media omitted>":
                return
            envelopes.append(
                InternalMessageEnvelope(
                    source_type=IngestionSourceType.HISTORICAL_IMPORT.value,
                    source_name=source_name.strip(),
                    message_text=combined,
                    sender=current_sender,
                    received_at=datetime.now(timezone.utc),
                    original_timestamp=current_ts,
                    media_available="<Media omitted>" in combined,
                )
            )

        for line in raw_export_text.splitlines():
            match = WHATSAPP_EXPORT_LINE_RE.match(line)
            if match:
                _flush()
                date_str, time_str, sender_str, msg_body = match.groups()
                current_sender = sender_str.strip()
                current_lines = [msg_body.strip()]
                current_ts = _parse_export_datetime(date_str, time_str)
            elif current_lines:
                current_lines.append(line.rstrip())

        _flush()
        return envelopes


def _parse_export_datetime(date_str: str, time_str: str) -> Optional[datetime]:
    combined = f"{date_str.strip()} {time_str.strip()}"
    formats = (
        "%d/%m/%Y %H:%M",
        "%d/%m/%y %H:%M",
        "%d/%m/%Y %I:%M %p",
        "%d/%m/%y %I:%M %p",
        "%m/%d/%y %H:%M",
        "%m/%d/%Y %H:%M",
    )
    for fmt in formats:
        try:
            return datetime.strptime(combined, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


class OCRUploadAdapter:
    """Extracts text from uploaded text/markdown/CSV documents into a unified envelope."""

    @staticmethod
    def to_envelope(
        extracted_text: str,
        source_name: str,
        filename: str,
        sender: Optional[str] = None,
    ) -> InternalMessageEnvelope:
        return InternalMessageEnvelope(
            source_type=IngestionSourceType.OCR_UPLOAD.value,
            source_name=source_name.strip(),
            message_text=extracted_text.strip(),
            sender=sender,
            received_at=datetime.now(timezone.utc),
            original_timestamp=None,
            media_available=True,
            metadata={"filename": filename},
        )
