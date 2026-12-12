"""add device telemetry

Revision ID: 95a620dbef13
Revises: 1faff72e8237
"""

from alembic import op
import sqlalchemy as sa

revision = "95a620dbef13"
down_revision = "1faff72e8237"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("android_devices") as batch_op:
        batch_op.add_column(sa.Column("last_heartbeat_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("last_sync_status", sa.String(length=30), nullable=False, server_default="never"))
        batch_op.add_column(sa.Column("last_sync_error", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("messages_uploaded", sa.Integer(), nullable=False, server_default="0"))
        batch_op.add_column(sa.Column("failed_sync_count", sa.Integer(), nullable=False, server_default="0"))
    # Earlier development builds stored raw tokens. They cannot be converted to
    # a bcrypt hash without keeping the secret, so revoke them safely. An admin
    # must provision/rotate the collector and distribute its new one-time token.
    op.execute(
        "UPDATE android_devices "
        "SET auth_token = '__REPROVISION_REQUIRED__', "
        "is_active = FALSE, "
        "last_sync_status = 'reprovision_required'"
    )


def downgrade() -> None:
    with op.batch_alter_table("android_devices") as batch_op:
        batch_op.drop_column("failed_sync_count")
        batch_op.drop_column("messages_uploaded")
        batch_op.drop_column("last_sync_error")
        batch_op.drop_column("last_sync_status")
        batch_op.drop_column("last_heartbeat_at")
