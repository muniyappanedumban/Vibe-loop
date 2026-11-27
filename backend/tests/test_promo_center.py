from app.db import SessionLocal
from app import models as M
from tests.conftest import login

DEV = "device-aaaa-1111"

def _ann(client, admin, title="Update"):
    return client.post("/admin/announcements", json={"title": title, "body": "Body text"}, headers=admin).json()["id"]

def test_rules_ack_once_and_versions(client, admin, riya):
    a = _ann(client, admin)
    r = client.put(f"/admin/announcements/{a}/rules", json={"requireAck": True, "once": "account", "triggers": ["launch", "home"]}, headers=admin).json(); assert r["version"] == 1
    p = client.get(f"/announcements/pending?trigger=launch&deviceId={DEV}", headers=riya).json(); assert [x["id"] for x in p] == [a]
    assert client.get(f"/announcements/pending?trigger=login&deviceId={DEV}", headers=riya).json() == []
    client.post(f"/announcements/{a}/ack", json={"version": 1, "deviceId": DEV, "action": "dismiss"}, headers=riya)
    assert client.get(f"/announcements/pending?trigger=launch&deviceId={DEV}", headers=riya).json() != []  # requireAck: dismiss isn't enough
    for _ in range(2): assert client.post(f"/announcements/{a}/ack", json={"version": 1, "deviceId": DEV, "action": "ack"}, headers=riya).json()["ok"]  # idempotent
    assert client.get(f"/announcements/pending?trigger=launch&deviceId=other-device-1", headers=riya).json() == []  # once per account
    client.put(f"/admin/announcements/{a}/rules", json={"requireAck": True, "once": "account", "triggers": ["launch"]}, headers=admin)  # edit → v2 → shown again
    assert client.get(f"/announcements/pending?trigger=launch&deviceId={DEV}", headers=riya).json()[0]["version"] == 2
    st = client.get(f"/admin/announcements/{a}/acks", headers=admin).json(); assert any(x["action"] == "ack" and x["accounts"] == 1 for x in st)

def test_kill_switch_spares_security(client, admin, riya):
    off = _ann(client, admin, "Official"); sec = _ann(client, admin, "Security")
    client.put(f"/admin/announcements/{off}/rules", json={"triggers": ["launch"]}, headers=admin)
    client.put(f"/admin/announcements/{sec}/rules", json={"triggers": ["launch"], "priority": "security"}, headers=admin)
    assert client.post("/admin/promotions/kill", headers=admin).json()["killedAt"]
    ids = [x["id"] for x in client.get(f"/announcements/pending?trigger=launch&deviceId={DEV}", headers=riya).json()]
    assert ids == [sec]
    assert client.get("/app-config").json()["promotions"]["killedAt"]
    assert client.get("/promos").json() == []
    client.post("/admin/promotions/unkill", headers=admin)
    assert [x["id"] for x in client.get(f"/announcements/pending?trigger=launch&deviceId={DEV}", headers=riya).json()] == [sec, off]  # security first

def test_settings_caps_and_rbac(client, admin, riya):
    assert client.put("/admin/promotions/settings", json={"maxNonSkipSec": 15}, headers=admin).status_code == 400
    assert client.put("/admin/promotions/settings", json={"nonSkipDailyCap": 5}, headers=admin).status_code == 400
    s = client.put("/admin/promotions/settings", json={"nonSkippable": True, "formats": {"qr": False}}, headers=admin).json()
    assert s["nonSkippable"] and s["formats"]["qr"] is False and client.get("/app-config").json()["promotions"]["formats"]["qr"] is False
    db = SessionLocal(); u = db.get(M.User, "u5"); u.role = "support"; db.commit(); email = u.email; db.close()
    sup = login(client, email)
    assert client.post("/admin/promotions/kill", headers=sup).status_code == 403
    assert client.post("/admin/promotions/kill", headers=riya).status_code == 403
    a = _ann(client, admin)
    db = SessionLocal(); u = db.get(M.User, "u5"); u.role = "marketing_admin"; db.commit(); db.close()
    assert client.put(f"/admin/announcements/{a}/rules", json={"priority": "security"}, headers=login(client, email)).status_code == 403  # needs security.write
    db = SessionLocal(); acts = {x.action for x in db.query(M.Audit).filter(M.Audit.action.like("promotions.%"))}; db.close()
    assert "promotions.settings" in acts
