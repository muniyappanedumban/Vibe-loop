"""An online order that got smaller before it left the store: a loose product weighed lighter, a line taken out, or both. Every paisa of what was paid is with the buyer, the store, LoopVib or the tax."""
import pytest
from sqlalchemy import func, select
from app import models as M, models_shop as S, shop_money as MO, shop_orders as OR, shop_pay as SP
from app.config_resolver import BASE
from app.db import SessionLocal
from app.journal import JournalEntry as E, JournalLine as L
from app.kvutil import kv_put
from tests.test_platform_gst import rules      # noqa: F401
from tests.test_shop_orders import buy, do, ok, photo, put, shop as market, x_add      # noqa: F401

FEES = [{"id": "s", "kind": "sale_fee", "bps": 1000, "gstBps": 1800}, {"id": "b", "kind": "buyer_fee", "amount": 500, "gstBps": 1800}, {"id": "p", "kind": "packing", "amount": 300}, {"id": "d", "kind": "delivery", "amount": 2500, "gstBps": 1800}]
OFF = [{"by": "store", "bps": 1000, "scope": {}}]

@pytest.fixture
def paid(market, rules, monkeypatch):
    """One paid online order: 2 bags of loose lentils of 1 kg (Rs 80 each) and 3 of rice (Rs 50 each)."""
    x = market
    for p in ("shopUpi", "orderSplit", "shopWeighed", "shopOffers"): monkeypatch.setitem(BASE["features"], p, True)
    monkeypatch.setitem(OR.PAY, "upi", lambda db, u, o: {"test": True}); monkeypatch.setattr("app.shop_base.fee_rules", lambda db: [{**r, "on": True, "from": 0} for r in FEES])
    def go(offers=(), ours=False):
        with SessionLocal() as db: db.add_all([S.ShopOffer(store_id=x.sid, name="Ten off", rule=dict(o), state="live", from_at=1) for o in offers]); db.commit()
        if ours: rules(platformPays={"food": {"on": True, "bps": 500, "kinds": ["grocery"]}})
        with SessionLocal() as db: db.get(S.ShopItem, x.dal).grams = 1000; db.commit()
        ok(put(x, x.dal, 2)); ok(put(x, x.rice, 3)); o = buy(x, payWay="upi")
        with SessionLocal() as db:
            so = db.get(S.ShopOrder, o["id"]); m = M.Order(user_id=so.buyer_id, kind="shop_order", ref_id=so.id, amount=so.total, provider="sandbox", provider_ref="sbx_" + so.id, test_mode=False, status="paid", paid_at=M.now_ms()); db.add(m); db.flush(); so.pay_order_id = m.id
            SP.post(db, "shop_order", [("gateway_clearing", None, so.total), (SP.HELD, None, -so.total)], f"shoporder:{m.id}", m.id); assert OR.paid(db, so.id, m.id); db.commit(); pay, total = m.id, so.total
        part = ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["parts"][0]; pid = part["id"]; line = {l["productId"]: l["id"] for l in part["lines"]}; do(x, pid, "accept")
        def weigh(): return ok(x.c.post(f"/shop/stores/{x.sid}/parts/{pid}/lines/{line[x.dal]}/weighed", headers=x.seller, json={"grams": 1700}))["back"]
        def cut(): return ok(x.c.post(f"/shop/stores/{x.sid}/parts/{pid}/lines/{line[x.rice]}/cancel", headers=x.seller, json={"qty": 1, "why": "Sold out"}))["paise"]
        def pack(): do(x, pid, "packed", media=[photo(x.c, x.seller)])
        def bring(): code = ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["parts"][0]["doorCode"]; do(x, pid, "picked_up"); do(x, pid, "delivered", code=code)
        class T: pass
        t = T(); t.x, t.oid, t.pid, t.pay, t.total, t.weigh, t.cut, t.pack, t.bring, t.rice = x, o["id"], pid, pay, total, weigh, cut, pack, bring, line[x.rice]; return t
    return go

