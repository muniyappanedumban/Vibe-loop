"""An upgrade on a busy server: no migration keeps another one's locks, one that can't get a table gives up, and running it again goes on where it stopped."""
import os, subprocess, sys
import psycopg
from sqlalchemy.engine import make_url

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def _alembic(url, *args): return subprocess.run([sys.executable, "-m", "alembic", *args], cwd=HERE, env={**os.environ, "DATABASE_URL": url}, capture_output=True, text=True, timeout=600)


def test_a_stopped_upgrade_is_run_again():
    base = make_url(os.environ["DATABASE_URL"]); name = f"{base.database}_again"
    to = lambda d: base.set(drivername="postgresql", database=d).render_as_string(hide_password=False)  # noqa: E731
    with psycopg.connect(to("postgres"), autocommit=True) as c: c.execute(f'drop database if exists "{name}" with (force)'); c.execute(f'create database "{name}"')
    url = base.set(database=name).render_as_string(hide_password=False)
    try:
        up = lambda to_: _alembic(url, "upgrade", to_)  # noqa: E731
        def good(to_): r = up(to_); assert r.returncode == 0, r.stderr[-2000:]
        good("d5e7a9c1b3f4")
        with psycopg.connect(to(name), autocommit=True) as see, psycopg.connect(to(name)) as busy:
            # cut off after the first commit of a migration in two parts: what it made is there, its number isn't
            see.execute("alter table convs add column last_at bigint"); good("f7a9c1e3d5b6")
            see.execute("update alembic_version set version_num = 'e6f8b0d2c4a5' where version_num = 'f7a9c1e3d5b6'"); good("a9b1c3d5e7f8")
            busy.execute("select 1 from users limit 1")      # somebody's open request: it has read users, so ALTER TABLE users can't have the table
            r = up("b7c9e1f3a5d2"); assert r.returncode != 0 and "lock timeout" in r.stderr, r.stderr[-2000:]
            assert see.execute("select version_num from alembic_version").fetchall() == [("a1c3e5f7b9d2",)]      # the one before it is finished and has let go of users
            busy.rollback()
            see.execute("alter table users add column email_enc text, add column email_bidx varchar(64)"); good("b3d5f7a9c1e2")
            see.execute("alter table users add column short_id varchar(5)"); good("head")
            assert see.execute("select count(*) from pg_index where not indisvalid").fetchone()[0] == 0
    finally:
        with psycopg.connect(to("postgres"), autocommit=True) as c: c.execute(f'drop database if exists "{name}" with (force)')
