"""R163 business chat tools: each part OFF until switched on; automatic replies once, only for a business, only in 1:1 chats."""
import pytest
from sqlalchemy import select
from app import biz_tools as B, models as M
from app.config_resolver import BASE
from app.db import SessionLocal
from app.routes_chat import open_dm
from tests.conftest import login
from tests.test_adworks import business, on as ads_on
pytestmark = pytest.mark.usefixtures("dated")


def parts(monkeypatch, *keys):
    from app.cache import cache
    for k in keys or B.PARTS: monkeypatch.setitem(BASE["features"], k, True)
    cache.clear()

def chat(a, b):
    with SessionLocal() as db: c = open_dm(db, db.get(M.User, a), db.get(M.User, b)); db.commit(); return c.id

def autos(cid):
    with SessionLocal() as db: return [m.meta["auto"] for m in db.scalars(select(M.ChatMsg).where(M.ChatMsg.conv_id == cid).order_by(M.ChatMsg.at)) if (m.meta or {}).get("auto")]


def test_off_by_default_and_business_only(client, admin, riya):
    assert client.get("/me/biz-tools", headers=riya).status_code == 404
    u1 = login(client, "u1@demo.vibeloop.app"); cid = chat("u1", "usr_riya")
    client.post(f"/conv/{cid}/messages", headers=u1, json={"text": "hi"}); assert autos(cid) == []


def test_greeting_and_away_once(client, admin, riya, monkeypatch):
    ads_on(client, admin); business(client, admin, riya); parts(monkeypatch)
    u1 = login(client, "u5@demo.vibeloop.app")      # no earlier chat with riya in the seed: a first message
    r = client.put("/me/biz-tools", headers=riya, json={"greeting": {"on": True, "text": "Namaste! We reply within the hour."},
                                                        "away": {"on": True, "text": "We're closed now, back at 9.", "days": [], "from": "09:00", "to": "19:00"}})
    assert r.status_code == 200, r.text; assert r.json()["greeting"]["on"]
    cid = chat("u5", "usr_riya")
    assert client.post(f"/conv/{cid}/messages", headers=u1, json={"text": "hi"}).status_code == 200
    with SessionLocal() as db:      # a stranger's chat is a message request until accepted: accepted here, as the business would
        from app.routes_chat import set_state
        c = db.get(M.Conv, cid); set_state(c, "u5", request=False); set_state(c, "usr_riya", request=False); db.commit()
    for t in ("price?", "hello"): assert client.post(f"/conv/{cid}/messages", headers=u1, json={"text": t}).status_code == 200
    assert autos(cid) == ["greeting", "away"]                  # the first message: a greeting; closed every day: one away reply a day
    client.post(f"/conv/{cid}/messages", headers=riya, json={"text": "Sure, ₹499"}); assert autos(cid) == ["greeting", "away"]      # the business itself never gets one


def test_not_a_business_gets_nothing(client, riya, monkeypatch):
    parts(monkeypatch)
    assert client.get("/me/biz-tools", headers=riya).status_code == 403
    u1 = login(client, "u1@demo.vibeloop.app"); cid = chat("u1", "usr_riya")
    client.post(f"/conv/{cid}/messages", headers=u1, json={"text": "hi"}); assert autos(cid) == []


