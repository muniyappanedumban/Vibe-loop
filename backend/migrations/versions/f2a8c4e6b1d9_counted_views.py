"""Counted views: two new tables, two new columns on post_views. Made from app/models_views.py and app/models_signals.py.

Revision ID: f2a8c4e6b1d9
Revises: e7b9d1f3a5c6
"""
from alembic import op
import sqlalchemy as sa

revision = "f2a8c4e6b1d9"
down_revision = "e7b9d1f3a5c6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("post_views", sa.Column("ok_ms", sa.BigInteger(), nullable=False, server_default="0"))
    op.add_column("post_views", sa.Column("qual", sa.String(length=3), nullable=True))
    op.create_index("ix_post_views_day_post", "post_views", ["day", "post_id"], unique=False)
    op.create_table("view_marks",
    sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column("kind", sa.String(length=5), nullable=False),
    sa.Column("author_id", sa.String(length=40), nullable=False),
    sa.Column("item_id", sa.String(length=40), nullable=False),
    sa.Column("viewer", sa.String(length=32), nullable=False),
    sa.Column("day", sa.String(length=10), nullable=False),
    sa.Column("state", sa.String(length=5), nullable=False),
    sa.Column("reason", sa.String(length=16), nullable=False),
    sa.Column("ms", sa.BigInteger(), nullable=False),
    sa.Column("net", sa.String(length=16), nullable=False),
    sa.Column("dev", sa.String(length=16), nullable=False),
    sa.Column("fresh", sa.Integer(), nullable=False),
    sa.Column("link", sa.Integer(), nullable=False),
    sa.Column("last_at", sa.BigInteger(), nullable=False),
    sa.PrimaryKeyConstraint("id"),
    sa.UniqueConstraint("item_id", "viewer", "day", name="uq_view_marks_once")
    )
    op.create_index("ix_view_marks_day", "view_marks", ["day", "kind", "item_id"], unique=False)
    op.create_index("ix_view_marks_author", "view_marks", ["author_id", "day"], unique=False)
    op.create_table("view_days",
    sa.Column("item_id", sa.String(length=40), nullable=False),
    sa.Column("day", sa.String(length=10), nullable=False),
    sa.Column("kind", sa.String(length=5), nullable=False),
    sa.Column("author_id", sa.String(length=40), nullable=False),
    sa.Column("seen", sa.Integer(), nullable=False),
    sa.Column("ok", sa.Integer(), nullable=False),
    sa.Column("ok_ms", sa.BigInteger(), nullable=False),
    sa.Column("held", sa.Integer(), nullable=False),
    sa.Column("held_ms", sa.BigInteger(), nullable=False),
    sa.Column("out", sa.JSON(), nullable=False),
    sa.Column("length_sec", sa.Integer(), nullable=True),
    sa.Column("state", sa.String(length=6), nullable=False),
    sa.Column("why", sa.JSON(), nullable=False),
    sa.Column("rules", sa.Integer(), nullable=False),
    sa.Column("rev", sa.Integer(), nullable=False),
    sa.Column("by", sa.String(length=60), nullable=False),
    sa.Column("note", sa.String(length=300), nullable=False),
    sa.Column("at", sa.BigInteger(), nullable=False),
    sa.Column("changed_at", sa.BigInteger(), nullable=False),
    sa.PrimaryKeyConstraint("item_id", "day")
    )
    op.create_index("ix_view_days_author", "view_days", ["author_id", "day"], unique=False)
    op.create_index("ix_view_days_state", "view_days", ["state", "day"], unique=False)
    op.create_index(op.f("ix_view_days_changed_at"), "view_days", ["changed_at"], unique=False)


def downgrade() -> None:
    op.drop_table("view_days")
    op.drop_table("view_marks")
    op.drop_index("ix_post_views_day_post", table_name="post_views")
    op.drop_column("post_views", "qual")
    op.drop_column("post_views", "ok_ms")
