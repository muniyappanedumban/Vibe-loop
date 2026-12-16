"""Business Messaging API: off = gone; keys shown once and kept hashed; only people who said yes or wrote first; stop always wins; the 24-hour rule;
templates need staff; idempotency; limits; IP list; rotate and kill; test keys; every yes and stop recorded; admin audited; export carries it."""
import hashlib
import pytest
from app.db import SessionLocal
from app import models as M
from tests.test_business_more import shop
from tests.test_hiring import verified_employer, _ads_manager  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")

ALL = {"loopvibBusiness": True, "bizApi": True, "bizApiTemplates": True, "bizApiEvents": True, "bizApiSandbox": True, "bizApiPeople": True}

def setup(client, admin, riya, **f):
    oid, u1 = shop(client, admin, riya, **{**ALL, **f})
    uid = client.get("/me", headers=u1).json()["id"]
    with SessionLocal() as db:      # the seed has chats between the demo people: this customer starts as one who never wrote to the shop
        db.query(M.ChatMsg).filter(M.ChatMsg.sender == uid).update({"deleted": True}); db.commit()
    assert client.put("/admin/biz-api/settings", headers=admin, json={"purposes": {"inbox": True}}).status_code == 200
    return oid, u1, uid

def key(client, riya, **f):
    r = client.post("/business/api/keys", headers=riya, json={"name": "Billing", "scopes": ["send", "templates", "status", "webhooks"], **f}); assert r.status_code == 200, r.text
    return r.json()

def api(k): return {"Authorization": "Bearer " + k["key"]}

def test_off_is_gone(client, admin, riya):
    shop(client, admin, riya)
    assert client.get("/business/api", headers=riya).status_code == 404
    assert client.post("/business-api/messages", headers={"Authorization": "Bearer lvb_live_" + "x" * 40}, json={"to": "usr_x", "text": "hi"}).status_code == 404

def test_key_shown_once_and_kept_hashed(client, admin, riya):
    setup(client, admin, riya); k = key(client, riya)
    assert k["key"].startswith("lvb_live_") and k["last4"] == k["key"][16:20]
    listed = client.get("/business/api", headers=riya).json()["keys"]
    assert len(listed) == 1 and "key" not in listed[0] and k["key"] not in str(listed)
    from app.biz_api import BizApiKey
    with SessionLocal() as db:
        row = db.get(BizApiKey, k["id"]); assert row.hash == hashlib.sha256(k["key"].encode()).hexdigest() and k["key"] not in str(row.__dict__)

def test_only_people_who_said_yes_and_stop_wins(client, admin, riya):
    oid, u1, uid = setup(client, admin, riya); k = key(client, riya)
    assert client.post("/business-api/messages", headers=api(k), json={"to": uid, "text": "Hi"}).json()["detail"] == "not_allowed"
    assert client.post(f"/biz-api/{oid}/allow", headers=u1, json={"source": "page"}).json()["state"] == "yes"
    r = client.post("/business-api/messages", headers=api(k), json={"to": uid, "text": "Your order is ready"})
    assert r.status_code == 403 and "outside_24h" in r.json()["detail"]      # said yes, never wrote: a template only
    client.put("/admin/biz-api/settings", headers=admin, json={"rule24h": False})
    sent = client.post("/business-api/messages", headers=api(k), json={"to": uid, "text": "Your order is ready"}); assert sent.status_code == 200, sent.text
    assert sent.json()["status"] == "sent" and client.get(f"/business-api/messages/{sent.json()['id']}", headers=api(k)).json()["id"] == sent.json()["id"]
    assert client.post(f"/biz-api/{oid}/stop", headers=u1).json()["state"] == "stop"
    assert client.post("/business-api/messages", headers=api(k), json={"to": uid, "text": "Offer!"}).json()["detail"] == "not_allowed"
    mine = client.get("/me/biz-api", headers=u1).json(); assert mine["businesses"][0]["state"] == "stop"
    from app.biz_api import BizApiConsentLog
    with SessionLocal() as db:
        log = [(x.action, x.source) for x in db.query(BizApiConsentLog).filter_by(user_id=uid).order_by(BizApiConsentLog.id)]
    assert log == [("yes", "page"), ("stop", "chat")]
    exp = client.get("/me/export", headers=u1)
    if exp.status_code == 200: assert "biz_api_consent_log" in exp.text

def test_templates_need_staff_and_fields(client, admin, riya):
    oid, u1, uid = setup(client, admin, riya); k = key(client, riya); client.post(f"/biz-api/{oid}/allow", headers=u1, json={})
    t = client.post("/business/api/templates", headers=riya, json={"name": "order_ready", "text": "Hi {{name}}, order {{order}} is ready."}).json()
    body = {"to": uid, "template": "order_ready", "fields": {"name": "Priya", "order": "4471"}}
    assert client.post("/business-api/messages", headers=api(k), json=body).json()["detail"] == "Template not approved"
    assert client.post(f"/admin/biz-api/templates/{t['id']}", headers=admin, json={"ok": False}).status_code == 400      # a refusal says why
    assert client.post(f"/admin/biz-api/templates/{t['id']}", headers=admin, json={"ok": True}).json()["status"] == "ok"
    assert client.post("/business-api/messages", headers=api(k), json={**body, "fields": {"name": "Priya"}}).status_code == 400
    assert client.post("/business-api/messages", headers=api(k), json=body).status_code == 200

