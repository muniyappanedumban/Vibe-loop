"""Scale /search/all (vibeloop6): trigram GIN indexes on every lower(col) that search_all.py matches with LIKE '%q%', built CONCURRENTLY
(an index cut off half-way is dropped and built again, so this is safe to run again). Skipped quietly where pg_trgm can't be installed.

Revision ID: b8d0f2a4c6e9
Revises: c7e9a1b3d5f7
"""
from typing import Sequence, Union
from alembic import op

revision: str = "b8d0f2a4c6e9"
down_revision: Union[str, Sequence[str], None] = "c7e9a1b3d5f7"
branch_labels = None
depends_on = None

INDEXES = [      # the same list as SEARCH_ALL_TRGM in models.py
    ("ix_sparks_text_trgm", "sparks", "lower(text)"), ("ix_convs_title_trgm", "convs", "lower(title)"),
    ("ix_live_events_title_trgm", "live_events", "lower(title)"),
    ("ix_job_posts_title_trgm", "job_posts", "lower(title)"), ("ix_job_posts_place_trgm", "job_posts", "lower(place)"),
    ("ix_ads_title_trgm", "ads", "lower(title)"), ("ix_ads_body_trgm", "ads", "lower(body)"),
    ("ix_advertisers_name_trgm", "advertisers", "lower(business_name)"), ("ix_advertisers_category_trgm", "advertisers", "lower(category)"),
    ("ix_store_products_title_trgm", "store_products", "lower(title)"), ("ix_store_products_desc_trgm", "store_products", "lower(\"desc\")"),
    ("ix_loop_posts_title_trgm", "loop_posts", "lower(title)"), ("ix_loop_posts_about_trgm", "loop_posts", "lower(about)"),
    ("ix_marketplace_briefs_title_trgm", "marketplace_briefs", "lower(title)"), ("ix_marketplace_briefs_body_trgm", "marketplace_briefs", "lower(body)"),
]

POSTS_AT = [("ix_posts_flick_at", "(posts.media_kind = 'video' OR posts.kind = 'motion')"), ("ix_posts_audio_at", "(posts.kind = 'audio' OR posts.media_kind = 'audio')")]      # models.IS_FLICK, IS_AUDIO


def _build(name: str, rest: str) -> None:
    bad = op.get_bind().exec_driver_sql("SELECT 1 FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid WHERE c.relname = %s AND NOT i.indisvalid", (name,)).first()
    if bad: op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
    op.execute(f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {name} ON {rest}")


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql": return
    op.execute("DO $$ BEGIN CREATE EXTENSION IF NOT EXISTS pg_trgm; EXCEPTION WHEN OTHERS THEN RAISE NOTICE 'pg_trgm not installed: %', SQLERRM; END $$;")
    with op.get_context().autocommit_block():
        for name, where in POSTS_AT: _build(name, f"posts (at) WHERE {where}")
        if not op.get_bind().exec_driver_sql("SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm'").first(): return
        for name, table, expr in INDEXES: _build(name, f"{table} USING gin ({expr} gin_trgm_ops)")


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql": return
    with op.get_context().autocommit_block():
        for name in [n for n, *_ in INDEXES + POSTS_AT]: op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
