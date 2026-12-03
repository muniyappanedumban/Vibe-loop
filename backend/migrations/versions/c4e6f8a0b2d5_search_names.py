"""Search: search_names (how names in Indian scripts sound) and indexes for short searches, verified people, Loops and Hoods. Nothing that exists
changes. The indexes are built CONCURRENTLY outside the transaction; one left half-built is dropped and built again, so this is safe to run again.
The table is filled after the deploy by app.indic_search.fill().

Revision ID: c4e6f8a0b2d5
Revises: a1c3e5d7f9b2 (ID from vibeloop1. Goes after b2d4f6a8c0e3, the kv indexes, once that one is in the base)
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = 'c4e6f8a0b2d5'
down_revision: Union[str, Sequence[str], None] = 'a1c3e5d7f9b2'
branch_labels = None
depends_on = None

INDEXES = [
    ("ix_users_handle_start", "users (lower(handle) text_pattern_ops)"), ("ix_users_name_start", "users (lower(name) text_pattern_ops)"),      # one or two letters typed
    ("ix_users_handle_verified_trgm", "users USING gin (lower(handle) gin_trgm_ops) WHERE verified"), ("ix_users_name_verified_trgm", "users USING gin (lower(name) gin_trgm_ops) WHERE verified"),
    ("ix_loops_title_trgm", "loops USING gin (lower(title) gin_trgm_ops)"), ("ix_towns_about_trgm", "towns USING gin (lower(about) gin_trgm_ops)"),
    ("ix_notices_campaign", "notices ((params ->> 'campaign'), read) WHERE kind = 'campaign'"),      # who has opened a notification campaign
]


def upgrade() -> None:
    if not sa.inspect(op.get_bind()).has_table("search_names"):      # the indexes below commit on their own: a second run finds the table
        op.create_table("search_names", sa.Column("word", sa.String(40), nullable=False),
                        sa.Column("user_id", sa.String(40), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False), sa.PrimaryKeyConstraint("word", "user_id"))
        op.create_index("ix_search_names_user_id", "search_names", ["user_id"])
    if op.get_bind().dialect.name != "postgresql": return
    with op.get_context().autocommit_block():
        trgm = op.get_bind().exec_driver_sql("SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm'").first()
        for name, what in INDEXES:
            if "gin_trgm_ops" in what and not trgm: continue
            bad = op.get_bind().exec_driver_sql("SELECT 1 FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid WHERE c.relname = %s AND NOT i.indisvalid", (name,)).first()
            if bad: op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
            op.execute(f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {name} ON {what}")


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        with op.get_context().autocommit_block():
            for name, _ in reversed(INDEXES): op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
    op.drop_table("search_names")
