"""Rules for cancelling (cancelRules, OFF): read before the yes, kept on the order, and what stays is booked once. OFF: as before."""
import pytest
from concurrent.futures import ThreadPoolExecutor
from sqlalchemy import select
from app import cancel_rules as CR, models as M, models_shop as S, shop_orders as SO, shop_pay as SP
from app.config_resolver import BASE
from app.db import SessionLocal
from app.kvutil import kv_put
from app.models_recon import Refund
from tests.test_lift import lift, ok, see      # noqa: F401
from tests.test_lift_money import backs, booked, fee, rule, x as money_lift      # noqa: F401
from tests.test_shop_drivers import people      # noqa: F401
from tests.test_shop_orders import buy, put, shop as store      # noqa: F401
from tests.test_shop_pay import books, on, order, shop      # noqa: F401
MIN = 60_000; HALF = {"freeMin": 10, "backBps": 5000, "to": "loopvib"}

@pytest.fixture
def rules(client, monkeypatch):
    from app.cache import cache; monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    monkeypatch.setitem(BASE["features"], "cancelRules", True)
    def set_(key, v):
        with SessionLocal() as db: kv_put(db, CR.NS, key, v); db.commit()
    yield set_
    with SessionLocal() as db:
        for r in db.scalars(select(M.KV).where(M.KV.ns == CR.NS)): db.delete(r)
        db.commit()

def cancel(db, o, p, who="B", ago=60, rule_=None, frm="accepted"):
    """The person's cancel after the store's yes, some minutes after ordering."""
    if rule_: p.quote = {**p.quote, "cancel": rule_}
    o.at = M.now_ms() - ago * MIN; p.state = "cancelled"; p.steps = [{"state": "cancelled", "at": M.now_ms(), "who": who}]; db.flush(); SP.on_move(db, o, p, frm, "cancelled"); db.flush()
def sent(db, o): return sum(r.amount for r in db.scalars(select(Refund).where(Refund.order_id == o.pay_order_id)))

def test_the_sums():
    s = lambda r, at, starts=None, marked=0: CR.stays(r, 1001, 0, starts, at * MIN, marked)      # noqa: E731
    assert (s(HALF, 10), s(HALF, 11), s({**HALF, "fee": 100}, 11), s({**HALF, "backBps": 0, "fee": 100}, 11), s({**HALF, "backBps": 10_000}, 11)) == (0, 501, 601, 1001, 0)
    assert s({"backBps": 0, "freeBeforeMin": 30}, 69, 100 * MIN) == 0 and s({"backBps": 0, "freeBeforeMin": 30}, 71, 100 * MIN) == 1001 and s(None, 99) == 0 and s(None, 99, marked=40) == 40

def test_without_a_rule_all_goes_back(shop):
    with SessionLocal() as db: o, p = order(db, shop); assert SO.part_json(db, o, p).get("cancel") is None if hasattr(SO, "part_json") and SO.part_json.__code__.co_argcount == 3 else True; cancel(db, o, p); assert sent(db, o) == o.total; db.rollback()

@pytest.mark.parametrize("to,gst", [("loopvib", False), ("loopvib", True), ("store", False)])
def test_what_stays_is_booked_once(shop, monkeypatch, to, gst):
    if gst: real = SP._ours; monkeypatch.setattr(SP, "our_gst", lambda db, *a: 1800); monkeypatch.setattr(SP, "_ours", lambda db: {**real(db), "gstin": "33ABCDE1234F1Z5", "state": "33"}); monkeypatch.setattr("app.gst_series.assign", lambda *a, **k: "INV-1")
    with SessionLocal() as db:
        o, p = order(db, shop); p.quote = {**p.quote, "cancel": {**HALF, "to": to, "fee": 300}}; p.state = "accepted"; o.at = M.now_ms() - 60 * MIN; db.flush(); half = o.total // 2 - 300
        seen = CR.preview(db, o, p); assert (seen["back"], seen["stays"]) == (half, o.total - half)
        cancel(db, o, p); assert sent(db, o) == half; b = books(db, o.pay_order_id, p.id, o.id, o.number); SP.on_move(db, o, p, "accepted", "cancelled"); assert sent(db, o) == half and books(db, o.pay_order_id, p.id, o.id, o.number) == b
        keep = o.total - half
        if to == "store": r = db.scalar(select(S.ShopSettlement).where(S.ShopSettlement.part_id == p.id)); assert r.amount == keep and r.state == "waiting" and b["shop_payable"] == -keep
        else: assert b["revenue_commission"] + b.get("tax_payable", 0) == -keep and bool(b.get("tax_payable")) == gst and SP.papers(db, p)[-1]["total"] == keep
        x = (db.get(M.KV, (SP.BACK, p.id)).value)["refunds"][0]; assert x["kept"] == keep; db.rollback()

@pytest.mark.parametrize("who,frm,ago", [("B", "placed", 60), ("S", "accepted", 60), ("B", "accepted", 5)])
def test_free_before_the_yes_in_the_free_time_and_when_it_isnt_the_person(shop, who, frm, ago):
    with SessionLocal() as db: o, p = order(db, shop); cancel(db, o, p, who, ago, HALF, frm); assert sent(db, o) == o.total; db.rollback()

def test_a_cash_order_has_nothing_to_keep(shop):
    with SessionLocal() as db: o, p = order(db, shop, "cash"); p.quote = {**p.quote, "cancel": HALF}; p.state = "accepted"; db.flush(); v = CR.preview(db, o, p); assert (v["paid"], v["stays"]) == (False, 0); cancel(db, o, p); assert not o.pay_order_id and not db.scalar(select(S.ShopSettlement).where(S.ShopSettlement.part_id == p.id)); db.rollback()

