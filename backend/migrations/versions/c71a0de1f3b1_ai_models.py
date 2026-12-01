"""R71 own AI models: the registry (one table). Versions per model name; exactly one ACTIVE per (name, mode), enforced by a partial
unique index on Postgres (and by the row lock in ai.py everywhere). Blobs are small (< 5 MB, checked on write).

Revision ID: c71a0de1f3b1
Revises: e7f9b1d3c5a8
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'c71a0de1f3b1'
down_revision: Union[str, Sequence[str], None] = 'e7f9b1d3c5a8'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ai_models",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column("name", sa.String(40), nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("mode", sa.String(6), nullable=False),
        sa.Column("status", sa.String(10), nullable=False, server_default="candidate"),
        sa.Column("blob", sa.LargeBinary, nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("metrics", sa.JSON, nullable=False),
        sa.Column("trained_at", sa.BigInteger, nullable=False),
        sa.Column("trained_by", sa.String(120), nullable=False, server_default=""),
        sa.Column("parent_version", sa.Integer, nullable=True),
        sa.Column("note", sa.String(300), nullable=False, server_default=""),
        sa.UniqueConstraint("name", "version", name="uq_ai_models_name_version"),
    )
    op.create_index("ix_ai_models_name_status", "ai_models", ["name", "status"])
    op.create_index("uq_ai_models_one_active", "ai_models", ["name", "mode"], unique=True,
                    postgresql_where=sa.text("status = 'active'"), sqlite_where=sa.text("status = 'active'"))   # partial: one ACTIVE per name+mode


def downgrade() -> None:
    op.drop_index("uq_ai_models_one_active", table_name="ai_models")
    op.drop_index("ix_ai_models_name_status", table_name="ai_models")
    op.drop_table("ai_models")
