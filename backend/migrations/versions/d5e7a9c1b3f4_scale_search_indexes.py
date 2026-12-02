"""Scale (R104, vibeloop2; approved by vibeloop1): search + feed indexes for 1M–10M. Indexes only, built CONCURRENTLY outside the
transaction (no table lock), IF NOT EXISTS; Postgres only (SQLite test databases skip it). An INVALID index from a cut-off build is
dropped and built again. Downgrade drops these names even where create_all (models mirror them) made them: accepted.

Revision ID: d5e7a9c1b3f4
Revises: c9a4e2b6d8f1
"""
from typing import Sequence, Union
from alembic import op

revision: str = 'd5e7a9c1b3f4'
down_revision: Union[str, Sequence[str], None] = 'c9a4e2b6d8f1'
branch_labels = None
depends_on = None

INDEXES = [
    ("ix_users_handle_trgm", "users USING gin (lower(handle) gin_trgm_ops)"),        # people search, @mention suggestions
    ("ix_users_name_trgm", "users USING gin (lower(name) gin_trgm_ops)"),
    ("ix_posts_text_trgm", "posts USING gin (lower(text) gin_trgm_ops)"),            # caption search (LIKE and word_similarity)
    ("ix_towns_name_trgm", "towns USING gin (lower(name) gin_trgm_ops)"),            # Hood search
    ("ix_post_views_viewer_last", "post_views (viewer_id, last_at)"),           # ranking: what this person has seen lately
]


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql": return
    op.execute("DO $$ BEGIN CREATE EXTENSION IF NOT EXISTS pg_trgm; EXCEPTION WHEN OTHERS THEN RAISE NOTICE 'pg_trgm not installed: %', SQLERRM; END $$;")
    with op.get_context().autocommit_block():
        for name, what in INDEXES:
            if "gin_trgm_ops" in what and not op.get_bind().exec_driver_sql("SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm'").first(): continue
            bad = op.get_bind().exec_driver_sql("SELECT 1 FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid WHERE c.relname = %s AND NOT i.indisvalid", (name,)).first()
            if bad: op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")   # a build cut off midway leaves an INVALID index: built again, never kept (vibeloop5)
            op.execute(f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {name} ON {what}")


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql": return
    with op.get_context().autocommit_block():
        for name, _ in reversed(INDEXES): op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
