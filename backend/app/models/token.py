import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, DateTime, ForeignKey
from app.core.database import Base
from app.models.base import GUID


class RevokedToken(Base):
    __tablename__ = "revoked_tokens"

    id = Column(GUID, primary_key=True, default=uuid.uuid4)
    jti = Column(String(64), unique=True, index=True, nullable=False)
    user_id = Column(GUID, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    revoked_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=True)
