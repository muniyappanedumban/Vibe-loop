"""scale (vl9 13 Dec): search's trigram indexes, tried again at this deploy. The earlier migrations (b2d6f0a4c8e1, c4e6f8a0b2d5,
d5e7a9c1b3f4, f7a9c1e3d5b6) skip them with a NOTICE where the role could not install pg_trgm; once an admin has installed it
(CREATE EXTENSION pg_trgm, as a superuser) this builds every missing one. Without pg_trgm it does nothing and never fails: search
falls back to substring scans. Indexes are built CONCURRENTLY (no write lock); an INVALID one left by a cut-off build is rebuilt.
Downgrade leaves them: they belong to the migrations that first made them.

Revision ID: d3a5c7e9b1f4
Revises: d1f3a5c7e9b2
"""
from typing import Sequence, Union
from alembic import op

revision: str = "d3a5c7e9b1f4"
down_revision: Union[str, Sequence[str], None] = "d1f3a5c7e9b2"
branch_labels = None
depends_on = None

INDEXES = [
    ("ix_users_handle_trgm", "users USING gin (lower(handle) gin_trgm_ops)"),
    ("ix_users_name_trgm", "users USING gin (lower(name) gin_trgm_ops)"),
    ("ix_users_handle_verified_trgm", "users USING gin (lower(handle) gin_trgm_ops) WHERE verified"),
    ("ix_users_name_verified_trgm", "users USING gin (lower(name) gin_trgm_ops) WHERE verified"),
    ("ix_posts_text_trgm", "posts USING gin (lower(text) gin_trgm_ops)"),
    ("ix_towns_name_trgm", "towns USING gin (lower(name) gin_trgm_ops)"),
    ("ix_towns_about_trgm", "towns USING gin (lower(about) gin_trgm_ops)"),
    ("ix_loops_title_trgm", "loops USING gin (lower(title) gin_trgm_ops)"),
    ("ix_post_tags_tag_trgm", "post_tags USING gin (tag gin_trgm_ops)"),
]


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql": return
    op.execute("DO $$ BEGIN CREATE EXTENSION IF NOT EXISTS pg_trgm; EXCEPTION WHEN OTHERS THEN RAISE NOTICE 'pg_trgm not installed: %', SQLERRM; END $$;")
    if not op.get_bind().exec_driver_sql("SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm'").first(): return
    with op.get_context().autocommit_block():
        for name, what in INDEXES:
            bad = op.get_bind().exec_driver_sql("SELECT 1 FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid WHERE c.relname = %s AND NOT i.indisvalid", (name,)).first()
            if bad: op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
            op.execute(f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {name} ON {what}")


def downgrade() -> None:
    pass
