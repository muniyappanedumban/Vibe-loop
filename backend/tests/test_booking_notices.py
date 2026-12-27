"""Notices about bookings (booking_notices.py, bookingNotices OFF): the sentences of the shop, helpers and lifts are known, staff words and languages, ways, once, and one message to people with a booking."""
from concurrent.futures import ThreadPoolExecutor
import pytest
from sqlalchemy import delete, select
from app import account_notices as AN, booking_notices as BN, config_resolver as R, lift as LF, models as M, notice_words as NW, pay_notices as PN, shop_base as SB, shop_book as BK, shop_orders as OR
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_bookings_all import desk, me, ok, shop, staff      # noqa: F401
from tests.test_shop_orders import k      # noqa: F401

WHY = {"reason": "clearer words"}
def said(uid, route=None):
    with SessionLocal() as db: return [(n.title, n.body, n.params) for n in db.scalars(select(M.Notice).where(M.Notice.user_id == uid, *([M.Notice.route == route] if route else [])).order_by(M.Notice.at, M.Notice.id))]
def say(uid, *a, how=SB.tell):
    with SessionLocal() as db: how(db, uid, *a); db.commit()

@pytest.fixture
def on(client, monkeypatch):
    monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "bookingNotices", True); wipe()
    yield client
    wipe()

def wipe():
    with SessionLocal() as db:
        db.execute(delete(M.Notice).where(M.Notice.user_id == "u4")); db.execute(delete(M.KV).where(M.KV.ns.in_([NW.NS, PN.NS, PN.STAT])))
        if r := db.get(M.KV, ("appcfg", AN.CFG)): db.delete(r)
        db.commit()

def test_the_sentences_that_are_sent_are_known():
    for to, (title, line) in OR.SAY.items(): assert BN.known("ShopOrder", title, f"LV-ABCD-2345: Selvi Foods {line}" if to != "cancelled" else "LV-ABCD-2345 from Selvi Foods. Closed today"), to
    assert BN.known("ShopOrder", OR.SAY["refused"][0], "LV-ABCD-2345: Selvi Foods said no. No rice left")[1] == {"number": "LV-ABCD-2345", "store": "Selvi Foods", "reason": ". No rice left"}
    assert BN.known("ShopOrder", "Ready, come and collect", "LV-ABCD-2345: Selvi Foods has it ready at 4 Main Road. Show the code of the order")[0] == "order.ready"
    for to, t in BK.SAID.items(): assert to == "missed" or BN.known("ShopBookings", t.format(s="Ponni Mess"), "Table, 5 January")[1]["store"] == "Ponni Mess"
    for to, (a, _) in LF.SAY.items(): assert to == "not_there" or BN.known("LiftOrder", a, "LF-ABCD-2345: Salem to Erode"), to
    assert BN.known("LiftOrder", "The way changed", "Your driver takes another way") is None and BN.known("ShopTrack", "Leave it with a neighbour?", "Your driver asks.") is None and BN.known(None, "Packed", "") is None

def test_off_changes_nothing(client):
    assert BASE["features"]["bookingNotices"] is False and BASE["features"]["noticeLanguages"] is False; wipe()
    for _ in range(2): say("u4", "Order accepted", "LV-ABCD-2345: Selvi Foods is getting your order ready", "ShopOrder", "so_x")
    assert said("u4") == [("Order accepted", "LV-ABCD-2345: Selvi Foods is getting your order ready", {"id": "so_x"})] * 2; wipe()

def test_words_once_and_ways(on, admin):
    line = ("Order accepted", "LV-ABCD-2345: Selvi Foods is getting your order ready. Ten minutes", "ShopOrder", "so_x"); url = "/admin/notice-words/order.accepted"
    assert on.put(url, headers=admin, json={"title": "Selvi says yes", "body": "It is on.", **WHY}).status_code == 422      # the number would be lost
    ok(on.put(url, headers=admin, json={"title": "{store} says yes", "body": "Order {number}{reason}", **WHY})); say("u4", *line); say("u4", *line); say("u4", *line[:3], "so_y")
    got = said("u4"); assert [(t, b, p["id"]) for t, b, p in got] == [("Selvi Foods says yes", "Order LV-ABCD-2345. Ten minutes", i) for i in ("so_x", "so_y")] and "noPush" not in got[0][2]
    way = lambda key, code=200, **b: ok(on.put("/admin/notice-ways", headers=admin, json={"key": key, "push": True, "mail": False, **WHY, **b}), code)      # noqa: E731
    way("order.refused", 422, send=False); way("order.packed", send=False); say("u4", "Packed", "LV-ABCD-2345: Selvi Foods has packed your order", "ShopOrder", "so_x"); assert len(said("u4")) == 2
    way("order.cancelled", push=False, mail=True); say("u4", "Order cancelled", "LV-ABCD-2345 from Selvi Foods. Closed", "ShopOrder", "so_x"); assert said("u4")[-1][2]["noPush"] is True
    say("u4", "You left the shown way", "Look at the map", "LiftOrder", "lf_x"); say("u4", "You left the shown way", "Look at the map", "LiftOrder", "lf_x"); assert len(said("u4")) == 5      # not in the list: never held back

