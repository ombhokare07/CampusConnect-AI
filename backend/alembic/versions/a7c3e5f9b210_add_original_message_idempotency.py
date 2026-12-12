"""add original message idempotency index

Revision ID: a7c3e5f9b210
Revises: 6d4f8a3c2b10
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a7c3e5f9b210"
down_revision: Union[str, None] = "6d4f8a3c2b10"
branch_labels: Union[Sequence[str], None] = None
depends_on: Union[str, None] = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(
            sa.Column("password_changed_at", sa.DateTime(timezone=True), nullable=True)
        )
    op.execute(
        """
        WITH ranked AS (
            SELECT id,
                   ROW_NUMBER() OVER (
                       PARTITION BY source_type, source_name, external_message_id
                       ORDER BY received_at ASC, id ASC
                   ) AS duplicate_number
            FROM original_messages
            WHERE external_message_id IS NOT NULL
        )
        UPDATE original_messages
        SET external_message_id = NULL
        WHERE id IN (SELECT id FROM ranked WHERE duplicate_number > 1)
        """
    )
    op.create_index(
        "uq_original_external_message",
        "original_messages",
        ["source_type", "source_name", "external_message_id"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_original_external_message", table_name="original_messages")
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("password_changed_at")