def test_labels_replies_stats(client, admin, riya, monkeypatch):
    ads_on(client, admin); business(client, admin, riya)
    assert client.put("/me/biz-tools", headers=riya, json={"labels": [{"id": "paid", "name": "Paid"}]}).status_code == 404     # all parts off
    parts(monkeypatch, "bizLabels", "bizReplies", "bizStats")
    assert client.put("/me/biz-tools", headers=riya, json={"greeting": {"on": True, "text": "x"}}).status_code == 404               # that part is off
    assert client.put("/me/biz-tools", headers=riya, json={"labels": [{"id": "paid", "name": "Paid"}, {"id": "paid", "name": "Again"}]}).status_code == 400
    j = client.put("/me/biz-tools", headers=riya, json={"labels": [{"id": "paid", "name": "Paid", "color": "#16A34A"}], "replies": [{"short": "thanks", "text": "Thank you for your order!"}]}).json()
    assert j["labels"][0]["id"] == "paid" and j["replies"][0]["short"] == "thanks"
    u1 = login(client, "u1@demo.vibeloop.app"); cid = chat("u1", "usr_riya")
    before = client.get("/me/biz-tools/stats?days=7", headers=riya).json()
    client.post(f"/conv/{cid}/messages", headers=u1, json={"text": "order please"}); client.post(f"/conv/{cid}/messages", headers=riya, json={"text": "Done"})
    assert client.put(f"/conv/{cid}/biz-labels", headers=riya, json={"labels": ["nope"]}).status_code == 400
    assert client.put(f"/conv/{cid}/biz-labels", headers=riya, json={"labels": ["paid"]}).json()["labels"] == ["paid"]
    assert client.put(f"/conv/{cid}/biz-labels", headers=u1, json={"labels": []}).status_code in (403, 404)                    # not a business
    s = client.get("/me/biz-tools/stats?days=7", headers=riya).json()
    assert (s["received"], s["sent"]) == (before["received"] + 1, before["sent"] + 1) and s["answered"] >= 1      # the seed's own chats with riya count too
    assert client.get("/me/biz-tools/stats?days=3", headers=riya).status_code == 422


def test_open_hours_over_midnight():
    a = {"days": [0, 1, 2, 3, 4, 5, 6], "from": "22:00", "to": "06:00"}
    import datetime as dt
    at = lambda h: int(dt.datetime(2026, 12, 7, h, 0, tzinfo=B.IST).timestamp() * 1000)
    assert B._open_now(a, at(23)) and B._open_now(a, at(3)) and not B._open_now(a, at(12))


def test_broadcast_only_to_who_said_yes(client, admin, riya, monkeypatch):
    ads_on(client, admin); business(client, admin, riya); parts(monkeypatch, "bizBroadcast")
    u1, u2 = login(client, "u1@demo.vibeloop.app"), login(client, "u2@demo.vibeloop.app")
    assert client.put("/me/broadcast-lists/offers", headers=riya, json={"name": "Offers", "members": ["u1"]}).status_code == 409      # u1 never said yes
    assert client.put("/businesses/usr_riya/broadcasts", headers=u1, json={"on": True}).status_code == 200
    assert client.put("/me/broadcast-lists/offers", headers=riya, json={"name": "Offers", "members": ["u1"]}).status_code == 200
    assert client.post("/me/broadcast-lists/offers/send", headers=riya, json={"text": "Diwali sale: 20% off"}).json()["sent"] == 1
    client.put("/businesses/usr_riya/broadcasts", headers=u1, json={"on": False})                                                     # a no, at any time
    assert client.post("/me/broadcast-lists/offers/send", headers=riya, json={"text": "Last day"}).json()["sent"] == 0
    assert client.post("/me/broadcast-lists/offers/send", headers=riya, json={"text": "Again"}).status_code == 429                    # 2 a day
    assert client.get("/me/broadcast-lists", headers=u2).status_code == 403


