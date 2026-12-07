"""R71: a group's admins hear about a rush of new accounts, once."""
from types import SimpleNamespace as U
import pytest
from app import join_alerts as J, models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_r44_public_groups import a_group, fresh  # noqa: F401

DAY = 86_400_000

def _live(monkeypatch):
    """join_alerts reads the resolved config, which is cached: no cache, so a switch set here is seen."""
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()

def test_a_rush_is_many_and_mostly_new():
    now = 10 ** 9; c = lambda n, new, ago=0: [[now - ago, new, str(i)] for i in range(n)]   # noqa: E731
    assert J.burst(c(10, 1), now) and not J.burst(c(9, 1), now) and not J.burst(c(10, 0), now)
    assert not J.burst(c(5, 1) + c(5, 0), now) and not J.burst(c(10, 1, J.WITHIN), now)


def test_admins_are_told_once_and_only_with_the_switch_on(client, riya, monkeypatch):
    cid = a_group(client, riya); me = client.get("/me", headers=riya).json()["id"]
    def come(*ids, age=0):
        with SessionLocal() as db:
            for i in ids: J.came(db, db.get(M.Conv, cid), U(id=i, created_at=M.now_ms() - age))
            db.commit(); return db.query(M.Notice).filter(M.Notice.title.like("Many new accounts%")).all()
    assert come(*map(str, range(12))) == []
    _live(monkeypatch); monkeypatch.setitem(BASE["features"], "joinAlerts", True)
    assert come(*["same"] * 12) == [] and come(*[f"old{i}" for i in range(12)], age=30 * DAY) == []
    n = come(*[f"new{i}" for i in range(20)]); assert [(x.user_id, x.route, x.params) for x in n] == [(me, "GroupInfo", {"id": cid})]
    assert len(come(*[f"more{i}" for i in range(20)])) == 1


def test_joining_by_oneself_counts(client, riya, monkeypatch):
    _live(monkeypatch)
    for k in ("publicGroups", "joinAlerts"): monkeypatch.setitem(BASE["features"], k, True)
    cid = a_group(client, riya); client.put(f"/conv/{cid}/visibility", headers=riya, json={"visibility": "public", "category": "sports"})
    assert client.post(f"/groups/{cid}/join", headers=login(client, "u5@demo.vibeloop.app")).status_code == 200
    with SessionLocal() as db: assert len(db.get(M.KV, (J.NS, cid)).value["t"]) == 1


def test_a_locked_groups_name_stays_hidden(client, riya, monkeypatch):
    _live(monkeypatch); monkeypatch.setitem(BASE["features"], "joinAlerts", True); cid = a_group(client, riya, "Secret circle"); me = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db:
        c = db.get(M.Conv, cid); c.state = {**(c.state or {}), me: {**(c.state or {}).get(me, {}), "locked": True}}; db.flush()
        for i in range(12): J.came(db, c, U(id=f"n{i}", created_at=M.now_ms()))
        db.flush(); n = db.query(M.Notice).filter(M.Notice.title.like("Many new accounts%")).one(); assert "Secret" not in n.title + n.body and n.route is None and not n.params; db.rollback()
