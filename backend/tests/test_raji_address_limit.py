"""RAJI's questions an hour (17 Dec): 60 for a person, 6,000 for an address from accounts older than a day, 600 from fresh ones together."""
import pytest
from app import models as M, ratelimit as RL
from app.db import SessionLocal

URL = "/assistant/conversations"

@pytest.fixture
def fresh(monkeypatch):
    monkeypatch.setattr(RL, "limiter", type(RL.limiter)()); monkeypatch.setattr(RL, "_reached", {}); monkeypatch.setattr(RL, "_reached_at", [0.0])

def hit(uid, old, ip="1.2.3.4"):
    from types import SimpleNamespace as NS
    with SessionLocal() as db: RL.enforce_write("assistant", uid, ip, db, NS(id=uid, created_at=M.now_ms() - (2 if old else 0) * 86_400_000))

def refused(f):
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as e: f()
    return e.value.status_code == 429

def test_the_numbers_and_that_they_are_the_admins(client):
    from app.user_app import BY_PATH
    assert RL.WRITE_LIMITS["assistant"] == (60, 6000, 3600) and RL.NEW_PER_IP["assistant"] == 600
    assert BY_PATH["limits.rate.assistant.perIpNew"]["default"] == 600 and {"limits.rate.assistant.perUser", "limits.rate.assistant.perIp"} <= set(BY_PATH)

def test_one_person_still_has_sixty(client, fresh):
    for _ in range(60): hit("p1", True)
    assert refused(lambda: hit("p1", True)); hit("p2", True)      # somebody else behind the same address isn't stopped

def test_fresh_accounts_share_a_small_number_and_older_ones_go_on(client, fresh, monkeypatch):
    monkeypatch.setitem(RL.NEW_PER_IP, "assistant", 20); monkeypatch.setitem(RL.WRITE_LIMITS, "assistant", (60, 50, 3600))
    from app import user_app; real = user_app.setting
    monkeypatch.setattr(user_app, "setting", lambda db, k, u=None: None if k.startswith("limits.rate.assistant") else real(db, k, u))
    for i in range(20): hit(f"n{i}", False)
    assert refused(lambda: hit("n99", False)); hit("old1", True); hit("n99", False, "5.6.7.8")
    for i in range(29): hit(f"o{i}", True)
    assert refused(lambda: hit("o99", True))
    with SessionLocal() as db:
        got = RL.reached(db, "assistant"); assert got[0]["times"] == 2
        rows = db.query(M.KV).filter(M.KV.ns == RL.REACHED_NS).all(); assert all("1.2.3.4" not in r.key + str(r.value) for r in rows) and all("o99" not in r.key + str(r.value) for r in rows)

def test_staff_see_the_count_and_others_do_not(client, admin, riya):
    assert client.get("/admin/raji/extra", headers=admin).json()["addressLimit"] == [] and client.get("/admin/raji/extra", headers=riya).status_code == 403

def test_the_emergency_stop_wins(client, riya, monkeypatch):
    from app import ai_stop
    from app.config_resolver import BASE
    for k in ("rji", "rjiChat"): monkeypatch.setitem(BASE["features"], k, True)
    ask = lambda: client.post("/rji/chat", headers=riya, json={"text": "Who made LoopVib?"}).status_code
    assert ask() == 200
    with SessionLocal() as db: db.merge(M.KV(ns="kill", key=ai_stop.KEY, value={"on": True})); db.commit()
    assert ask() == 503