def test_idempotency_limits_and_ip_list(client, admin, riya):
    oid, u1, uid = setup(client, admin, riya); client.put("/admin/biz-api/settings", headers=admin, json={"rule24h": False})
    client.post(f"/biz-api/{oid}/allow", headers=u1, json={}); k = key(client, riya, dayLimit=2)
    h = {**api(k), "Idempotency-Key": "order-4471"}
    a = client.post("/business-api/messages", headers=h, json={"to": uid, "text": "One"}).json(); b = client.post("/business-api/messages", headers=h, json={"to": uid, "text": "One"}).json()
    assert a["id"] == b["id"]
    assert client.post("/business-api/messages", headers=api(k), json={"to": uid, "text": "Two"}).status_code == 200
    assert client.post("/business-api/messages", headers=api(k), json={"to": uid, "text": "Three"}).status_code == 429
    walled = key(client, riya, ips=["203.0.113.0/24"])
    assert client.post("/business-api/messages", headers=api(walled), json={"to": uid, "text": "x"}).status_code == 403
    assert client.post("/business/api/keys", headers=riya, json={"name": "Bad", "scopes": ["send"], "ips": ["not-an-ip"]}).status_code == 400

def test_rotate_revoke_kill_and_scopes(client, admin, riya):
    oid, u1, uid = setup(client, admin, riya); k = key(client, riya, scopes=["status"])
    assert client.post("/business-api/messages", headers=api(k), json={"to": uid, "text": "x"}).status_code == 403      # no send scope
    n = client.post(f"/business/api/keys/{k['id']}/rotate", headers=riya).json()
    assert n["key"] != k["key"] and client.get("/business-api/templates", headers=api(k)).status_code == 403      # old one still valid 24 h, wrong scope
    assert client.get("/business-api/messages/bam_none", headers=api(k)).status_code == 404
    client.delete(f"/business/api/keys/{k['id']}", headers=riya); assert client.get("/business-api/messages/bam_none", headers=api(k)).status_code == 401
    assert client.post(f"/admin/biz-api/org/{oid}/kill", headers=admin).json()["stopped"] == 1
    assert client.get("/business-api/messages/bam_none", headers=api(n)).status_code == 401
    assert client.post("/business/api/keys", headers=u1, json={"name": "Mine", "scopes": ["send"]}).status_code in (403, 404)
    with SessionLocal() as db: acts = {a for (a,) in db.query(M.Audit.action).filter(M.Audit.action.like("bizapi.%"))}
    assert {"bizapi.key.create", "bizapi.key.rotate", "bizapi.key.revoke", "bizapi.kill"} <= acts

def test_business_switched_off_and_test_keys(client, admin, riya):
    oid, u1, uid = setup(client, admin, riya); k = key(client, riya); t = key(client, riya, test=True)
    assert t["key"].startswith("lvb_test_")
    assert client.post("/business-api/messages", headers=api(t), json={"to": uid, "text": "test"}).status_code == 403      # not the business's team
    client.put(f"/admin/biz-api/org/{oid}", headers=admin, json={"on": False})
    assert client.post("/business-api/messages", headers=api(k), json={"to": uid, "text": "x"}).status_code == 403
    assert client.get("/admin/biz-api", headers=admin).json()["businesses"][0]["on"] is False
    assert client.get("/admin/biz-api", headers=u1).status_code in (401, 403)


def test_purposes_freeze_wallet_and_slowdown(client, admin, riya):
    oid, u1, uid = setup(client, admin, riya); client.put("/admin/biz-api/settings", headers=admin, json={"rule24h": False})
    client.post(f"/biz-api/{oid}/allow", headers=u1, json={}); k = key(client, riya, purposes=["inbox", "otp"])
    assert set(k["purposes"]) == {"inbox", "otp"} and all(not s.startswith("p:") for s in k["scopes"])
    send = lambda **j: client.post("/business-api/messages", headers=api(k), json={"to": uid, "text": "Hi", **j})
    assert send(purpose="otp").status_code == 403                       # each purpose has its own switch, OFF by default
    assert send(purpose="offers").status_code == 403
    client.put("/admin/biz-api/settings", headers=admin, json={"purposes": {"otp": True}})
    assert client.get("/admin/biz-api", headers=admin).json()["settings"]["purposes"]["inbox"] is True     # merged, not replaced
    assert send(purpose="otp").status_code == 200
    client.put("/admin/biz-api/settings", headers=admin, json={"frozen": True}); assert send().status_code == 503
    client.put("/admin/biz-api/settings", headers=admin, json={"frozen": False, "msgPaise": 50})
    from app.routes_advertisers import wallet
    with SessionLocal() as db: before = wallet(db, oid)
    r = send()
    if before >= 50:
        assert r.status_code == 200
        with SessionLocal() as db: assert wallet(db, oid) == before - 50
    else: assert r.status_code == 402
    client.put("/admin/biz-api/settings", headers=admin, json={"msgPaise": None, "slowReports": 1, "slowPerMinute": 1})
    client.post(f"/biz-api/{oid}/report", headers=u1, json={"reason": "spam spam"})
    codes = [send().status_code for _ in range(2)]; assert 429 in codes


