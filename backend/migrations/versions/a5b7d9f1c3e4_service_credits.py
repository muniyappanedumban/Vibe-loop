"""HGV2-22 service credits: credit_accounts, credit_entries

Revision ID: a5b7d9f1c3e4
Revises: f4a6c8e0b2d3
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'a5b7d9f1c3e4'
down_revision: Union[str, Sequence[str], None] = 'f4a6c8e0b2d3'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "credit_accounts",
        sa.Column("user_id", sa.String(40), primary_key=True),
        sa.Column("frozen", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("freeze_reason", sa.String(200), nullable=False, server_default=""),
        sa.Column("at", sa.BigInteger, nullable=False),
    )
    op.create_table(
        "credit_entries",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.String(40), nullable=False, index=True),
        sa.Column("kind", sa.String(8), nullable=False),
        sa.Column("available", sa.Integer, nullable=False, server_default="0"),
        sa.Column("reserved", sa.Integer, nullable=False, server_default="0"),
        sa.Column("ref", sa.String(80), nullable=False, server_default="", index=True),
        sa.Column("idem", sa.String(120), nullable=False, unique=True),
        sa.Column("note", sa.String(200), nullable=False, server_default=""),
        sa.Column("by", sa.String(120), nullable=False, server_default=""),
        sa.Column("at", sa.BigInteger, nullable=False, index=True),
    )


def downgrade() -> None:
    op.drop_table("credit_entries"); op.drop_table("credit_accounts")
