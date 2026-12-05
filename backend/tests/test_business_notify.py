"""R169 section 11 (vibeloop7): business notifications with consent. Switches OFF, the person's own yes, quiet hours, minors, blocks."""
import time, types
import pytest
from app import models as M, push
from app.db import SessionLocal
from app.config_resolver import BASE
from tests.conftest import login
from tests.test_hiring import verified_employer
from tests.test_v5 import set_features
pytestmark = pytest.mark.usefixtures("dated")


def _uid(client, h): return client.get("/me", headers=h).json()["id"]

def _notices(uid, kind):
    with SessionLocal() as db: return db.query(M.Notice).filter(M.Notice.user_id == uid, M.Notice.kind == kind).count()

def _set(uid, **kw):
    with SessionLocal() as db:
        u = db.get(M.User, uid)
        for k, v in kw.items():
            if k == "activity": u.settings = {**(u.settings or {}), "activity": v}
            elif k == "teen": u.profile = {**(u.profile or {}), "teen": v}
        db.commit()

def _post(client, riya, text):
    r = client.post("/org/updates", headers=riya, json={"text": text}); assert r.status_code == 200, r.text


def test_updates_need_switch_consent_adult_no_block(client, admin, riya):
    oid = verified_employer(client, admin, riya)
    set_features(client, admin, businessBuzz=True)
    u1, u2 = login(client, "u1@demo.vibeloop.app"), login(client, "u2@demo.vibeloop.app")
    a, b = _uid(client, u1), _uid(client, u2)
    with SessionLocal() as db:
        for x in (a, b): db.add(M.Edge(user_id=x, kind="bizfollow", target=oid))
        db.commit()
    _set(a, activity={"biz_update": True}); _set(b, activity={"biz_update": True})
    _post(client, riya, "Switch is off so nobody hears")
    assert _notices(a, "biz_update") == 0                                         # OFF: no notice
    set_features(client, admin, bizNotifyUpdates=True)
    _set(b, activity={})                                                          # never said yes
    _post(client, riya, "Grand opening this Sunday")
    assert _notices(a, "biz_update") == 1 and _notices(b, "biz_update") == 0
    _post(client, riya, "Second update the same day")
    assert _notices(a, "biz_update") == 1                                         # one a day per business
    with SessionLocal() as db: db.query(M.Notice).filter(M.Notice.kind == "biz_update").delete(); db.commit()
    _set(a, activity={"biz_update": False})                                       # said no again
    _post(client, riya, "Turned off by the person")
    assert _notices(a, "biz_update") == 0
    _set(a, activity={"biz_update": True}, teen=True)                             # under 18
    _post(client, riya, "Minors never hear this")
    assert _notices(a, "biz_update") == 0
    _set(a, teen=False)
    with SessionLocal() as db:
        db.add(M.Edge(user_id=a, kind="block", target=_uid(client, riya))); db.query(M.KV).filter(M.KV.ns == "biz_update").delete(); db.commit()   # the 5-a-day limit
    _post(client, riya, "Blocked people never hear")
    assert _notices(a, "biz_update") == 0


def test_types_list_and_minor_refused(client, admin, monkeypatch):
    u1 = login(client, "u1@demo.vibeloop.app")
    kinds = lambda: {k["kind"]: k["on"] for c in client.get("/me/notification-types", headers=u1).json()["categories"].values() for k in c}
    assert "biz_update" not in kinds()                                            # switch off: not listed
    set_features(client, admin, bizNotifyUpdates=True)
    assert kinds()["biz_update"] is False                                         # listed, starts off (consent)
    assert client.put("/me/notification-types", headers=u1, json={"types": {"biz_update": True}}).status_code == 200
    assert kinds()["biz_update"] is True
    _set(_uid(client, u1), teen=True)
    assert "biz_update" not in kinds()
    assert client.put("/me/notification-types", headers=u1, json={"types": {"biz_update": True}}).status_code == 403


def test_quiet_hours_hold_the_push(client, monkeypatch):
    u1 = login(client, "u1@demo.vibeloop.app"); a = _uid(client, u1)
    held = []
    from app import session_end, notif_rules
    monkeypatch.setattr(session_end, "live", lambda db, u: [types.SimpleNamespace(token="ExponentPushToken[t]", provider="expo", platform="android")])
    monkeypatch.setattr(push, "in_quiet_hours", lambda s, now=None: True)
    monkeypatch.setattr(notif_rules, "hold_for_quiet", lambda db, u, kind, title: held.append(kind))
    sent = []; monkeypatch.setattr(push.httpx, "post", lambda *x, **k: sent.append(1))
    push._send(a, "biz_update", "Shop: news", "text", {"route": "CompanyPage"}, module="social")
    assert held == ["biz_update"] and not sent


def test_enquiry_reply(client, admin, riya):
    oid = verified_employer(client, admin, riya)
    u1 = login(client, "u1@demo.vibeloop.app"); a = _uid(client, u1)
    def ask():
        e = client.post(f"/companies/{oid}/enquiries", headers=u1, json={"subject": "Bulk order question", "message": "Do you deliver to Chennai?", "topic": "sales"})
        assert e.status_code == 200, e.text
        assert client.post(f"/org/enquiries/{e.json()['id']}", headers=riya, json={"status": "replied"}).status_code == 200
    ask(); assert _notices(a, "biz_reply") == 0 and _notices(a, "system") >= 1    # OFF: the older notice, as before
    set_features(client, admin, bizNotifyReply=True)
    with SessionLocal() as db: db.query(M.KV).filter(M.KV.ns == "org_enquiry").delete(); db.commit()
    ask(); assert _notices(a, "biz_reply") == 1
    _set(a, activity={"biz_reply": False})
    with SessionLocal() as db: db.query(M.KV).filter(M.KV.ns == "org_enquiry").delete(); db.commit()
    ask(); assert _notices(a, "biz_reply") == 1                                   # turned off by the person
