
import asyncio
import getpass

from sqlalchemy import select

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.audit import record_audit_log
from app.core.security import get_password_hash
from app.models.user import User, UserRole


TARGET_EMAIL = "admin@campusconnect.edu"


async def main():
    # Restrict recovery to local development with SQLite.
    if settings.ENVIRONMENT.lower() != "development":
        raise RuntimeError("Blocked: development environment required.")

    if not settings.DATABASE_URL.startswith("sqlite"):
        raise RuntimeError("Blocked: SQLite database required.")

    print("Local administrator password recovery")
    print("Target account:", TARGET_EMAIL)

    password = getpass.getpass("Enter new administrator password: ")
    confirmation = getpass.getpass("Confirm new password: ")

    if password != confirmation:
        raise ValueError("Passwords do not match.")

    if len(password) < 4:
        raise ValueError("Use a password with at least 4 characters.")

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(User).where(User.email == TARGET_EMAIL)
        )
        user = result.scalar_one_or_none()

        if user is None:
            raise RuntimeError("Administrator account not found.")

        if user.role != UserRole.ADMIN.value:
            raise RuntimeError("Target account is not an administrator.")

        if not user.is_active:
            raise RuntimeError("Administrator account is inactive.")

        confirmation = input(
            "Type RECOVER to update this account's password: "
        )

        if confirmation != "RECOVER":
            print("Cancelled. No changes made.")
            return

        user.hashed_password = get_password_hash(password)

        await record_audit_log(
            db,
            action="admin.local_password_recovery",
            resource_type="user",
            resource_id=str(user.id),
            actor_user_id=user.id,
            details={
                "method": "local_development_password_recovery",
            },
        )

        await db.commit()

    print("Administrator password updated successfully.")
    print("Existing account and other users were preserved.")


if __name__ == "__main__":
    asyncio.run(main())
