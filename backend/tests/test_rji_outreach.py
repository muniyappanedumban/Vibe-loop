"""RAJI Outreach: OFF by default; the person's own switch (their OFF wins); only public business pages with a gap; nothing sent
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
    assert client.post("/rji/outreach/accept", headers=riya, json={"on": True}).json() == {"accepts": True}      # the business said yes
    return seen


def test_off_by_default(client, riya):
    assert BASE["features"]["rjiOutreach"] is False
    for m, p in (("get", "/rji/outreach"), ("post", "/rji/outreach/scan"), ("post", "/rji/outreach/approve")):
        assert getattr(client, m)(p, headers=riya, **({} if m == "get" else {"json": {"all": True}})).status_code == 404
    assert client.post("/rji/outreach/accept", headers=riya, json={"on": True}).status_code == 404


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
        assert db.query(M.ChatMsg).count() == n0 + 1; m = db.query(M.ChatMsg).order_by(M.ChatMsg.at.desc()).first(); assert m.text.startswith("Hello, I can set up") and "switch off Accept business offers" in m.text
        acts = [a.action for a in db.query(M.Audit).filter(M.Audit.action.like("rji.outreach.%"))]
    assert "rji.outreach.scan" in acts and "rji.outreach.send" in acts
    assert client.post("/rji/outreach/approve", headers=u1, json={"ids": [it["id"]]}).json()["sent"] == 0      # sent once
    assert any(x["action"] == "rji.outreach.send" for x in client.get("/admin/rji/outreach/log", headers=admin).json()["items"])
    assert client.get("/admin/rji/outreach/log", headers=u1).status_code in (401, 403)


def test_opt_in_stop_and_limits(client, admin, riya, on):
    u1, u2 = login(client, "u1@demo.vibeloop.app"), login(client, "u2@demo.vibeloop.app"); CFG = {"draftsPerDay": 5, "sendsPerDay": 5, "perBusinessDays": 30, "queueMax": 50}
    n0 = msgs()
    for h in (u1, u2): client.put("/rji/outreach", headers=h, json=ME)
    client.post("/rji/outreach/accept", headers=riya, json={"on": False})
    assert client.post("/rji/outreach/scan", headers=u1).json()["added"] == 0      # opt-in: no yes, no draft
    client.post("/rji/outreach/accept", headers=riya, json={"on": True})
    assert client.post("/rji/outreach/scan", headers=u1).json()["added"] == 1
    assert client.post("/rji/outreach/accept", headers=u1, json={"on": True}).status_code == 404      # no business of their own
    client.post("/rji/outreach/accept", headers=riya, json={"on": False})      # the yes taken back after the draft
    r = client.post("/rji/outreach/approve", headers=u1, json={"all": True}).json()
    assert r["sent"] == 0 and r["failed"] == 1 and r["items"][0]["why"] == "This business does not take offers"
    assert client.get("/rji/outreach", headers=riya).json()["myBusiness"]["accepts"] is False
    client.post("/rji/outreach/accept", headers=riya, json={"on": True})
    assert client.put("/admin/rji/outreach", headers=admin, json={**CFG, "modules": {"drafts": False}}).status_code == 200
    assert client.post("/rji/outreach/scan", headers=u2).json()["added"] == 0      # the drafts module is off
    assert client.put("/admin/rji/outreach", headers=u1, json=CFG).status_code in (401, 403)
    client.put("/admin/rji/outreach", headers=admin, json={**CFG, "regions": ["Kerala"]})
    assert client.post("/rji/outreach/scan", headers=u2).status_code == 403      # not open in this person's state
    client.put("/admin/rji/outreach", headers=admin, json=CFG)
    uid = client.get("/me", headers=u2).json()["id"]
    assert client.put(f"/admin/rji/outreach/people/{uid}", headers=admin, json={"hold": True}).json()["limits"]["hold"] is True
    assert client.post("/rji/outreach/scan", headers=u2).status_code == 403      # staff hold on this person
    assert client.put(f"/admin/rji/outreach/people/{uid}", headers=admin, json={"sendsPerDay": 0}).status_code == 200
    assert client.post("/rji/outreach/scan", headers=u2).json()["added"] == 1
    r = client.post("/rji/outreach/approve", headers=u2, json={"all": True}).json(); assert r["sent"] == 0 and r["overLimit"] == 1      # this person's own cap
    assert msgs() == n0


def test_leads_and_one_follow_up(client, admin, riya, on, monkeypatch):
    u1 = login(client, "u1@demo.vibeloop.app"); client.put("/rji/outreach", headers=u1, json=ME); CFG = {"draftsPerDay": 5, "sendsPerDay": 5, "perBusinessDays": 30, "queueMax": 50}
    it = client.post("/rji/outreach/scan", headers=u1).json()["items"][0]; client.post("/rji/outreach/approve", headers=u1, json={"all": True})
    lead = client.get("/rji/outreach/leads", headers=u1).json()["items"][0]; assert lead["stage"] == "waiting" and lead["canFollowUp"] is False and lead["convId"]
    assert client.post(f"/rji/outreach/items/{it['id']}/followup", headers=u1, json={}).status_code == 403      # module off
    client.put("/admin/rji/outreach", headers=admin, json={**CFG, "modules": {"drafts": True, "followUps": True}})
    assert client.post(f"/rji/outreach/items/{it['id']}/followup", headers=u1, json={}).status_code == 409      # too soon
    real = M.now_ms; monkeypatch.setattr(M, "now_ms", lambda: real() + 4 * 86_400_000)      # four days pass
    x = client.get("/rji/outreach/leads", headers=u1).json(); assert x["items"][0]["canFollowUp"] is True, x
    f = client.post(f"/rji/outreach/items/{it['id']}/followup", headers=u1, json={}); assert f.status_code == 200 and f.json()["status"] == "draft", f.text
    assert client.post(f"/rji/outreach/items/{it['id']}/followup", headers=u1, json={}).status_code == 409      # once only
    r = client.post(f"/conv/{lead['convId']}/messages", headers=riya, json={"text": "Yes, tell me more"}); assert r.status_code in (200, 201), r.text
    assert client.get("/rji/outreach/leads", headers=u1).json()["items"][0]["stage"] == "replied"
    r = client.post("/rji/outreach/approve", headers=u1, json={"all": True}).json()      # they replied meanwhile: the follow-up does not go
    assert r["sent"] == 0 and r["items"][0]["why"].startswith("They already wrote back")


def test_auto_scan_only_drafts(client, admin, riya, on):
    from app.rji_outreach import run_auto
    u1 = login(client, "u1@demo.vibeloop.app"); client.put("/rji/outreach", headers=u1, json=ME); n0 = msgs()
    with SessionLocal() as db: assert run_auto(db) == 0      # they did not ask for it
    client.put("/rji/outreach", headers=u1, json={**ME, "autoScan": True})
    with SessionLocal() as db: assert run_auto(db) == 1
    assert msgs() == n0
    assert client.get("/rji/outreach", headers=u1).json()["items"][0]["status"] == "draft"

def test_the_model_really_gets_the_question_in_its_own_shape(client, admin, riya, on, monkeypatch):
    """26 Dec: the draft was asked for in another shape, so the model never answered and every offer was the template."""
    import importlib
    from app import rji_models, rji_outreach as O
    seen = {}
    def ask(cfg, model, system, messages): seen.update(system=system, last=messages[-1]["text"]); return "Hello, I can set up a booking page for your shop. Shall I tell you more?"
    monkeypatch.setattr(rji_models, "_ask", ask)
    monkeypatch.setattr(rji_models, "generate", lambda db, u, tier, messages, prefer="auto": {"text": rji_models.server_reply({**rji_models.DEFAULTS, "serverOn": True, "serverModel": "m"}, messages), "model": "m", "source": "server"})
    with SessionLocal() as db: text, source = O.draft_for(db, db.get(M.User, "usr_riya"), "Booking pages for small shops.", {"name": "Shopkart", "gaps": ["hours"]})
    assert source == "model" and text.startswith("Hello, I can set up") and "Booking pages for small shops." in seen["last"] and "polite first message" in seen["system"]