def test_catalogue_cart_and_order_in_chat(client, admin, riya, monkeypatch):
    ads_on(client, admin); business(client, admin, riya)
    client.put("/admin/money/settings", json={"store": True}, headers=admin)
    shoe = {"title": "Kolhapuri chappal", "price": 89900, "kind": "physical", "stock": 2}
    assert client.post("/store/products", headers=riya, json=shoe).status_code == 400                     # OFF: still no physical items
    parts(monkeypatch, "bizCatalog")
    pid = client.post("/store/products", headers=riya, json=shoe).json()["id"]
    u1 = login(client, "u1@demo.vibeloop.app")
    assert client.post("/store/products", headers=u1, json=shoe).status_code == 400                       # not a business
    assert client.post("/store/orders", headers=u1, json={"productId": pid}).status_code == 409           # never paid online
    assert [x["id"] for x in client.get("/businesses/usr_riya/catalogue", headers=u1).json()] == [pid]
    assert client.put("/businesses/usr_riya/cart", headers=u1, json={"items": [{"productId": pid, "qty": 3}]}).status_code == 200
    assert client.post("/businesses/usr_riya/cart/order", headers=u1).status_code == 409                  # only 2 left
    c = client.put("/businesses/usr_riya/cart", headers=u1, json={"items": [{"productId": pid, "qty": 2}]}).json(); assert c["total"] == 179800
    o = client.post("/businesses/usr_riya/cart/order", headers=u1).json(); assert o["total"] == 179800
    assert client.get("/businesses/usr_riya/cart", headers=u1).json()["items"] == []
    msgs = client.get(f"/conv/{o['convId']}/messages", headers=riya).json()
    got = msgs["messages"] if isinstance(msgs, dict) else msgs
    assert any((m.get("ref") or {}).get("order", {}).get("total") == 179800 for m in got)
    assert client.post(f"/conv/{o['convId']}/catalogue-card", headers=riya, json={"productId": pid}).json()["ref"]["catalogue"]["id"] == pid
    assert client.post(f"/conv/{o['convId']}/catalogue-card", headers=u1, json={"productId": pid}).status_code == 403


def test_a_shop_asks_for_payment_in_the_chat(client, admin, riya, monkeypatch):
    from tests.test_earn import fake_provider, pay  # noqa: F401
    from app.providers import razorpay
    monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: {"ref": "pl_" + k["order_id"], "url": "https://rzp.example/" + k["order_id"]})
    ads_on(client, admin); business(client, admin, riya); client.post("/admin/commission/defaults", headers=admin)
    u1 = login(client, "u1@demo.vibeloop.app"); cid = chat("u1", "usr_riya")
    assert client.post(f"/conv/{cid}/pay-request", headers=riya, json={"amount": 49900}).status_code == 404          # OFF
    parts(monkeypatch, "bizPay", "bizCatalog")
    assert client.post(f"/conv/{cid}/pay-request", headers=u1, json={"amount": 49900}).status_code == 403           # not a business
    rid = client.post(f"/conv/{cid}/pay-request", headers=riya, json={"amount": 49900, "note": "2 chappals"}).json()["ref"]["payRequest"]["id"]
    assert client.post(f"/pay-requests/{rid}/pay", headers=riya).status_code == 404                                    # only the customer pays
    o = client.post(f"/pay-requests/{rid}/pay", headers=u1).json(); assert o["orderId"]
    pay(o["orderId"]); pay(o["orderId"])
    with SessionLocal() as db:
        assert db.get(M.KV, ("bizpay", rid)).value["status"] == "paid" and db.get(M.Order, o["orderId"]).status == "paid"
        assert len([m for m in db.scalars(select(M.ChatMsg).where(M.ChatMsg.conv_id == cid)) if (m.meta or {}).get("auto") == "paid"]) == 1
    assert client.post(f"/pay-requests/{rid}/pay", headers=u1).status_code == 409


def test_a_broadcast_to_many_does_not_restrict_the_business(client, admin, riya, monkeypatch):
    """The 'same text to many chats' spam rule (spam.bulkSameText, 8) doesn't count a broadcast: its own daily cap does (vibeloop2)."""
    ads_on(client, admin); business(client, admin, riya); parts(monkeypatch, "bizBroadcast")
    people = ["u1", "u2", "u3", "u4", "u5", "u6", "m1", "m2", "m3"]
    for p in people:
        with SessionLocal() as db: e = db.get(M.User, p).email
        assert client.put("/businesses/usr_riya/broadcasts", headers=login(client, e), json={"on": True}).status_code == 200
    assert client.put("/me/broadcast-lists/all", headers=riya, json={"name": "All", "members": people}).status_code == 200
    assert client.post("/me/broadcast-lists/all/send", headers=riya, json={"text": "New stock of Darjeeling tea is in"}).json()["sent"] == len(people)
    with SessionLocal() as db: assert not (db.get(M.User, "usr_riya").settings or {}).get("restrictedUntil")


