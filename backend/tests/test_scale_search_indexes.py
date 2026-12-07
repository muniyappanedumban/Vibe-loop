"""R104 (vibeloop2, migration d5e7a9c1b3f4): people / @mention / caption / tag searches and ranking's "seen lately" have indexes the planner
uses (EXPLAIN with sequential scans discouraged). Postgres only; the trigram ones only where pg_trgm is installed (the app falls back to substring)."""
import pytest
from sqlalchemy import text
from app.db import engine

pytestmark = pytest.mark.skipif(engine.dialect.name != "postgresql", reason="EXPLAIN plans are Postgres-specific")


def _plan(c, sql):
    c.execute(text("SET LOCAL enable_seqscan = off"))
    return "\n".join(r[0] for r in c.execute(text("EXPLAIN " + sql)))


def test_plain_indexes(client):
    with engine.connect() as c:
        assert "ix_post_views_viewer_last" in _plan(c, "SELECT post_id FROM post_views WHERE viewer_id = 'u1' AND last_at >= 0 ORDER BY last_at DESC LIMIT 5000")


def test_trigram_indexes(client):
    with engine.connect() as c:
        if not c.execute(text("SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm'")).first(): pytest.skip("pg_trgm not installed here")
        names = {r[0] for r in c.execute(text("SELECT indexname FROM pg_indexes WHERE indexname LIKE '%_trgm'"))}
        assert {"ix_users_handle_trgm", "ix_users_name_trgm", "ix_posts_text_trgm", "ix_towns_name_trgm"} <= names, names
        assert "ix_users_handle_trgm" in _plan(c, "SELECT id FROM users WHERE lower(handle) LIKE '%riya%' LIMIT 20")      # people / @mention
        assert "ix_posts_text_trgm" in _plan(c, "SELECT id FROM posts WHERE lower(text) LIKE '%diwali%' LIMIT 20")          # captions


def test_short_searches_verified_people_loops_and_hoods_read_an_index(client):
    with engine.connect() as c:
        if not c.execute(text("SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm'")).first(): pytest.skip("pg_trgm not installed here")
        # the other name indexes are gone for the length of this transaction: on a nearly empty table the planner may take any of them
        both = ("ix_users_name_trgm", "ix_users_name_start", "ix_users_name_verified_trgm")
        for name, q in (("ix_users_name_start", "SELECT id FROM users WHERE lower(name) LIKE 'r%' LIMIT 60"), ("ix_users_name_verified_trgm", "SELECT id FROM users WHERE lower(name) LIKE 'priy%' AND verified = true LIMIT 60"),
                        ("ix_loops_title_trgm", "SELECT id FROM loops WHERE lower(title) % 'diwali'"), ("ix_towns_about_trgm", "SELECT id FROM towns WHERE lower(about) LIKE '%lake%'")):
            c.rollback()
            if name in both:
                for other in both:
                    if other != name: c.execute(text(f"DROP INDEX {other}"))
            assert name in _plan(c, q), q
        c.rollback()