def test_no_payments_keeps_money_parts_inert(client, admin, riya, monkeypatch):
    oid, u1, uid = setup(client, admin, riya); client.put("/admin/biz-api/settings", headers=admin, json={"rule24h": False, "msgPaise": 50, "purposes": {"payInChat": True}})
    client.post(f"/biz-api/{oid}/allow", headers=u1, json={}); k = key(client, riya, purposes=["inbox", "payInChat"])
    monkeypatch.setenv("NO_PAYMENTS", "1")
    from app.routes_advertisers import wallet
    with SessionLocal() as db: before = wallet(db, oid)
    send = lambda **j: client.post("/business-api/messages", headers=api(k), json={"to": uid, "text": "Hi", **j})
    assert send(purpose="payInChat").status_code == 403
    assert send().status_code == 200                                       # no charge, no 402, even with a price set
    with SessionLocal() as db: assert wallet(db, oid) == before


def test_log_lists_calls_without_customer_or_text(client, admin, riya):
    oid, u1, uid = setup(client, admin, riya); k = key(client, riya); SECRET = "Your parcel 7781"
    assert client.post("/business-api/messages", headers=api(k), json={"to": uid, "text": SECRET}).status_code == 403
    client.post(f"/biz-api/{oid}/allow", headers=u1, json={"source": "page"}); client.put("/admin/biz-api/settings", headers=admin, json={"rule24h": False})
    assert client.post("/business-api/messages", headers=api(k), json={"to": uid, "text": SECRET}).status_code == 200
    assert client.post("/business-api/messages", headers=api(k), json={"text": SECRET}).status_code == 422
    assert client.post("/business-api/messages", headers={"Authorization": "Bearer lvb_live_" + "x" * 40}, json={"to": uid, "text": SECRET}).status_code == 401
    r = client.get("/business/api/logs", headers=riya).json(); rows = r["items"]
    assert [x["status"] for x in rows] == [422, 200, 403] and rows[2]["why"] == "not_allowed" and rows[0]["call"] == "POST /business-api/messages" and rows[0]["last4"] == k["last4"]
    assert SECRET not in str(r) and uid not in str(r) and k["key"] not in str(r)
    assert client.get("/business/api/logs", headers=u1).status_code in (403, 404)      # another person's business is never shown

def test_log_keeps_the_newest_and_drops_old_ones(client, admin, riya):
    from app import biz_api as B
    oid, _, _ = setup(client, admin, riya); now = M.now_ms(); row = lambda at: {"at": at, "key": "K", "last4": "abcd", "test": False, "call": "GET /x", "status": 200, "why": ""}
    with SessionLocal() as db:
        db.merge(M.KV(ns=B.LOGNS, key=oid, value={"items": [row(now - i) for i in range(B.LOG_MAX)] + [row(now - 40 * B.DAY_MS)]})); db.commit()
    B._log_call(oid, row(now + 1)); items = client.get("/business/api/logs", headers=riya).json()["items"]
    assert len(items) == B.LOG_MAX and items[0]["at"] == now + 1 and items[-1]["at"] > now - B.DAY_MS


def test_the_key_of_a_closed_owner_opens_nothing_and_keeps_no_name(client, admin, riya):
    setup(client, admin, riya); k = key(client, riya)
    assert client.get("/business-api/templates", headers=api(k)).status_code == 200
    from sqlalchemy import text
    from app.biz_api import BizApiKey
    from app.routes_trust import _clear_sql
    uid = client.get("/me", headers=riya).json()["id"]
    def leave(at):
        with SessionLocal() as db: o = db.get(M.User, uid); o.settings = {**{a: b for a, b in (o.settings or {}).items() if a != "deleteAt"}, **({"deleteAt": at} if at else {})}; db.commit()
    leave(M.now_ms() + 86_400_000); assert client.get("/business-api/templates", headers=api(k)).status_code == 403      # asked to delete the account: already stopped
    leave(None); assert client.get("/business-api/templates", headers=api(k)).status_code == 200      # changed their mind
    with SessionLocal() as db:
        sql, p = _clear_sql("biz_api_keys", "created_by"); db.execute(text(sql), {"u": uid, **p})
        db.get(M.User, uid).suspended = True; db.commit()
        assert db.get(BizApiKey, k["id"]).created_by is None      # the row stays, the name goes
    assert client.get("/business-api/templates", headers=api(k)).status_code == 403
