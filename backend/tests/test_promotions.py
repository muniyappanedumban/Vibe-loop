import uuid
from app.db import SessionLocal
from app import models as M
from tests.conftest import login


def staff(client, uid, role):
    db = SessionLocal(); u = db.get(M.User, uid); u.role = role; db.commit(); email = u.email; db.close(); return login(client, email)

def brand(client, admin):
    return client.post("/admin/brands", json={"name": "Dendo Store", "ownership": "own", "verified": True}, headers=admin).json()["id"]

def P(bid, **k): return {"brandId": bid, "title": "Diwali drop", "format": "card", "surfaces": ["home"], **k}

def live(client, admin, rev, body):
    p = client.post("/admin/promotions", json=body, headers=admin).json()
    client.post(f"/admin/promotions/{p['id']}/submit", json={}, headers=admin)
    r = client.post(f"/admin/promotions/{p['id']}/approve", json={}, headers=rev); assert r.status_code == 200, r.text
    return r.json()

def test_state_machine_versions_and_serve(client, admin, riya):
    rev = staff(client, "u5", "marketing_admin"); bid = brand(client, admin)
    assert client.post("/admin/promotions", json=P(bid, modules=["hush"]), headers=admin).status_code == 400  # Hush ad-free
    p = client.post("/admin/promotions", json=P(bid), headers=admin).json(); assert p["status"] == "draft"
    assert client.post(f"/admin/promotions/{p['id']}/approve", json={}, headers=rev).status_code == 409  # not submitted
    client.post(f"/admin/promotions/{p['id']}/submit", json={}, headers=admin)
    assert client.post(f"/admin/promotions/{p['id']}/approve", json={}, headers=admin).status_code == 403  # author can't approve
    assert client.post(f"/admin/promotions/{p['id']}/approve", json={}, headers=rev).json()["status"] == "live"
    s = client.get("/promos/slot?surface=home&deviceId=dev-1234567", headers=riya).json()
    assert s["item"]["id"] == p["id"] and s["item"]["label"] == "From VibeLoop" and s["item"]["brand"]["verified"]
    assert client.get("/promos/slot?surface=explore", headers=riya).json()["item"] is None
    e = client.put(f"/admin/promotions/{p['id']}", json=P(bid, title="Diwali drop v2"), headers=admin).json()
    assert e["status"] == "in_review" and e["version"] == 2
    assert client.get("/promos/slot?surface=home", headers=riya).json()["item"] is None  # not served while re-reviewed
    r = client.post(f"/admin/promotions/{p['id']}/rollback", json={"version": 1}, headers=admin).json(); assert r["title"] == "Diwali drop" and r["version"] == 3
    client.post(f"/admin/promotions/{p['id']}/approve", json={}, headers=rev)
    assert client.post(f"/admin/promotions/{p['id']}/stop", json={"reason": "wrong date"}, headers=admin).json()["status"] == "stopped"
    assert client.get("/promos/slot?surface=home", headers=riya).json()["item"] is None
    assert [v["action"] for v in client.get(f"/admin/promotions/{p['id']}/versions", headers=admin).json()][:4] == ["create", "submit", "approve", "edit"]

def test_ladder_zonelock_teen_caps_and_events(client, admin, riya):
    db = SessionLocal(); db.get(M.User, "usr_riya").state = ""; db.commit(); db.close()  # no saved location
    rev = staff(client, "u5", "marketing_admin"); bid = brand(client, admin)
    a = live(client, admin, rev, P(bid, klass="internal", priority=50, title="internal"))
    b = live(client, admin, rev, P(bid, klass="essential", title="essential", zone={"strict": True, "states": ["TN"]}, perUserDaily=1))
    assert client.get("/promos/slot?surface=home", headers=riya).json()["item"]["id"] == a["id"]  # strict TN item needs a TN location
    assert client.get("/promos/slot?surface=home&state=TN", headers=riya).json()["item"]["id"] == b["id"]  # essential outranks internal
    assert client.get("/promos/slot?surface=home&state=TN", headers=riya).json()["item"]["id"] == a["id"]  # b's daily cap (1) used
    c = live(client, admin, rev, P(bid, klass="essential", title="x", zone={"excludeStates": ["KA"]}))
    assert client.get("/promos/slot?surface=home&state=KA", headers=riya).json()["item"]["id"] != c["id"]
    assert client.post("/admin/promotions", json=P(bid, skippable=False, maxSec=10), headers=admin).status_code == 400
    ns = live(client, admin, rev, P(bid, klass="essential", priority=999, skippable=False, maxSec=5, title="ns"))
    assert client.get("/promos/slot?surface=home&state=AP", headers=riya).json()["item"]["id"] != ns["id"]  # nonSkippable switch off
    ev = [{"eventId": uuid.uuid4().hex, "promoId": a["id"], "type": "render", "deviceId": "dev-1234567"}]
    assert client.post("/promos/events", json={"events": ev}, headers=riya).json()["accepted"] == 1
    assert client.post("/promos/events", json={"events": ev}, headers=riya).json()["accepted"] == 1  # same eventId: deduped in DB
    rc = client.get(f"/admin/promotions/{a['id']}/reach", headers=admin).json()["byType"]
    assert rc["render"]["events"] == 1 and rc["serve"]["accounts"] == 1
    client.post("/admin/promotions/kill", headers=admin)
    assert client.get("/promos/slot?surface=home", headers=riya).json()["item"] is None

def test_inapp_and_rbac(client, admin, riya):
    rev = staff(client, "u5", "marketing_admin"); bid = brand(client, admin)
    assert client.post("/admin/promotions", json={"brandId": bid, "channel": "inapp", "title": "t", "format": "toast_top", "modules": ["hush"], "klass": "commercial"}, headers=admin).status_code == 400
    m = live(client, admin, rev, {"brandId": bid, "channel": "inapp", "title": "Welcome", "text": "Hi", "format": "toast_top", "modules": ["glow", "hush"], "screens": ["Home"], "style": {"durationSec": 4}})
    assert [x["id"] for x in client.get("/inapp/messages?screen=Home&module=hush", headers=riya).json()] == [m["id"]]
    assert client.get("/inapp/messages?screen=Profile&module=glow", headers=riya).json() == []
    sup = staff(client, "u6", "support")
    assert client.get("/admin/promotions", headers=sup).status_code == 403 and client.post("/admin/promotions", json={}, headers=riya).status_code == 403
