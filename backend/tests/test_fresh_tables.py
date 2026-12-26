"""Every test starts with the same demo database. Since 26 Dec the tables are emptied between two tests instead of being made anew (conftest._fresh_tables): nothing of an
earlier test may be left, and a table that a test changed is made anew."""
from sqlalchemy import text
from app import models as M
from app.db import SessionLocal, engine
from app.models_signals import PostView
from tests import conftest as C


def _view(db):
    v = PostView(post_id="p1", viewer_id="usr_riya", day="2026-12-01"); db.add(v); db.commit(); return v.id


def test_nothing_of_an_earlier_test_is_left(client, monkeypatch):
    ask = lambda q: _one(q)      # noqa: E731
    monkeypatch.setattr(C, "_MADE", {"shape": None}); C._reset_db(); made = C._MADE["shape"]; assert made
    with SessionLocal() as db:
        people = db.query(M.User).count(); first = _view(db); assert _view_again(db) == first + 1
        db.add(M.User(id="left_over", handle="@left_over", name="L", email="left@over.test", password_hash="x")); db.get(M.User, "u1").name = "Somebody else"; db.commit()
    table = ask("SELECT 'users'::regclass::oid")
    C._reset_db()
    assert ask("SELECT 'users'::regclass::oid") == table and C._MADE["shape"] == made      # the same table, only emptied and filled again
    with SessionLocal() as db:
        assert db.query(M.User).count() == people and not db.get(M.User, "left_over") and db.get(M.User, "u1").name == "Aanya Rao" and _view(db) == first
    with engine.begin() as c: c.execute(text("ALTER TABLE users ADD COLUMN left_over INTEGER"))
    C._reset_db()
    assert ask("SELECT count(*) FROM information_schema.columns WHERE table_name = 'users' AND column_name = 'left_over'") == 0 and ask("SELECT 'users'::regclass::oid") != table


def _view_again(db):
    v = PostView(post_id="p2", viewer_id="usr_riya", day="2026-12-01"); db.add(v); db.commit(); return v.id

def _one(q):
    with engine.connect() as c: return c.execute(text(q)).scalar()
