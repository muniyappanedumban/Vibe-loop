"""HGV2-09 qr_tokens: scoped, hashed, expiring, revocable QR invite tokens

Revision ID: a3c5e7f9b1d2
Revises: f7c9e1a3b5d6
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'a3c5e7f9b1d2'
down_revision: Union[str, Sequence[str], None] = 'f7c9e1a3b5d6'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "qr_tokens",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("kind", sa.String(12), nullable=False),
        sa.Column("target_kind", sa.String(12), nullable=False),
        sa.Column("target_id", sa.String(40), nullable=False),
        sa.Column("created_by", sa.String(40), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("expires_at", sa.BigInteger, nullable=False),
        sa.Column("max_uses", sa.Integer, nullable=True),
        sa.Column("uses", sa.Integer, nullable=False, server_default="0"),
        sa.Column("revoked_at", sa.BigInteger, nullable=True),
        sa.Column("at", sa.BigInteger, nullable=False),
    )
    op.create_index("ix_qr_tokens_target", "qr_tokens", ["target_kind", "target_id"])


def downgrade() -> None:
    op.drop_index("ix_qr_tokens_target", table_name="qr_tokens")
    op.drop_table("qr_tokens")
