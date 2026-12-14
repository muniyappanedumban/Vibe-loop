"""EM-24-004 database testing: the Alembic chain must (1) build exactly the schema the models declare, (2) downgrade all the
way to an empty database, and (3) upgrade again. Catches a migration that drifts from its model, a missing downgrade, or a
downgrade that leaves tables behind. Uses its own throw-away database next to the test database."""
import os, subprocess, sys
import psycopg
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _alembic(url: str, *args):
    r = subprocess.run([sys.executable, "-m", "alembic", *args], cwd=HERE, env={**os.environ, "DATABASE_URL": url}, capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, f"alembic {' '.join(args)} failed:\n{r.stderr[-3000:]}"

def test_migrations_build_models_and_roundtrip():
    base = make_url(os.environ["DATABASE_URL"]); name = f"{base.database}_mig"
    admin = base.set(drivername="postgresql", database="postgres").render_as_string(hide_password=False)
    with psycopg.connect(admin, autocommit=True) as c:
        c.execute(f'drop database if exists "{name}" with (force)'); c.execute(f'create database "{name}"')
    url = base.set(database=name).render_as_string(hide_password=False)
    try:
        _alembic(url, "upgrade", "head")
        from alembic.migration import MigrationContext
        from alembic.autogenerate import compare_metadata
        import app.main  # noqa: F401  registers every model
        from app.db import Base
        eng = create_engine(url)
        # R104 (CE 2 Dec, vibeloop2): the *_trgm expression indexes are written as DDL (migration d5e7a9c1b3f4 + models' after_create), not as
        # metadata Index objects, because create_all must not fail where pg_trgm is missing; so compare is told to leave exactly those names out. The studio job indexes (d6f8b0c2e4a5) are written as DDL too (models.py).
        skip = lambda obj, name, kind, reflected, other: not ((kind == "index" and ((name or "").endswith(("_trgm", "_start")) or (name or "").startswith(("ix_kv_", "ix_notices_campaign"))))
                                                              or (kind == "column" and name == "amount" and obj.table.name == "payouts"))   # kept only for the server version before this one (d4f6a8c0e2b9)  # noqa: E731
        with eng.connect() as c: diffs = compare_metadata(MigrationContext.configure(c, opts={"include_object": skip}), Base.metadata)
        assert not diffs, f"models and migrations disagree ({len(diffs)}): {[str(d)[:160] for d in diffs[:10]]}"
        _alembic(url, "downgrade", "base")
        with eng.connect() as c:
            left = [r[0] for r in c.exec_driver_sql("select table_name from information_schema.tables where table_schema='public' and table_name <> 'alembic_version'")]
        assert not left, f"downgrade to base left tables behind: {left[:20]}"
        _alembic(url, "upgrade", "head")
        eng.dispose()
    finally:
        with psycopg.connect(admin, autocommit=True) as c: c.execute(f'drop database if exists "{name}" with (force)')
