import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Boolean, DateTime, JSON
from app.core.database import Base
from app.models.base import GUID


class IntegrationAccount(Base):
    __tablename__ = "integration_accounts"

    id = Column(GUID, primary_key=True, default=uuid.uuid4)
    provider = Column(String(50), index=True, nullable=False)  # e.g. 'whatsapp_cloud_api', 'gemini'
    account_name = Column(String(150), nullable=False)
    external_account_id = Column(String(150), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    status = Column(String(30), default="configured", nullable=False)
    config_metadata = Column(JSON, default=dict, nullable=False)
    last_health_check_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