def every_paisa(t):
    """(back to the buyer, to the store): with our fees and the tax they are what was paid, in the settlement and in the books, and the papers say what is left."""
    from app.models_recon import Refund
    from app.routes_recon import finalize
    with SessionLocal() as db:
        o, p = db.get(S.ShopOrder, t.oid), db.get(S.ShopOrderPart, t.pid); r = db.scalar(select(S.ShopSettlement).where(S.ShopSettlement.part_id == t.pid)); rows = list(db.scalars(select(Refund).where(Refund.order_id == t.pay))); back = sum(x.amount for x in rows)
        times = r.sums["times"]; before = r.amount; SP.settle(db, o, p); SP.settle(db, o, p); assert r.amount == before      # again and again pays once
        for x in rows: finalize(db, x, "processed", f"bank-{x.id}", "test")
        db.flush(); ids = [t.pay, t.pid, t.oid, *[x.id for x in rows]]; b = {a: int(n) for a, n in db.execute(select(L.account, func.sum(L.amount)).join(E, E.id == L.entry_id).where(E.ref.in_(ids)).group_by(L.account))}
        fee = SP._fee(o)["amount"]; s = r.sums; out = (back, s["toStore"], times); got = back + s["toStore"] + s["fee"] + s["tcs"] + s["tds"] + s.get("gstByUs", 0) + s["forCarrying"] + fee
        papers = sum(d["total"] * (-1 if d["kind"] == "credit" else 1) for d in SP.papers(db, p)); db.rollback()
        assert (got, b.get(SP.HELD, 0), papers) == (t.total, 0, t.total - back); return out

CASES = [("weigh",), ("cut",), ("weigh", "cut"), ("cut", "weigh")]
@pytest.mark.parametrize("what", CASES)
@pytest.mark.parametrize("offers,ours", [((), False), (OFF, False), ((), True), (OFF, True)])
def test_less_before_it_is_packed(paid, what, offers, ours):
    t = paid(offers, ours); n = sum(getattr(t, w)() for w in what); assert n > 0; t.pack(); t.bring(); back, _, _ = every_paisa(t); assert back == n

@pytest.mark.parametrize("offers", [(), OFF])
def test_a_line_taken_out_when_the_bill_is_already_there(paid, offers):
    t = paid(offers); t.pack(); n = t.cut(); t.bring(); assert every_paisa(t)[0] == n

@pytest.mark.parametrize("offers", [(), OFF])
def test_the_rest_goes_back_later(paid, offers):
    """Weighed lighter and one piece out, delivered, then everything else back: all of the goods, not a paisa more or less, and the store keeps nothing of them."""
    t = paid(offers); n = t.weigh() + t.cut(); t.pack(); t.bring(); every_paisa(t)
    with SessionLocal() as db:
        q = db.get(S.ShopOrderPart, t.pid).quote; dal = next(i for i in q["items"] if i["qty"] == 2)["id"]
        one = SP.money_back(db, t.pid, {dal: 1}, "It came damaged", "t1", "store")["gross"]; two = SP.money_back(db, t.pid, None, "It came damaged", "t2", "store")["gross"]; db.commit()
        assert n + one + two == sum(i["pay"] for i in q["items"]) and abs(one * 2 - (sum(i["pay"] for i in q["items"] if i["id"] == dal) - q["weighed"][next(iter(q["weighed"]))]["back"])) <= 1
    assert every_paisa(t)[0] == n + one + two

def test_cancelled_after_a_line_was_taken_out(paid):
    from app.models_recon import Refund
    t = paid(); t.cut(); do(t.x, t.pid, "cancel", why="Sold out")
    with SessionLocal() as db: assert sum(r.amount for r in db.scalars(select(Refund).where(Refund.order_id == t.pay))) == t.total

def test_not_while_it_is_being_paid_and_not_after_it_came(paid):
    t = paid(); cut = lambda: t.x.c.post(f"/shop/stores/{t.x.sid}/parts/{t.pid}/lines/{t.rice}/cancel", headers=t.x.seller, json={"qty": 1, "why": "Sold out"}).status_code      # noqa: E731
    def state(v):
        with SessionLocal() as db: db.get(S.ShopOrder, t.oid).pay_state = v; db.commit()
    state("waiting"); assert cut() == 409
    state("paid"); t.pack(); t.bring(); assert cut() == 409 and every_paisa(t)[0] == 0
