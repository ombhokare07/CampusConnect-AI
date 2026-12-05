"""add notification preferences

Revision ID: 6d4f8a3c2b10
Revises: 95a620dbef13
"""

from alembic import op
import sqlalchemy as sa
from app.models.base import GUID

revision = "6d4f8a3c2b10"
down_revision = "95a620dbef13"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "notification_preferences",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("user_id", GUID(), nullable=False),
        sa.Column("internship_alerts", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("hackathon_alerts", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("workshop_alerts", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("academic_alerts", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("deadline_reminders", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )
    op.create_index(op.f("ix_notification_preferences_user_id"), "notification_preferences", ["user_id"], unique=True)


def downgrade() -> None:
    op.drop_index(op.f("ix_notification_preferences_user_id"), table_name="notification_preferences")
    op.drop_table("notification_preferences")
