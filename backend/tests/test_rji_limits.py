"""RAJI prices for an area or one person, and limits beyond the day (rjiPricesLimits, OFF)."""
import pytest
from fastapi import HTTPException
from app import models as M, rji_limits as L, rji_plans as RP
from app.db import SessionLocal
from tests.test_calls_v2 import set_features


def me(db): u = db.get(M.User, "usr_riya"); return u

@pytest.fixture()
def on(client, admin):
    set_features(client, admin, rji=True, rjiChat=True, rjiVoice=True, rjiPricesLimits=True)
    with SessionLocal() as db: me(db).state = "TN"; db.query(M.KV).filter(M.KV.ns == "rji").delete(); db.commit()
    yield
    with SessionLocal() as db: db.query(M.KV).filter(M.KV.ns == "rji").delete(); db.commit()
    set_features(client, admin, rji=False, rjiChat=False, rjiVoice=False, rjiPricesLimits=False)

def month(client, h): return {t["tier"]: t["month"] for t in client.get("/rji/plans", headers=h).json()["tiers"]}

def test_the_owners_prices_then_area_then_person(client, admin, riya, on, monkeypatch):
    assert month(client, riya) == {"free": 0, "plus": 19900, "pro": 49900, "business": 99900}
    assert client.put("/admin/rji/prices", json={"areas": {"nowhere": {"plus": {"month": 100}}}}, headers=admin).status_code == 422
    assert client.put("/admin/rji/prices", json={"areas": {"TN": {"plus": {"month": 14900}}, "KA": {"plus": {"month": 11100}}}}, headers=admin).status_code == 200
    assert month(client, riya)["plus"] == 14900 and month(client, riya)["pro"] == 49900
    client.put("/admin/rji/prices/person/usr_riya", json={"plus": {"month": 9900}}, headers=admin); assert month(client, riya)["plus"] == 9900
    asked = {}; monkeypatch.setattr("app.routes_money.create_order", lambda db, u, **k: asked.update(k) or {}); monkeypatch.setattr("app.routes_money.gate", lambda *a: None)
    assert client.post("/rji/subscribe", json={"tier": "plus"}, headers=riya).status_code == 200 and asked["amount"] == 9900      # what the list said
    set_features(client, admin, rjiPricesLimits=False); assert month(client, riya)["plus"] == 19900
    assert client.put("/admin/rji/prices", json={"areas": {}}, headers=riya).status_code == 403

def test_month_voice_length_and_at_once(client, admin, riya, on):
    assert client.put("/admin/rji/limits", json={"free": {"month": {"chat": 2}, "voiceMin": 1, "docChars": 100, "atOnce": 1}}, headers=admin).status_code == 200
    assert client.put("/admin/rji/limits", json={"free": {"month": {"nope": 2}}}, headers=admin).status_code == 422
    from app.rji_ai import gate
    with SessionLocal() as db:
        u = me(db); gate(db, u, "chat"); gate(db, u, "chat")
        with pytest.raises(HTTPException) as e: gate(db, u, "chat")
        assert e.value.status_code == 429 and "month" in e.value.detail
        L.voice_open(db, u, "free"); L.voice_used(db, u, 59.2)
        with pytest.raises(HTTPException): L.voice_open(db, u, "free")
        L.doc_ok(db, u, "free", 100)
        with pytest.raises(HTTPException): L.doc_ok(db, u, "free", 101)
        left = {x["what"]: x["left"] for x in L.left(db, u, "free")}; assert left["Questions this month"] == 0 and left["Talking minutes this month"] == 0 and "Questions today" in left
        L.doc_ok(db, u, "pro", 11_000); db.rollback(); u = me(db); db.commit()
        with L.place(db, u, "free"):
            with pytest.raises(HTTPException) as e:
                with L.place(db, u, "free"): pass
            assert e.value.status_code == 429
        with L.place(db, u, "free"): pass      # the place is given back
        assert RP.tier_of(db, u) == "free"
