"""EM-21-031 dead_letters (failed work kept for retry with backoff)

Revision ID: c8e0a2b4d6f9
Revises: bbce524573b6   (re-point onto the head when this PR gets the migration token)   (re-point onto the head when this PR gets the migration token)
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'c8e0a2b4d6f9'
down_revision: Union[str, Sequence[str], None] = 'bbce524573b6'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("dead_letters",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("source", sa.String(20), nullable=False), sa.Column("ref", sa.String(80), nullable=False, server_default=""),
        sa.Column("payload", sa.JSON, nullable=False), sa.Column("error", sa.Text, nullable=False, server_default=""),
        sa.Column("attempts", sa.Integer, nullable=False, server_default="0"),
        sa.Column("status", sa.String(10), nullable=False, server_default="open"),
        sa.Column("next_at", sa.BigInteger, nullable=False), sa.Column("at", sa.BigInteger, nullable=False))
    op.create_index("ix_dead_letters_due", "dead_letters", ["status", "next_at"])


def downgrade() -> None:
    op.drop_index("ix_dead_letters_due", table_name="dead_letters"); op.drop_table("dead_letters")
