"""EM-03 Blueprint: ui_layouts (versioned server-driven screens)

Revision ID: b7d9f1a3c5e8
Revises: f5d7e9a1b3c6   (re-point onto the head when this PR gets the migration token)
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'b7d9f1a3c5e8'
down_revision: Union[str, Sequence[str], None] = 'f5d7e9a1b3c6'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("ui_layouts",
        sa.Column("id", sa.String(40), primary_key=True),
        sa.Column("screen", sa.String(42), nullable=False), sa.Column("platform", sa.String(5), nullable=False),
        sa.Column("version", sa.Integer, nullable=False), sa.Column("status", sa.String(10), nullable=False, server_default="draft"),
        sa.Column("spec", sa.JSON, nullable=False), sa.Column("note", sa.String(200), nullable=False, server_default=""),
        sa.Column("rollout_pct", sa.Integer, nullable=False, server_default="100"), sa.Column("rollout_users", sa.JSON, nullable=False),
        sa.Column("publish_at", sa.BigInteger, nullable=True),
        sa.Column("created_by", sa.String(40), sa.ForeignKey("users.id"), nullable=False), sa.Column("published_by", sa.String(40), nullable=True),
        sa.Column("at", sa.BigInteger, nullable=False),
        sa.UniqueConstraint("screen", "platform", "version", name="uq_ui_layouts_version"))
    op.create_index("ix_ui_layouts_screen", "ui_layouts", ["screen", "platform", "status"])


def downgrade() -> None:
    op.drop_index("ix_ui_layouts_screen", table_name="ui_layouts"); op.drop_table("ui_layouts")
