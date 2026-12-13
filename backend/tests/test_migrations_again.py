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


RELEASED = "b7d9f1a3c5e8"      # where the app that people have (android-prod-2026120202) leaves the database

def test_the_released_database_is_upgraded_and_nothing_is_lost():
    """Every table filled as the released version has it (thousands of people, posts, chats and messages), then upgraded to the newest. Upgrading again changes nothing."""
    from sqlalchemy import create_engine
    from tests.fill_db import everything, fill
    base = make_url(os.environ["DATABASE_URL"]); name = f"{base.database}_rel"
    admin = base.set(drivername="postgresql", database="postgres").render_as_string(hide_password=False); url = base.set(database=name).render_as_string(hide_password=False)
    with psycopg.connect(admin, autocommit=True) as c: c.execute(f'drop database if exists "{name}" with (force)'); c.execute(f'create database "{name}"')
    eng = create_engine(url)
    def up(to): r = _alembic(url, "upgrade", to); assert r.returncode == 0, r.stderr[-3000:]
    try:
        up(RELEASED); made = fill(eng)
        with eng.begin() as c: c.exec_driver_sql("update convs set members = json_build_array(md5(id), 'both', 'all')")      # fill() leaves them empty
        cols, before = everything(eng)
        assert made["users"] > 5000 and made["chat_messages"] > 10000 and all(made.values()), [t for t, n in made.items() if not n]
        with eng.connect() as c: paid = c.exec_driver_sql("select id, round(amount * 100) from payouts order by id").all()
        up("head"); _, after = everything(eng, cols)
        # payouts.amount (rupees) became payouts.amount_paise (b4d6f8a0c2e4): the same money, x100 rounded half up, nothing else
        amount = after.pop("payouts.amount"); assert amount == "gone"; before.pop("payouts.amount")
        with eng.connect() as c: assert c.exec_driver_sql("select id, amount_paise from payouts order by id").all() == [(i, int(p)) for i, p in paid]
        # tags of posts and the newest message of a chat are copied into new places; nothing that was there changes
        lost = {k: (v, after[k]) for k, v in before.items() if after[k] != v}; assert not lost, dict(list(lost.items())[:20])
        with eng.connect() as c:
            one = lambda q: c.exec_driver_sql(q).scalar()      # noqa: E731
            assert one("select count(*) from post_tags") == 2 * made["posts"]      # '#Salem' and 'food'; '@friend' is a person
            assert one("select count(*) from convs where last_at is null") == 0
            assert one("select count(*) from pg_index where not indisvalid") == 0
        # R164: the released chats' member lists are copied into conv_members, each chat exactly, and the lists themselves stay as they were
        r = subprocess.run([sys.executable, "-m", "app.conv_members_backfill"], cwd=HERE, env={**os.environ, "DATABASE_URL": url}, capture_output=True, text=True, timeout=600)
        assert r.returncode == 0 and "'finished': True" in r.stdout, r.stdout[-500:] + r.stderr[-2000:]
        with eng.connect() as c:
            want = {(i, m) for i, ms in c.exec_driver_sql("select id, members from convs") for m in ms or []}
            assert want and {tuple(x) for x in c.exec_driver_sql("select conv_id, user_id from conv_members")} == want
        eng.dispose(); cols, first = everything(eng); up("head"); assert everything(eng) == (cols, first)
    finally:
        eng.dispose()
        with psycopg.connect(admin, autocommit=True) as c: c.execute(f'drop database if exists "{name}" with (force)')
