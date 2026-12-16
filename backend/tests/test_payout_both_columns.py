"""The server version before this one reads and writes payouts.amount: it must work on the upgraded database, also on one that had lost the column (staging)."""
import os
import psycopg
from sqlalchemy.engine import make_url
from tests.test_migrations_again import _alembic


def test_old_and_new_server_both_work_on_the_upgraded_database():
    base = make_url(os.environ["DATABASE_URL"]); name = f"{base.database}_pay"
    to = lambda d: base.set(drivername="postgresql", database=d).render_as_string(hide_password=False)  # noqa: E731
    url = base.set(database=name).render_as_string(hide_password=False)
    def go(*a): r = _alembic(url, *a); assert r.returncode == 0, r.stderr[-2000:]
    with psycopg.connect(to("postgres"), autocommit=True) as c: c.execute(f'drop database if exists "{name}" with (force)'); c.execute(f'create database "{name}"')
    try:
        go("upgrade", "d3a5c7e9b1f4")
        with psycopg.connect(to(name), autocommit=True) as c:
            c.execute("set session_replication_role = replica")      # no person needed for the rows below
            c.execute("insert into payouts(id, creator_id, amount, status, token_id, at) values ('a', 'u', 10.255, 'paid', 't', 1)")
            c.execute("set session_replication_role = origin"); c.execute("alter table payouts drop constraint payouts_creator_id_fkey")
            row = lambda i: c.execute("select amount, amount_paise from payouts where id = %s", (i,)).fetchone()  # noqa: E731
            def both(n):
                c.execute("insert into payouts(id, creator_id, amount, status, token_id, at) values (%s, 'u', 0.29, 'paid', 't', 1)", (f"old{n}",)); assert row(f"old{n}") == (0.29, 29)      # the old server
                c.execute("insert into payouts(id, creator_id, amount_paise, status, token_id, at) values (%s, 'u', 50001, 'paid', 't', 1)", (f"new{n}",)); assert row(f"new{n}") == (500.01, 50001)
                c.execute("update payouts set amount = 7.5 where id = %s", (f"new{n}",)); assert row(f"new{n}") == (7.5, 750)
                c.execute("update payouts set amount_paise = 120 where id = %s", (f"old{n}",)); assert row(f"old{n}") == (1.2, 120)
                c.execute("update payouts set status = 'held' where id = 'a'")
            go("upgrade", "b4d6f8a0c2e4"); assert row("a") == (10.255, 1026); both(1)      # halfway through the upgrade, the old server still running
            go("upgrade", "head"); assert row("a") == (10.255, 1026); both(2)
            go("downgrade", "d4f6a8c0e2b9")      # staging never had the tables of release 23
            # staging: the column was dropped by the first version of b4d6f8a0c2e4, and nothing kept the two equal
            c.execute("drop trigger payouts_amount_both on payouts"); c.execute("drop function payouts_amount_both()"); c.execute("alter table payouts drop column amount")
            c.execute("update alembic_version set version_num = 'c2e4a6b8d0f1'")
            go("upgrade", "head"); assert row("a") == (10.26, 1026); both(3)
            go("downgrade", "d3a5c7e9b1f4"); assert c.execute("select amount from payouts where id = 'a'").fetchone() == (10.26,)
            go("upgrade", "head"); both(4)
    finally:
        with psycopg.connect(to("postgres"), autocommit=True) as c: c.execute(f'drop database if exists "{name}" with (force)')
