"""Owner 22 Dec: the people count of the website (landingCounter, OFF). Whole thousands, nothing below 1,000, and only accounts that are still there."""
from sqlalchemy import func, select
from app import models as M
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from app.leaving import gone_ids


def test_the_count_is_closed_while_off(client, monkeypatch):
    monkeypatch.setitem(BASE["features"], "landingCounter", False); cache.clear()
    assert client.get("/public/member-count").status_code == 404
    cache.clear()


def test_whole_thousands_nothing_below_a_thousand_and_no_account_that_is_gone(client, monkeypatch):
    monkeypatch.setitem(BASE["features"], "landingCounter", True); cache.clear()
    with SessionLocal() as db:
        here = db.scalar(select(func.count()).select_from(M.User).where(M.User.id.not_in(gone_ids())))
    assert here < 1000 and client.get("/public/member-count").json() == {"members": None}
    need = 2000 - here
    with SessionLocal() as db:
        db.add_all([M.User(id=f"usr_cnt{i}", handle=f"cnt{i}", email=f"cnt{i}@example.in", name="Count", password_hash="x", suspended=i < 300) for i in range(need + 300)]); db.commit()
    try:
        cache.clear(); assert client.get("/public/member-count").json() == {"members": 2000}
        with SessionLocal() as db:
            u = db.get(M.User, f"usr_cnt{need + 299}"); u.settings = {**(u.settings or {}), "deletedAt": 1}; db.commit()      # one more leaves: 1,999 are there
        cache.clear(); assert client.get("/public/member-count").json() == {"members": 1000}
    finally:
        with SessionLocal() as db:
            for u in db.scalars(select(M.User).where(M.User.id.like("usr_cnt%"))): db.delete(u)
            db.commit()
        cache.clear()
