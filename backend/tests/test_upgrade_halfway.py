"""An upgrade that stops halfway can be started again. A migration with an autocommit_block has already saved its first part when it's cut off, but
its number isn't written yet: the next try meets its own columns and tables. Every such migration is put in that state here (own database)."""
import os, pathlib, re
import psycopg
from sqlalchemy.engine import make_url
from tests.test_migrations_roundtrip import _alembic

VERSIONS = pathlib.Path(__file__).resolve().parents[1] / "migrations/versions"


def halfway():
    out = {}
    for f in VERSIONS.glob("*.py"):
        s = f.read_text()
        if "autocommit_block" not in s.split("def downgrade")[0].split("def upgrade")[-1]: continue
        out[re.search(r"^revision[^=]*= *['\"](\w+)", s, re.M)[1]] = re.search(r"^down_revision[^=]*= *['\"](\w+)", s, re.M)[1]
    return out


def test_an_upgrade_cut_off_after_its_first_part_goes_on():
    revs = halfway(); assert len(revs) >= 6
    base = make_url(os.environ["DATABASE_URL"]); name = f"{base.database}_half"
    admin = base.set(drivername="postgresql", database="postgres").render_as_string(hide_password=False)
    u = base.set(database=name); url = u.render_as_string(hide_password=False); plain = u.set(drivername="postgresql").render_as_string(hide_password=False)
    with psycopg.connect(admin, autocommit=True) as c: c.execute(f'drop database if exists "{name}" with (force)'); c.execute(f'create database "{name}"')
    try:
        for rev, before in revs.items():
            with psycopg.connect(admin, autocommit=True) as c: c.execute(f'drop database "{name}" with (force)'); c.execute(f'create database "{name}"')
            _alembic(url, "upgrade", rev)
            with psycopg.connect(plain, autocommit=True) as c: assert c.execute("update alembic_version set version_num = %s where version_num = %s", (before, rev)).rowcount == 1, rev
            _alembic(url, "upgrade", rev)
        _alembic(url, "upgrade", "head")
    finally:
        with psycopg.connect(admin, autocommit=True) as c: c.execute(f'drop database if exists "{name}" with (force)')
