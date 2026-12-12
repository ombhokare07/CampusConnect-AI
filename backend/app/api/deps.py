import uuid
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import Depends, HTTPException, status, Header
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.core.config import settings
from app.core.database import get_db
from app.core.security import decode_access_token, verify_password
from app.models.user import User, UserRole
from app.models.device import AndroidDevice
from app.models.token import RevokedToken

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_PREFIX}/auth/token"

)

oauth2_scheme_optional = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_PREFIX}/auth/token",
    auto_error=False,

)


def _token_was_issued_before_user_update(payload: dict, user: User) -> bool:
    password_changed_at = getattr(user, "password_changed_at", None)
    if password_changed_at is None:
        return False
    token_changed_at = payload.get("pwd_changed_at")
    if token_changed_at is None:
        return True
    try:
        changed = password_changed_at
        if changed.tzinfo is None:
            changed = changed.replace(tzinfo=timezone.utc)
        else:
            changed = changed.astimezone(timezone.utc)
        return float(token_changed_at) != changed.timestamp()
    except (TypeError, ValueError, OverflowError):
        return True


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db)
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception

    jti = payload.get("jti")
    if jti:
        revoked_res = await db.execute(select(RevokedToken).where(RevokedToken.jti == jti))
        if revoked_res.scalars().first() is not None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token has been revoked",
                headers={"WWW-Authenticate": "Bearer"},
            )

    user_id_str: str = payload.get("sub")
    if user_id_str is None:
        raise credentials_exception
    
    try:
        user_uuid = uuid.UUID(user_id_str)
    except ValueError:
        raise credentials_exception

    result = await db.execute(select(User).where(User.id == user_uuid))
    user = result.scalars().first()
    if user is None:
        raise credentials_exception
    if _token_was_issued_before_user_update(payload, user):
        raise credentials_exception
    return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user)
) -> User:
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user"
        )
    return current_user


async def get_optional_current_user(
    token: Optional[str] = Depends(oauth2_scheme_optional),
    db: AsyncSession = Depends(get_db)
) -> Optional[User]:
    """Get current user if token is valid, otherwise return None.

    Does not raise 401 for missing or invalid tokens - returns None instead.
    """
    if not token:
        return None
    try:
        payload = decode_access_token(token)
        if payload is None:
            return None

        jti = payload.get("jti")
        if jti:
            revoked_res = await db.execute(select(RevokedToken).where(RevokedToken.jti == jti))
            if revoked_res.scalars().first() is not None:
                return None

        user_id_str: str = payload.get("sub")
        if user_id_str is None:
            return None

        try:
            user_uuid = uuid.UUID(user_id_str)
        except ValueError:
            return None

        result = await db.execute(select(User).where(User.id == user_uuid))
        user = result.scalars().first()
        if user is None or not user.is_active:
            return None
        if _token_was_issued_before_user_update(payload, user):
            return None
        return user
    except Exception:
        return None


def require_roles(allowed_roles: List[UserRole]):
    async def role_checker(current_user: User = Depends(get_current_active_user)) -> User:
        user_role_str = current_user.role.lower()
        allowed_roles_str = [r.value.lower() for r in allowed_roles]
        
        # 'admin' has superuser access to all role-restricted routes
        if user_role_str != UserRole.ADMIN.value.lower() and user_role_str not in allowed_roles_str:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Operation not permitted. Required roles: {[r.value for r in allowed_roles]}"
            )
        return current_user
    return role_checker


async def get_authenticated_device(
    x_device_id: Optional[str] = Header(None, alias="X-Device-ID"),
    x_device_token: Optional[str] = Header(None, alias="X-Device-Token"),
    db: AsyncSession = Depends(get_db)
) -> AndroidDevice:
    if not x_device_id or not x_device_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-Device-ID or X-Device-Token headers"
        )
    
    result = await db.execute(
        select(AndroidDevice).where(
            AndroidDevice.device_id == x_device_id,
            AndroidDevice.is_active == True
        )
    )
    device = result.scalars().first()
    if not device:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Device not recognized or deactivated"
        )
    
    try:
        valid_token = verify_password(x_device_token, device.auth_token)
    except (ValueError, TypeError):
        valid_token = False
    if not valid_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid device credentials"
        )
    
    return device
