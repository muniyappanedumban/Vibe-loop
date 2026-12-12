"""RJI Outreach: OFF by default; the person's own switch (their OFF wins); only public business pages with a gap; nothing sent
without approval; every message says how to stop; a business's stop ends it; limits; audit; free server model only."""
import pytest
from app import models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_org import biz
from tests.test_v5 import set_features
pytestmark = pytest.mark.usefixtures("dated")
def msgs():
    with SessionLocal() as db: return db.query(M.ChatMsg).count()

ME = {"on": True, "offer": "I set up online booking pages for small shops, free for the first month."}


@pytest.fixture()
def on(client, admin, riya, monkeypatch):
    from app import config, rji_models
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)
    for k in ("rji", "rjiOutreach"): monkeypatch.setitem(BASE["features"], k, True)
    from app import rji_outreach
    monkeypatch.setattr(rji_outreach, "_hour", lambda: 11)
    seen = {}
    def gen(db, u, tier, messages, prefer="auto"): seen["prefer"] = prefer; return None      # no model on this server: the honest template
    monkeypatch.setattr(rji_models, "generate", gen)
    biz(client, admin, riya); set_features(client, admin, businessPage=True)
    assert client.put("/org/page", headers=riya, json={"handle": "shopkart.in", "about": "Phones and repairs"}).status_code == 200
    return seen


def test_off_by_default(client, riya):
    assert BASE["features"]["rjiOutreach"] is False
    for m, p in (("get", "/rji/outreach"), ("post", "/rji/outreach/scan"), ("post", "/rji/outreach/approve")):
        assert getattr(client, m)(p, headers=riya, **({} if m == "get" else {"json": {"all": True}})).status_code == 404
    assert client.post("/rji/outreach/optout", headers=riya, json={"off": True}).status_code == 404


def test_own_switch_then_drafts_wait_for_approval(client, admin, riya, on, monkeypatch):
    from app import rji_outreach
    u1 = login(client, "u1@demo.vibeloop.app")
    assert client.get("/rji/outreach", headers=u1).json()["me"]["on"] is False      # a person starts OFF
    assert client.post("/rji/outreach/scan", headers=u1).status_code == 403
    assert client.put("/rji/outreach", headers=u1, json={"on": True, "offer": "hi"}).status_code == 200
    assert client.post("/rji/outreach/scan", headers=u1).status_code == 422      # say what you offer
    client.put("/rji/outreach", headers=u1, json=ME)
    n0 = msgs(); r = client.post("/rji/outreach/scan", headers=u1).json(); assert r["added"] == 1, r
    it = r["items"][0]; assert it["name"] and it["handle"] == "@shopkart.in" and it["status"] == "draft" and it["source"] == "template"
    assert {"hours", "logo", "form"} <= set(it["gaps"]) and "about" not in it["gaps"] and on["prefer"] == "server"      # never an outside provider
    assert client.post("/rji/outreach/scan", headers=u1).json()["added"] == 0      # the same business is not drafted twice
    assert msgs() == n0      # a draft is not a message
    assert client.put(f"/rji/outreach/items/{it['id']}", headers=u1, json={"draft": "Hello, I can set up a booking page for you."}).json()["source"] == "edited"
    client.put("/rji/outreach", headers=u1, json={**ME, "on": False})      # their OFF wins, even with drafts waiting
    assert client.post("/rji/outreach/approve", headers=u1, json={"all": True}).status_code == 403
    client.put("/rji/outreach", headers=u1, json=ME)
    assert client.post("/rji/outreach/approve", headers=u1, json={}).status_code == 422
    monkeypatch.setattr(rji_outreach, "_hour", lambda: 22)      # outside office hours nothing goes out, the drafts stay
    assert client.post("/rji/outreach/approve", headers=u1, json={"all": True}).status_code == 409 and msgs() == n0
    monkeypatch.setattr(rji_outreach, "_hour", lambda: 11)
    r = client.post("/rji/outreach/approve", headers=u1, json={"all": True}).json(); assert r["sent"] == 1 and r["failed"] == 0, r
    with SessionLocal() as db:
        assert db.query(M.ChatMsg).count() == n0 + 1; m = db.query(M.ChatMsg).order_by(M.ChatMsg.at.desc()).first(); assert m.text.startswith("Hello, I can set up") and "switch off offers for your business" in m.text
        acts = [a.action for a in db.query(M.Audit).filter(M.Audit.action.like("rji.outreach.%"))]
    assert "rji.outreach.scan" in acts and "rji.outreach.send" in acts
    assert client.post("/rji/outreach/approve", headers=u1, json={"ids": [it["id"]]}).json()["sent"] == 0      # sent once
    assert any(x["action"] == "rji.outreach.send" for x in client.get("/admin/rji/outreach/log", headers=admin).json()["items"])
    assert client.get("/admin/rji/outreach/log", headers=u1).status_code in (401, 403)


def test_business_stop_and_limits(client, admin, riya, on):
    u1, u2 = login(client, "u1@demo.vibeloop.app"), login(client, "u2@demo.vibeloop.app")
    n0 = msgs()
    for h in (u1, u2): client.put("/rji/outreach", headers=h, json=ME)
    it = client.post("/rji/outreach/scan", headers=u1).json()["items"][0]
    assert client.post("/rji/outreach/optout", headers=u1, json={"off": True}).status_code == 404      # no business of their own
    assert client.post("/rji/outreach/optout", headers=riya, json={"off": True}).json() == {"offersOff": True}
    r = client.post("/rji/outreach/approve", headers=u1, json={"all": True}).json()
    assert r["sent"] == 0 and r["failed"] == 1 and r["items"][0]["why"] == "This business does not take offers"
    assert client.post("/rji/outreach/scan", headers=u2).json()["added"] == 0      # nobody drafts for it any more
    assert client.get("/rji/outreach", headers=riya).json()["myBusiness"]["offersOff"] is True
    client.post("/rji/outreach/optout", headers=riya, json={"off": False})
    assert client.put("/admin/rji/outreach", headers=admin, json={"draftsPerDay": 0, "sendsPerDay": 0, "perBusinessDays": 30, "queueMax": 50}).status_code == 200
    assert client.post("/rji/outreach/scan", headers=u2).json()["added"] == 0      # the admin's daily cap
    assert client.put("/admin/rji/outreach", headers=u1, json={"draftsPerDay": 5, "sendsPerDay": 5, "perBusinessDays": 30, "queueMax": 50}).status_code in (401, 403)
    client.put("/admin/rji/outreach", headers=admin, json={"draftsPerDay": 5, "sendsPerDay": 0, "perBusinessDays": 30, "queueMax": 50})
    assert client.post("/rji/outreach/scan", headers=u2).json()["added"] == 1
    r = client.post("/rji/outreach/approve", headers=u2, json={"all": True}).json(); assert r["sent"] == 0 and r["overLimit"] == 1
    assert msgs() == n0


def test_auto_scan_only_drafts(client, admin, riya, on):
    from app.rji_outreach import run_auto
    u1 = login(client, "u1@demo.vibeloop.app"); client.put("/rji/outreach", headers=u1, json=ME); n0 = msgs()
    with SessionLocal() as db: assert run_auto(db) == 0      # they did not ask for it
    client.put("/rji/outreach", headers=u1, json={**ME, "autoScan": True})
    with SessionLocal() as db: assert run_auto(db) == 1
    assert msgs() == n0
    assert client.get("/rji/outreach", headers=u1).json()["items"][0]["status"] == "draft"
