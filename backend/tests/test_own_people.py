"""For my family, order together, my notes: off means gone, the other person says yes first, only people of the chat see its list, and everything goes with its person."""
import pytest
from sqlalchemy import select
from app import models as M, own_people as P, routes_app_family as F
from app.config_resolver import BASE
from app.db import SessionLocal
from app.export_kv import GIVEN
from tests.test_v6 import login
APP = F.OWN_APPS[0][0]      # the id stands in app/data/own_apps.json only (R111)

@pytest.fixture
def on(client, monkeypatch):
    import app.config as config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("ownApps", *P.PARTS.values()): monkeypatch.setitem(BASE["features"], k, True)
    monkeypatch.setattr("app.shop_own_apps.may", lambda *a, **k: True)
    row = {"name": "Food app", "tagline": "Food", "enabled": True, "order": 1, "android": {"url": "https://play.google.com/store/apps/details?id=x", "enabled": True}, "ios": {"url": ""}, "web": {"url": ""}}
    live = {**F.SEED, "apps": {"vibeloop": F.SEED["apps"]["vibeloop"], APP: row}, "shops": {}}; monkeypatch.setattr(F, "live", lambda db: live)
    with SessionLocal() as db:
        for a, b in (("usr_riya", "u1"), ("u1", "usr_riya")):
            if not db.get(M.Friend, (a, b)): db.add(M.Friend(user_id=a, friend_id=b))
        db.add(M.Conv(id="cv_owntest", title="Lunch", group=True, members=["usr_riya", "u1"])); db.commit(); h = db.get(M.User, "u1").handle
    yield h
    with SessionLocal() as db:
        for r in db.scalars(select(M.KV).where(M.KV.ns.in_((P.ME, P.TO)))): db.delete(r)
        db.delete(db.get(M.Conv, "cv_owntest")); db.commit()

def test_off(client, riya):
    assert not any(BASE["features"][k] for k in P.PARTS.values())
    for p in ("/own-people/me", "/own-family", "/own-together/cv_x"): assert client.get(p, headers=riya).status_code == 404, p

def test_each_part_alone(client, riya, on, monkeypatch):
    monkeypatch.setitem(BASE["features"], "ownFamily", False); d = client.get("/own-people/me", headers=riya).json()
    assert d["parts"]["family"]["allowed"] is False and d["parts"]["together"] == {"allowed": True, "on": True}
    assert client.get("/own-family", headers=riya).status_code == 404 and client.put("/own-people/me", headers=riya, json={"parts": {"family": False}}).status_code == 404
    assert client.put("/own-people/me", headers=riya, json={"parts": {"together": False}}).json()["parts"]["together"]["on"] is False

def test_family_says_yes_first(client, riya, on):
    u1 = login(client, "u1@demo.vibeloop.app"); notes = {"food": {"eats": "veg", "no": ["onion"], "spice": "mild", "text": ""}, "ride": "A car, not a bike", "gate": {"text": "Blue gate", "photo": None}}
    assert client.put("/own-people/me", headers=u1, json={"notes": notes}).json()["notes"] == notes
    with SessionLocal() as db: assert "Blue gate" not in str(db.get(M.KV, (P.ME, "u1")).value)      # sealed
    assert client.put("/own-family/asks", headers=riya, json={"handle": "nobody_such"}).status_code == 404
    p = client.put("/own-family/asks", headers=riya, json={"handle": on}).json()["people"]; assert p[0]["state"] == "asked" and p[0]["notes"] is None
    assert client.post("/own-family/u1/told", headers=riya, json={"kind": "food"}).status_code == 409
    assert client.get("/own-family", headers=u1).json()["asks"][0]["state"] == "asked" and client.post("/own-family/usr_riya/answer", headers=u1, json={"yes": True}).status_code == 200
    assert client.get("/own-family", headers=riya).json()["people"][0]["notes"]["gate"]["text"] == "Blue gate"
    assert client.get("/own-family", headers=u1).json()["people"] == []      # the yes goes one way
    for _ in range(P.LIMITS["ownFamilyTellsADay"]): assert client.post("/own-family/u1/told", headers=riya, json={"kind": "ride"}).status_code == 200
    assert client.post("/own-family/u1/told", headers=riya, json={"kind": "ride"}).status_code == 429
    gone = client.delete("/own-family/usr_riya", headers=u1); assert gone.status_code == 200 and client.get("/own-family", headers=riya).json()["people"] == []

