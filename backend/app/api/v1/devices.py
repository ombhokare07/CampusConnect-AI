import secrets
from datetime import datetime, timezone
from typing import List
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.api.deps import get_authenticated_device, require_roles
from app.core.audit import record_audit_log
from app.core.database import get_db
from app.core.security import get_password_hash
from app.models.device import AndroidDevice
from app.models.user import User, UserRole
from app.schemas.device import DeviceHeartbeat, DeviceProvisionResponse, DeviceRegisterRequest, DeviceResponse

router = APIRouter(prefix="/devices", tags=["Device Management"])


def _new_token() -> str:
    return secrets.token_urlsafe(32)


async def _get_device(db: AsyncSession, device_uuid: UUID) -> AndroidDevice:
    device = (await db.execute(select(AndroidDevice).where(AndroidDevice.id == device_uuid))).scalars().first()
    if not device:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found.")
    return device


@router.post("/provision", response_model=DeviceProvisionResponse, status_code=status.HTTP_201_CREATED)
async def provision_device(
    payload: DeviceRegisterRequest,
    request: Request,
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: AsyncSession = Depends(get_db),
):
    raw_token = _new_token()
    device = AndroidDevice(
        device_id=f"collector-{uuid4().hex[:16]}",
        device_name=payload.device_name.strip(),
        auth_token=get_password_hash(raw_token),
        app_version=payload.app_version,
        is_active=True,
        last_sync_status="never",
    )
    db.add(device)
    await db.flush()
    await record_audit_log(
        db, action="device.provision", resource_type="android_device", resource_id=device.device_id,
        actor_user_id=current_user.id, request=request, details={"device_name": device.device_name},
    )
    await db.commit()
    await db.refresh(device)
    return DeviceProvisionResponse(device=DeviceResponse.model_validate(device), device_token=raw_token)


@router.get("", response_model=List[DeviceResponse])
async def list_devices(
    current_user: User = Depends(require_roles([UserRole.HOD, UserRole.ADMIN])),
    db: AsyncSession = Depends(get_db),
):
    devices = (await db.execute(select(AndroidDevice).order_by(AndroidDevice.created_at.desc()))).scalars().all()
    return [DeviceResponse.model_validate(device) for device in devices]


@router.get("/{device_uuid}", response_model=DeviceResponse)
async def get_device(
    device_uuid: UUID,
    current_user: User = Depends(require_roles([UserRole.HOD, UserRole.ADMIN])),
    db: AsyncSession = Depends(get_db),
):
    return DeviceResponse.model_validate(await _get_device(db, device_uuid))


@router.post("/{device_uuid}/rotate-token", response_model=DeviceProvisionResponse)
async def rotate_device_token(
    device_uuid: UUID,
    request: Request,
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: AsyncSession = Depends(get_db),
):
    device = await _get_device(db, device_uuid)
    raw_token = _new_token()
    device.auth_token = get_password_hash(raw_token)
    device.last_sync_status = "credential_rotated"
    await record_audit_log(
        db, action="device.token_rotated", resource_type="android_device", resource_id=device.device_id,
        actor_user_id=current_user.id, request=request,
    )
    await db.commit()
    await db.refresh(device)
    return DeviceProvisionResponse(device=DeviceResponse.model_validate(device), device_token=raw_token)


@router.post("/{device_uuid}/revoke", response_model=DeviceResponse)
async def revoke_device(
    device_uuid: UUID,
    request: Request,
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: AsyncSession = Depends(get_db),
):
    device = await _get_device(db, device_uuid)
    device.is_active = False
    device.last_sync_status = "revoked"
    await record_audit_log(
        db, action="device.revoked", resource_type="android_device", resource_id=device.device_id,
        actor_user_id=current_user.id, request=request,
    )
    await db.commit()
    await db.refresh(device)
    return DeviceResponse.model_validate(device)


@router.post("/heartbeat", response_model=DeviceResponse)
async def heartbeat(
    payload: DeviceHeartbeat,
    request: Request,
    device: AndroidDevice = Depends(get_authenticated_device),
    db: AsyncSession = Depends(get_db),
):
    device.last_heartbeat_at = datetime.now(timezone.utc)
    device.last_sync_status = "healthy"
    if payload.battery_level is not None:
        device.battery_level = payload.battery_level
    if payload.app_version:
        device.app_version = payload.app_version
    device.messages_uploaded = max(device.messages_uploaded or 0, payload.uploaded_count)
    device.failed_sync_count = max(device.failed_sync_count or 0, payload.failed_sync_count)
    await record_audit_log(
        db, action="device.heartbeat", resource_type="android_device", resource_id=device.device_id,
        actor_device_id=device.id, request=request,
        details={"pending_messages": payload.pending_messages, "received_count": payload.received_count},
    )
    await db.commit()
    await db.refresh(device)
    return DeviceResponse.model_validate(device)
