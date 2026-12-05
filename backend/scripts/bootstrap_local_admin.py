import asyncio
from sqlalchemy import select

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.audit import record_audit_log
from app.models.user import User, UserRole


async def main():
    if settings.ENVIRONMENT.lower() != "development":
        raise RuntimeError("Blocked: this script only runs in development.")

    email = input("Enter your registered account email: ").strip().lower()
    if not email:
        raise ValueError("Email is required.")

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(User).where(User.email == email))
        user = result.scalars().first()

        if not user:
            raise RuntimeError("Account not found. No changes made.")

        admins = await db.execute(
            select(User).where(User.role == UserRole.ADMIN.value)
        )
        if admins.scalars().first():
            raise RuntimeError("An administrator already exists. No changes made.")

        if not user.is_active:
            raise RuntimeError("Account is inactive. No changes made.")

        if user.role == UserRole.ADMIN.value:
            raise RuntimeError("Account is already an administrator.")

        print("\nAccount found:", user.email)
        print("Current role:", user.role)
        print("New role: admin")

        confirmation = input(
            "\nType PROMOTE to confirm this local development change: "
        )
        if confirmation != "PROMOTE":
            print("Cancelled. No changes made.")
            return

        previous_role = user.role
        user.role = UserRole.ADMIN.value

        await record_audit_log(
            db,
            action="admin.local_bootstrap",
            resource_type="user",
            resource_id=str(user.id),
            actor_user_id=user.id,
            details={
                "previous_role": previous_role,
                "new_role": UserRole.ADMIN.value,
                "method": "one_time_local_development_bootstrap",
            },
        )

        await db.commit()
        print("\nSUCCESS: Existing account promoted to admin.")
        print("Audit record saved.")


if __name__ == "__main__":
    asyncio.run(main())