def test_no_after_the_switch_is_off(client, riya, on, monkeypatch):
    u1 = login(client, "u1@demo.vibeloop.app"); client.put("/own-family/asks", headers=riya, json={"handle": on}); monkeypatch.setitem(BASE["features"], "ownFamily", False)
    assert client.post("/own-family/usr_riya/answer", headers=u1, json={"yes": True}).status_code == 404; gone = client.delete("/own-family/usr_riya", headers=u1); assert gone.status_code == 200
    with SessionLocal() as db: assert not db.get(M.KV, (P.ME, "usr_riya:u1"))

def test_together(client, riya, on):
    u1 = login(client, "u1@demo.vibeloop.app"); u5 = login(client, "u5@demo.vibeloop.app"); url = "/own-together/cv_owntest"
    assert client.get(url, headers=u5).status_code == 404 and client.get(url, headers=riya).json() == {"order": None}
    assert client.post(url, headers=riya, json={"app": "other"}).status_code == 404 and client.post(url, headers=riya, json={"app": APP, "ends": 5}).status_code == 422
    assert client.post(url, headers=riya, json={"app": APP, "place": "Biryani House", "fee": 4001}).json()["order"]["open"] is True
    assert client.post(url, headers=u1, json={"app": APP}).status_code == 409
    client.put(url + "/mine", headers=riya, json={"text": "1 veg biryani", "amount": 19000}); d = client.put(url + "/mine", headers=u1, json={"text": "2 dosa"}).json()["order"]
    assert len(d["rows"]) == 2 and d["typed"] == 19000 and d["missing"] == 1 and d["share"] == 2000 and d["mine"] is False
    assert client.patch(url, headers=u1, json={"open": False}).status_code == 403 and client.patch(url, headers=riya, json={"open": False}).json()["order"]["open"] is False
    assert client.put(url + "/mine", headers=u1, json={"text": "3 dosa"}).status_code == 409; gone = client.delete(url + "/mine", headers=u1); assert gone.status_code == 409
    assert client.patch(url, headers=riya, json={"open": True}).json()["order"]["open"] is True; left = client.delete(url + "/mine", headers=u1).json(); assert len(left["order"]["rows"]) == 1
    no, yes = client.delete(url, headers=u1), client.delete(url, headers=riya); assert no.status_code == 403 and yes.json() == {"order": None}
    with SessionLocal() as db: assert not db.scalars(select(M.KV).where(M.KV.ns == P.TO)).all()

def test_goes_with_its_person_and_by_itself(client, riya, on):
    from app.erase_extra import _kv_by_part
    u1 = login(client, "u1@demo.vibeloop.app"); url = "/own-together/cv_owntest"; client.post(url, headers=riya, json={"app": APP}); client.put(url + "/mine", headers=u1, json={"text": "tea"}); client.put(url + "/mine", headers=riya, json={"text": "coffee"})
    with SessionLocal() as db:
        _kv_by_part(db, [P.ME, P.TO], {"u1"}); db.commit()
        assert {r.key for r in db.scalars(select(M.KV).where(M.KV.ns == P.TO))} == {"o:cv_owntest:usr_riya", "r:cv_owntest:usr_riya"} and P.sweep(db) == 0
        _kv_by_part(db, [P.TO], {"usr_riya"}); db.commit()
    client.post(url, headers=riya, json={"app": APP}); client.put(url + "/mine", headers=u1, json={"text": "tea"})
    with SessionLocal() as db:
        o = db.get(M.KV, (P.TO, "o:cv_owntest:usr_riya")); mine = GIVEN[P.TO][1](db.get(M.KV, (P.TO, "r:cv_owntest:u1")).value); assert mine["text"] == "tea"
        o.value = {**o.value, "at": 1}; db.commit(); assert P.sweep(db) == 2
