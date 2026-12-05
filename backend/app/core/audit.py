from typing import Optional
from uuid import UUID
from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.audit import AuditLog


async def record_audit_log(
    db: AsyncSession,
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    actor_user_id: Optional[UUID] = None,
    actor_device_id: Optional[UUID] = None,
    request: Optional[Request] = None,
    details: Optional[dict] = None,
) -> AuditLog:
    """Persist an immutable audit log entry for security and governance events."""
    ip_address = None
    user_agent = None
    if request is not None:
        if request.client:
            ip_address = request.client.host
        user_agent = request.headers.get("user-agent", "")[:255] or None

    entry = AuditLog(
        actor_user_id=actor_user_id,
        actor_device_id=actor_device_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        ip_address=ip_address,
        user_agent=user_agent,
        details=details or {},
    )
    db.add(entry)
    return entry
