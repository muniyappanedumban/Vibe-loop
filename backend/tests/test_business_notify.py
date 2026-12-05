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

def _post(client, riya, text, run=False):
    r = client.post("/org/updates", headers=riya, json={"text": text}); assert r.status_code == 200, r.text
    if run:
        from app.business_notify import send_due
        with SessionLocal() as db:
            db.query(M.KV).filter(M.KV.ns == "biz_notify_day").delete(); db.commit(); send_due(db)


def test_updates_need_switch_consent_adult_no_block(client, admin, riya):
    oid = verified_employer(client, admin, riya)
    set_features(client, admin, businessBuzz=True)
    u1, u2 = login(client, "u1@demo.vibeloop.app"), login(client, "u2@demo.vibeloop.app")
    a, b = _uid(client, u1), _uid(client, u2)
    with SessionLocal() as db:
        for x in (a, b): db.add(M.Edge(user_id=x, kind="bizfollow", target=oid))
        db.commit()
    _set(a, activity={"biz_update": True}); _set(b, activity={"biz_update": True})
    _post(client, riya, "Switch is off so nobody hears", run=True)
    assert _notices(a, "biz_update") == 0                                         # OFF: no notice
    set_features(client, admin, bizNotifyUpdates=True)
    _set(b, activity={})                                                          # never said yes
    _post(client, riya, "Grand opening this Sunday", run=True)
    assert _notices(a, "biz_update") == 1 and _notices(b, "biz_update") == 0
    _post(client, riya, "Second update the same day", run=True)
    assert _notices(a, "biz_update") == 1                                         # one a day per business per person, even past the day lock
    with SessionLocal() as db: db.query(M.Notice).filter(M.Notice.kind == "biz_update").delete(); db.commit()
    _set(a, activity={"biz_update": False})                                       # said no again
    _post(client, riya, "Turned off by the person", run=True)
    assert _notices(a, "biz_update") == 0
    _set(a, activity={"biz_update": True}, teen=True)                             # under 18
    _post(client, riya, "Minors never hear this", run=True)
    assert _notices(a, "biz_update") == 0
    _set(a, teen=False)
    with SessionLocal() as db:
        db.add(M.Edge(user_id=a, kind="block", target=_uid(client, riya))); db.query(M.KV).filter(M.KV.ns == "biz_update").delete(); db.commit()   # the 5-a-day limit
    _post(client, riya, "Blocked people never hear", run=True)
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


def test_order_notices_with_a_fake_order(client, admin, riya):
    from app.business_notify import order_event
    u1 = login(client, "u1@demo.vibeloop.app"); buyer, shop = _uid(client, u1), _uid(client, riya)
    def row(**kw):
        with SessionLocal() as db:
            db.merge(M.KV(ns="bizorder", key="bo_t", value={"id": "bo_t", "shop": shop, "buyer": buyer, "conv": None, "items": [], "total": 100, "status": "new", "at": 1, **kw})); db.commit()
    def ev(e):
        with SessionLocal() as db: n = order_event(db, e, shop, buyer, "bo_t"); db.commit(); return n      # the caller commits
    row()
    assert ev("new") == 0 and _notices(shop, "biz_order") == 0                    # OFF: no notice
    set_features(client, admin, bizNotifyOrders=True)
    assert ev("new") == 1 and _notices(shop, "biz_order") == 1                    # new: to the shop
    assert ev("accepted") == 1 and ev("ready") == 1 and ev("done") == 1 and _notices(buyer, "biz_order") == 3
    row(by=buyer); assert ev("cancelled") == 1 and _notices(shop, "biz_order") == 2      # the buyer cancelled: the shop is told
    row(by=shop); assert ev("cancelled") == 1 and _notices(buyer, "biz_order") == 4      # the shop cancelled: the buyer is told
    assert ev("nonsense") == 0
    _set(buyer, activity={"biz_order": False})
    assert ev("done") == 0                                                        # the person turned it off
    _set(buyer, activity={})
    with SessionLocal() as db: db.add(M.Edge(user_id=buyer, kind="block", target=shop)); db.commit()
    assert ev("ready") == 0                                                       # block
    with SessionLocal() as db: assert order_event(db, "new", shop, buyer, None) == 0   # never raises


def test_fan_out_pages_through_everyone(client, admin, riya, monkeypatch):
    from app import business_notify as BN
    oid = verified_employer(client, admin, riya)
    set_features(client, admin, businessBuzz=True, bizNotifyUpdates=True)
    monkeypatch.setattr(BN, "PAGE", 2)
    ids = [_uid(client, login(client, f"u{i}@demo.vibeloop.app")) for i in (1, 2, 3, 4)]
    with SessionLocal() as db:
        for k, x in enumerate(ids): db.add(M.Edge(user_id=x, kind="bizfollow", target=oid, at=1000 + k))
        db.commit()
    for x in ids: _set(x, activity={"biz_update": True})
    _set(ids[3], teen=True)
    with SessionLocal() as db: u = db.get(M.User, ids[2]); u.profile = {k: v for k, v in (u.profile or {}).items() if k != "birthDate"}; db.commit()   # age unknown
    _post(client, riya, "Paged to every follower")
    assert all(_notices(x, "biz_update") == 0 for x in ids)                       # the request only queues
    with SessionLocal() as db: assert BN.send_due(db) == 2
    assert [_notices(x, "biz_update") for x in ids] == [1, 1, 0, 0]               # known adults only
    _post(client, riya, "A second one the same day")
    with SessionLocal() as db: assert BN.send_due(db) == 0                        # one a day per business (day lock)


def test_order_event_failure_leaves_the_callers_change(client, monkeypatch):
    from app import business_notify as BN
    def boom(db, *a):
        db.add(M.Notice(user_id="usr_riya", kind="biz_order", title="half")); db.flush(); raise RuntimeError("x")
    monkeypatch.setattr(BN, "_order_event", boom)
    with SessionLocal() as db:
        db.add(M.KV(ns="callers_own", key="k1", value={"v": 1}))
        assert BN.order_event(db, "new", "usr_riya", "usr_riya", "bo_x") == 0      # never raises
        assert db.get(M.KV, ("callers_own", "k1")) is not None                      # the caller's change is intact
        with SessionLocal() as other: assert other.get(M.KV, ("callers_own", "k1")) is None   # and not committed
        assert db.query(M.Notice).filter(M.Notice.title == "half").count() == 0     # only the notice was undone
        db.rollback()