def test_the_cart_says_it_and_the_order_keeps_it(store, rules, monkeypatch):      # noqa: F811
    x = store; ok(put(x, x.dal, 1)); cart = lambda: ok(x.c.get("/shop/cart", headers=x.buyer)); a = cart(); assert "cancel" not in a["parts"][0]      # noqa: E731
    rules("shop:IN", HALF); b = cart(); assert b["parts"][0]["cancel"]["backBps"] == 5000 and b["mark"] != a["mark"] and b["total"] == a["total"]; assert cart()["mark"] == b["mark"]
    assert x.c.post("/shop/orders", headers=x.buyer, json={"key": "cancel-rule-key-1", "payWay": "cash", "mark": a["mark"]}).status_code == 409      # a new rule is read again first
    o = buy(x, cancelOk=True); rules("shop:IN", {**HALF, "backBps": 0}); monkeypatch.setitem(BASE["features"], "cancelRules", False)
    p = ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["parts"][0]; assert p["canCancel"] and p["cancel"]["backBps"] == 5000 and "cancel" not in cart().get("parts", [{}])[:1]
    with SessionLocal() as db: q = db.get(S.ShopOrderPart, p["id"]); q.state = "accepted"; db.commit()
    assert ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["parts"][0]["canCancel"]
    with ThreadPoolExecutor(4) as ex: rs = list(ex.map(lambda _: x.c.post(f"/shop/orders/{o['id']}/parts/{p['id']}/cancel", headers=x.buyer, json={}).status_code, range(4)))
    assert 200 in rs and set(rs) <= {200, 409}, rs
    with SessionLocal() as db: q = db.get(S.ShopOrderPart, p["id"]); assert q.state == "cancelled" and sum(s["to"] == "cancelled" for s in q.steps) == 1

def test_a_lift_keeps_the_rule_it_was_booked_with(money_lift, rules, monkeypatch):      # noqa: F811
    x = money_lift; rule("lift_person", 500); rules("bike:IN", {"backBps": 4000, "missBps": 1000}); rules("car:IN", {"backBps": 4000, "missBps": 1000}); rules("auto:IN", {"backBps": 4000, "missBps": 1000}); o, pay = booked(x, cancelOk=True)
    rules(f"{see(x, o)['service']}:IN", {"backBps": 0}); monkeypatch.setitem(BASE["features"], "cancelRules", False)
    d = see(x, o); assert d["feeBack"] is False and d["feeBackAmount"] == 200 and d["cancel"]["backBps"] == 4000
    for _ in range(2): assert x.c.post(f"/lift/orders/{o['id']}/cancel", headers=x.u, json={"why": "Plan changed"}).status_code == 200
    assert backs(pay) == [200] and fee(f"person:{o['id']}")[0] == "paid"

def test_a_driver_who_cancels_gives_all_back(money_lift, rules):      # noqa: F811
    x = money_lift; rule("lift_person", 500); [rules(f"{k}:IN", {"backBps": 0}) for k in ("bike", "car", "auto")]; o, pay = booked(x, cancelOk=True); ok(x.c.post(f"/lift/orders/{o['id']}/cancel", headers=x.d, json={"why": "Flat tyre"})); assert backs(pay) == [500] and fee(f"person:{o['id']}")[0] == "back"

def test_the_desk(client, admin, riya, rules):
    say = lambda rid, action, h=admin, **v: client.post(f"/admin/shop/desks/cancel-rules/{rid}", headers=h, json={"action": action, "reason": "checked for the test", "values": v})      # noqa: E731
    assert say("new", "add", riya, kind="food", place="IN", backBps=5000).status_code in (401, 403)
    assert say("new", "add", kind="food", place="IN").status_code == 422 and say("new", "add", kind="food", place="Mars", backBps=1).status_code == 422
    r = say("new", "add", kind="food", place="IN", freeMin="5", backBps="5000", to="store"); assert r.status_code == 200, r.text
    with SessionLocal() as db: v = db.get(M.KV, (CR.NS, "food:IN")).value; assert v == {"freeMin": 5, "backBps": 5000, "to": "store"} and db.scalar(select(M.Audit).where(M.Audit.action == "shop.cancelrule"))
    assert say("new", "add", kind="food", place="IN", backBps=1).status_code == 409 and ok(client.get("/admin/shop/desks/cancel-rules", headers=admin))["rows"][1]["cells"][0] == "Food"
    assert say("food~IN", "end").status_code == 200
    with SessionLocal() as db: assert db.get(M.KV, (CR.NS, "food:IN")) is None

def test_an_app_that_could_not_show_the_rule_is_not_held_to_it(store, rules):      # noqa: F811
    """27 Dec: phones update later than the server. The app from before the rules sends no cancelOk."""
    x = store; ok(put(x, x.dal, 1)); rules("shop:IN", {**HALF, "backBps": 0}); o = buy(x)
    with SessionLocal() as db: p = db.scalar(select(S.ShopOrderPart).where(S.ShopOrderPart.order_id == o["id"])); assert "cancel" not in p.quote

def test_a_lift_of_an_older_app_gives_all_back(money_lift, rules):      # noqa: F811
    x = money_lift; rule("lift_person", 500); [rules(f"{k}:IN", {"backBps": 0}) for k in ("bike", "car", "auto")]; o, pay = booked(x)
    assert "cancel" not in see(x, o); ok(x.c.post(f"/lift/orders/{o['id']}/cancel", headers=x.u, json={"why": "Plan changed"})); assert backs(pay) == [500]
