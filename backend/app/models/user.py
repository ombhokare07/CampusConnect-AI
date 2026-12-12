import uuid
from enum import Enum
from datetime import datetime, timezone
from sqlalchemy import Column, String, Boolean, DateTime
from app.core.database import Base
from app.models.base import GUID


class UserRole(str, Enum):
    STUDENT = "student"
    MODERATOR = "moderator"
    FACULTY = "faculty"
    HOD = "hod"
    ADMIN = "admin"


class User(Base):
    __tablename__ = "users"

    id = Column(GUID, primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(150), nullable=False)
    department = Column(String(100), nullable=True)
    academic_year = Column(String(20), nullable=True)
    role = Column(String(30), default=UserRole.STUDENT.value, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    last_login_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)
    password_changed_at = Column(DateTime(timezone=True), nullable=True)