def test_an_encrypted_message_gets_the_away_reply_too(client, admin, riya, monkeypatch):
    """The server can't read a sealed message and needn't: the reply depends only on a message arriving (journey C on joined-c2)."""
    ads_on(client, admin); business(client, admin, riya); parts(monkeypatch, "bizAway")
    client.put("/me/biz-tools", headers=riya, json={"away": {"on": True, "text": "We're closed now.", "days": [], "from": "09:00", "to": "19:00"}})
    cid = chat("u5", "usr_riya")
    with SessionLocal() as db:
        c = db.get(M.Conv, cid); u = db.get(M.User, "u5")
        m = M.ChatMsg(conv_id=cid, sender="u5", kind="text", text="[encrypted]", enc={"v": 3, "megolm": {"x": 1}}); db.add(m); db.commit()
        B.after_message(db, c, m, u)
    assert autos(cid) == ["away"]


def test_an_order_has_steps_the_shop_runs(client, admin, riya, monkeypatch):
    ads_on(client, admin); business(client, admin, riya); client.put("/admin/money/settings", json={"store": True}, headers=admin)
    parts(monkeypatch, "bizCatalog")
    pid = client.post("/store/products", headers=riya, json={"title": "Kolhapuri chappal", "price": 89900, "kind": "physical", "stock": 5}).json()["id"]
    u1 = login(client, "u1@demo.vibeloop.app")
    client.put("/businesses/usr_riya/cart", headers=u1, json={"items": [{"productId": pid, "qty": 1}]})
    oid = client.post("/businesses/usr_riya/cart/order", headers=u1).json()["orderId"]
    st = lambda h, s: client.post(f"/biz-orders/{oid}/status", headers=h, json={"status": s}).status_code      # noqa: E731
    assert st(u1, "ready") == 409 and st(riya, "done") == 409                   # the buyer can't run it; the shop can't skip steps
    assert st(riya, "accepted") == 200 and st(riya, "ready") == 200
    assert st(u1, "cancelled") == 409                                              # too late for the buyer
    assert st(riya, "done") == 200 and st(login(client, "u2@demo.vibeloop.app"), "cancelled") == 404


def test_a_buyer_who_leaves_leaves_the_order_but_the_shop_keeps_its_record():
    """vibeloop8's LOW: the order row isn't the buyer's to take away; it loses the buyer (id, chat) and keeps the sale for the shop."""
    from app import erase_extra as E
    from app.db import SessionLocal
    from app import models as M
    with SessionLocal() as db:
        db.merge(M.KV(ns="bizorder", key="bo_leave", value={"id": "bo_leave", "shop": "adv_x", "buyer": "u7", "owner": "u7", "conv": "cv_x", "items": [{"id": "i1", "qty": 1}], "total": 500, "status": "done", "at": 1}))
        db.merge(M.KV(ns="bizorder", key="bo_other", value={"id": "bo_other", "shop": "adv_x", "buyer": "u8", "owner": "u8", "conv": "cv_y", "items": [], "total": 100, "status": "new", "at": 2}))
        db.commit()
        E._biz_orders(db, "u7"); db.commit()
        v = db.get(M.KV, ("bizorder", "bo_leave")).value
        assert v["buyer"] is None and v["owner"] is None and v["conv"] is None and v["buyerLeft"] is True
        assert v["items"] == [{"id": "i1", "qty": 1}] and v["total"] == 500 and v["shop"] == "adv_x"
        assert db.get(M.KV, ("bizorder", "bo_other")).value["buyer"] == "u8"      # somebody else's order is untouched
