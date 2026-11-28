"""#54 Sealed key directory: sealed_devices, sealed_otks, sealed_to_device, sealed_device_changes

Revision ID: a6c8e0f2b4d7
Revises: d2a4b6c8e0f1   (re-point onto the head when this PR gets the migration token)
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'a6c8e0f2b4d7'
down_revision: Union[str, Sequence[str], None] = 'd2a4b6c8e0f1'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("sealed_devices",
        sa.Column("user_id", sa.String(40), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("device_id", sa.String(40), primary_key=True), sa.Column("keys", sa.JSON, nullable=False),
        sa.Column("fallback", sa.JSON, nullable=True), sa.Column("at", sa.BigInteger, nullable=False))
    op.create_table("sealed_otks",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.String(40), nullable=False), sa.Column("device_id", sa.String(40), nullable=False),
        sa.Column("key_id", sa.String(80), nullable=False), sa.Column("key", sa.JSON, nullable=False),
        sa.Column("claimed", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.UniqueConstraint("user_id", "device_id", "key_id", name="uq_sealed_otks_key"))
    op.create_index("ix_sealed_otks_free", "sealed_otks", ["user_id", "device_id", "claimed"])
    op.create_table("sealed_to_device",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.String(40), nullable=False), sa.Column("device_id", sa.String(40), nullable=False),
        sa.Column("sender", sa.String(40), nullable=False), sa.Column("type", sa.String(80), nullable=False),
        sa.Column("content", sa.JSON, nullable=False), sa.Column("txn", sa.String(120), nullable=False),
        sa.Column("at", sa.BigInteger, nullable=False),
        sa.UniqueConstraint("sender", "txn", "user_id", "device_id", name="uq_sealed_to_device_txn"))
    op.create_index("ix_sealed_to_device_inbox", "sealed_to_device", ["user_id", "device_id", "id"])
    op.create_table("sealed_device_changes",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.String(40), nullable=False), sa.Column("at", sa.BigInteger, nullable=False))
    op.create_index("ix_sealed_device_changes_user_id", "sealed_device_changes", ["user_id"])


def downgrade() -> None:
    op.drop_table("sealed_device_changes"); op.drop_index("ix_sealed_to_device_inbox", table_name="sealed_to_device"); op.drop_table("sealed_to_device")
    op.drop_index("ix_sealed_otks_free", table_name="sealed_otks"); op.drop_table("sealed_otks"); op.drop_table("sealed_devices")
