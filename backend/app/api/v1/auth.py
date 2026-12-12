from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.core.audit import record_audit_log
from app.core.config import settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    decode_access_token,
    get_password_hash,
    verify_password,
)
from app.models.token import RevokedToken
from app.models.user import User, UserRole
from app.schemas.user import (
    PasswordChangeRequest,
    Token,
    UserCreate,
    UserLogin,
    UserResponse,
    UserUpdateProfile,
)
from app.api.deps import get_current_active_user, oauth2_scheme

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register_user(
    user_in: UserCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Register a new user. Public registration defaults to student unless bootstrapping the first user."""
    normalized_email = user_in.email.lower()
    existing = await db.execute(select(User).where(User.email == normalized_email))
    if existing.scalars().first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A user with this email address already exists.",
        )

    requested_role = user_in.role.value if hasattr(user_in.role, "value") else str(user_in.role)
    privileged_roles = {
        UserRole.ADMIN.value,
        UserRole.HOD.value,
        UserRole.FACULTY.value,
        UserRole.MODERATOR.value,
    }
    if requested_role in privileged_roles:
        user_count = (await db.execute(select(func.count(User.id)))).scalar_one()
        bootstrap_secret = getattr(user_in, "bootstrap_secret", None)
        bootstrap_allowed = (
            user_count == 0
            and bool(settings.INITIAL_ADMIN_BOOTSTRAP_SECRET)
            and bootstrap_secret == settings.INITIAL_ADMIN_BOOTSTRAP_SECRET
        )
        if not bootstrap_allowed:
            requested_role = UserRole.STUDENT.value

    user = User(
        email=normalized_email,
        hashed_password=get_password_hash(user_in.password),
        full_name=user_in.full_name,
        department=user_in.department,
        academic_year=user_in.academic_year,
        role=requested_role,
        is_active=True,
    )
    db.add(user)
    await db.flush()

    await record_audit_log(
        db,
        action="auth.register",
        resource_type="user",
        resource_id=str(user.id),
        actor_user_id=user.id,
        request=request,
        details={"email": user.email, "assigned_role": user.role},
    )
    await db.commit()
    await db.refresh(user)
    return user


async def _authenticate_user(
    email: str,
    password: str,
    request: Request,
    db: AsyncSession,
) -> Token:
    normalized_email = email.lower()
    result = await db.execute(select(User).where(User.email == normalized_email))
    user = result.scalars().first()

    if not user or not verify_password(password, user.hashed_password):
        await record_audit_log(
            db,
            action="auth.login_failed",
            resource_type="user",
            resource_id=str(user.id) if user else None,
            actor_user_id=user.id if user else None,
            request=request,
            details={"email": normalized_email},
        )
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This account is deactivated.",
        )

    user.last_login_at = datetime.now(timezone.utc)
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    token = create_access_token(
        subject=str(user.id),
        expires_delta=access_token_expires,
        extra_claims={
            "role": user.role,
            "pwd_changed_at": (
                user.password_changed_at.timestamp()
                if user.password_changed_at is not None
                else None
            ),
        },
    )

    await record_audit_log(
        db,
        action="auth.login",
        resource_type="user",
        resource_id=str(user.id),
        actor_user_id=user.id,
        request=request,
        details={"role": user.role},
    )
    await db.commit()
    await db.refresh(user)

    return Token(
        access_token=token,
        token_type="bearer",
        user=UserResponse.model_validate(user),
    )


@router.post("/login", response_model=Token)
async def login(
    login_data: UserLogin,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Authenticate with email and password to receive a JWT access token."""
    return await _authenticate_user(login_data.email, login_data.password, request, db)


@router.post("/token", response_model=Token)
async def login_for_access_token(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    """OAuth2 compatible token login for Swagger UI."""
    return await _authenticate_user(form_data.username, form_data.password, request, db)


@router.post("/logout", status_code=status.HTTP_200_OK)
async def logout(
    request: Request,
    token: str = Depends(oauth2_scheme),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """Revoke the current JWT access token."""
    payload = decode_access_token(token)
    jti = payload.get("jti") if payload else None
    exp_ts = payload.get("exp") if payload else None
    expires_at = datetime.fromtimestamp(exp_ts, tz=timezone.utc) if exp_ts else None

    if jti:
        existing = await db.execute(select(RevokedToken).where(RevokedToken.jti == jti))
        if existing.scalars().first() is None:
            db.add(
                RevokedToken(
                    jti=jti,
                    user_id=current_user.id,
                    expires_at=expires_at,
                )
            )

    await record_audit_log(
        db,
        action="auth.logout",
        resource_type="user",
        resource_id=str(current_user.id),
        actor_user_id=current_user.id,
        request=request,
    )
    await db.commit()
    return {"message": "Successfully logged out."}


@router.get("/me", response_model=UserResponse)
async def get_current_user_profile(
    current_user: User = Depends(get_current_active_user),
):
    """Retrieve profile and permissions of currently authenticated user."""
    return current_user


@router.patch("/me", response_model=UserResponse)
async def update_current_user_profile(
    profile_in: UserUpdateProfile,
    request: Request,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """Update the authenticated user's own profile fields."""
    updated_fields = []
    if profile_in.full_name is not None:
        current_user.full_name = profile_in.full_name
        updated_fields.append("full_name")
    if profile_in.department is not None:
        current_user.department = profile_in.department
        updated_fields.append("department")
    if profile_in.academic_year is not None:
        current_user.academic_year = profile_in.academic_year
        updated_fields.append("academic_year")

    if updated_fields:
        await record_audit_log(
            db,
            action="auth.profile_update",
            resource_type="user",
            resource_id=str(current_user.id),
            actor_user_id=current_user.id,
            request=request,
            details={"updated_fields": updated_fields},
        )
        await db.commit()
        await db.refresh(current_user)

    return current_user


@router.post("/change-password", status_code=status.HTTP_200_OK)
async def change_password(
    payload: PasswordChangeRequest,
    request: Request,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    """Change the authenticated user's password after verifying current password."""
    if not verify_password(payload.current_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )

    current_user.hashed_password = get_password_hash(payload.new_password)
    current_user.password_changed_at = datetime.now(timezone.utc)
    await record_audit_log(
        db,
        action="auth.password_change",
        resource_type="user",
        resource_id=str(current_user.id),
        actor_user_id=current_user.id,
        request=request,
    )
    await db.commit()
    return {"message": "Password updated successfully."}
