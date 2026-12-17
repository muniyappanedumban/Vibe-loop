"""R132 screen 62: a suspension of 7 or 30 days ends by itself; a longer one or a block that came after it doesn't."""
import pytest
from app import models as M, suspend_days as SD
from app.config_resolver import BASE
from app.db import SessionLocal
P = "/admin/safety/accounts/u1/action"


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "suspendDays", True); cache.clear()

def give(client, admin, **kw): return client.post(P, headers=admin, json={"action": "suspend", "reason": "Spam in comments", "days": 7, **kw})

def over():
    with SessionLocal() as db: r = db.get(M.KV, (SD.NS, "u1")); r.value = {**r.value, "until": M.now_ms() - 1}; db.commit()
    with SessionLocal() as db: return SD.lift_due(db)

def state():
    with SessionLocal() as db: u = db.get(M.User, "u1"); return u.suspended, "suspendedAt" in (u.settings or {}), db.get(M.KV, (SD.NS, "u1")) is not None

def test_off_and_wrong_choices(client, admin, monkeypatch):
    assert give(client, admin, days=0).status_code == 422 and give(client, admin, days=366).status_code == 422 and give(client, admin, action="block").status_code == 400
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], "suspendDays", False); cache.clear()
    assert give(client, admin).status_code == 403 and state() == (False, False, False)
    assert client.get("/admin/safety/rules", headers=admin).json()["suspendDays"] == []

def test_it_ends_by_itself(client, admin):
    r = give(client, admin); assert r.status_code == 200 and r.json()["until"] > M.now_ms() + 6 * SD.DAY, r.text
    with SessionLocal() as db: assert SD.lift_due(db) == 0
    assert state() == (True, True, True) and over() == 1 and state() == (False, False, False)
    with SessionLocal() as db: assert db.query(M.Notice).filter_by(user_id="u1", title="Your suspension is over").count() == 1

def test_a_block_after_it_stays(client, admin):
    assert give(client, admin).status_code == 200
    assert client.post(P, headers=admin, json={"action": "block", "reason": "Threats after that"}).status_code == 200
    assert over() == 0 and state() == (True, True, False)

def test_a_suspension_without_an_end_gets_none(client, admin):
    assert client.post(P, headers=admin, json={"action": "suspend", "reason": "Serious threats"}).status_code == 200
    assert give(client, admin).status_code == 409 and state() == (True, True, False)

def test_suspending_again_takes_the_end_away(client, admin):
    assert give(client, admin).status_code == 200
    r = client.post("/admin/users/suspend", headers=admin, json={"ids": ["u1"], "suspended": True, "reason": "Again and worse"}); assert r.json()["done"] == ["u1"], r.text
    assert state() == (True, True, False)
    with SessionLocal() as db: assert SD.lift_due(db) == 0
    assert client.post("/admin/users/suspend", headers=admin, json={"ids": ["u1"], "suspended": True, "reason": "Once more"}).json()["done"] == []

def test_who_was_away_stays_away(client, admin):
    from app.routes_deactivate import KEY, is_deactivated
    with SessionLocal() as db: u = db.get(M.User, "u1"); u.suspended = True; u.settings = {**(u.settings or {}), KEY: M.now_ms()}; db.commit()
    assert give(client, admin).status_code == 200 and over() == 1
    with SessionLocal() as db: u = db.get(M.User, "u1"); assert is_deactivated(u) and "suspendedAt" not in u.settings

def test_bulk_suspension_reaches_who_deactivated(client, admin):
    from app.routes_deactivate import KEY, is_deactivated
    with SessionLocal() as db: u = db.get(M.User, "u1"); u.suspended = True; u.settings = {**(u.settings or {}), KEY: M.now_ms()}; db.commit()
    r = client.post("/admin/users/suspend", headers=admin, json={"ids": ["u1"], "suspended": True, "reason": "Spam before leaving"}); assert r.json()["done"] == ["u1"], r.text
    with SessionLocal() as db: u = db.get(M.User, "u1"); assert u.suspended and not is_deactivated(u) and "suspendedAt" in u.settings


def test_the_away_key_is_the_deactivation_key():
    from app import routes_deactivate, suspend_days
    assert suspend_days.AWAY == routes_deactivate.KEY