def test_mail_is_counted(on, monkeypatch):
    monkeypatch.setattr("app.signup_proof.says_proved", lambda db, u: True); monkeypatch.setattr("app.providers.smtp.config", lambda db: {"host": "x"}); monkeypatch.setattr("app.v2common.real_email", lambda e: "a@b.in"); out = []
    with SessionLocal() as db: db.merge(M.KV(ns="appcfg", key=AN.CFG, value={"order.cancelled": {"push": True, "mail": True}})); db.get(M.User, "u4").email = db.get(M.User, "u4").email or "u4@demo.vibeloop.app"; db.commit()
    say("u4", "Order cancelled", "LV-ABCD-2345 from Selvi Foods. Closed", "ShopOrder", "so_x")
    with SessionLocal() as db:
        assert PN.mailed(db)["waiting"] == 1 and PN.send_due(db, post=lambda cfg, **x: out.append(x) or {"ok": True}) == 1; m = PN.mailed(db); assert (m["sent"], m["lost"], m["waiting"]) == (1, 0, 0)
    assert out[0]["subject"] == "LoopVib: Order cancelled" and "Selvi Foods" in out[0]["body"]

def test_the_persons_language(on, admin, monkeypatch):
    url = "/admin/notice-words/order.delivered"; ta = {"title": "வந்துவிட்டது", "body": "{number}: {store}{reason}", "lang": "ta", **WHY}; line = ("Delivered", "LV-ABCD-2345: Selvi Foods delivered your order", "ShopOrder")
    assert on.put(url, headers=admin, json=ta).status_code == 409; monkeypatch.setitem(BASE["features"], "noticeLanguages", True); monkeypatch.setitem(BASE["features"], "languagePacks", True); ok(on.put(url, headers=admin, json=ta)); assert on.put(url, headers=admin, json={**ta, "lang": "xx"}).status_code == 422
    with SessionLocal() as db: u = db.get(M.User, "u4"); was = u.settings; u.settings = {**(was or {}), "lang": "ta"}; db.commit()
    try:
        monkeypatch.setattr(R, "language_on", lambda db, lang: False); say("u4", *line, "so_1"); monkeypatch.setattr(R, "language_on", lambda db, lang: lang == "ta"); say("u4", *line, "so_2")
        assert [t for t, _, _ in said("u4")] == ["Delivered", "வந்துவிட்டது"]
        ok(on.put(url, headers=admin, json={"title": "It is there", "body": "{number}: {store}{reason}", **WHY})); row = lambda: next(i for i in on.get("/admin/notice-words", headers=admin).json()["items"] if i["key"] == "order.delivered")      # noqa: E731
        assert row()["langs"]["ta"]["title"] == "வந்துவிட்டது" and row()["changed"]; ok(on.delete(url + "?reason=undo", headers=admin)); assert "ta" in row()["langs"] and not row()["changed"]
        ok(on.delete(url + "?reason=undo&lang=ta", headers=admin)); assert row()["langs"] == {}; say("u4", *line, "so_3"); assert said("u4")[-1][0] == "Delivered"
    finally:
        with SessionLocal() as db: db.get(M.User, "u4").settings = was; db.commit()

def test_tell_people_with_a_booking(desk, monkeypatch):      # noqa: F811
    x = desk; url = "/admin/bookings/tell?q=ponni"; b = {"key": k() + "abcdefgh", "title": "Ponni Mess is closed today", "body": "Water in the street. Your table is not lost, choose another day.", "people": 1, **WHY}
    assert x.c.get(url, headers=x.admin).status_code == 404 and x.c.post(url, headers=x.admin, json=b).status_code == 404; monkeypatch.setitem(BASE["features"], "bookingNotices", True)
    assert ok(x.c.get(url, headers=x.admin))["people"] == 1 and x.c.get(url + "&word=cancelled", headers=x.admin).status_code == 422 and x.c.post(url, headers=x.admin, json={**b, "people": 3}).status_code == 409
    undo = staff(me(x.c, x.seller), ["shop_stores.read"])      # may look, not write
    try: assert x.c.post(url, headers=x.seller, json=b).status_code == 403
    finally: undo()
    before = len(said(x.bid, "ShopBookings"))
    with ThreadPoolExecutor(2) as two: got = [f.result().json() for f in [two.submit(x.c.post, url, headers=x.admin, json=b) for _ in range(2)]]
    assert sorted(g["told"] for g in got) == [0, 1]; new = said(x.bid, "ShopBookings")[before:]; assert [(t, p) for t, _, p in new] == [(b["title"], {"id": x.table, "staff": True})]
    assert x.c.post(url, headers=x.buyer, json=b).status_code == 403
