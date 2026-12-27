"""GST that LoopVib pays itself for food and for its delivery (platformGst), and GST by the price of one piece (gstPriceSteps). Both OFF and empty. The numbers here are samples, not the law."""
import pytest
from sqlalchemy import select
from app import gst, models as M, models_shop as S, shop_money as MO, shop_papers as PA, shop_pay as SP, tax_rules as T
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from app.kvutil import kv_put
from tests.test_makerchecker import finance_staff
from tests.test_shop_orders import buy, do, ok, photo, put, shop as market      # noqa: F401
from tests.test_shop_pay import books, on, order, shop, step      # noqa: F401
URL = "/admin/finance/tax-rules"; STEP = {"upTo": 100000, "bps": 500, "aboveBps": 1800}
OURS = {**gst.DEFAULTS, "enabled": True, "gstin": "33ABCDE1234F1Z5", "rateBps": 1800}
FEES = [{**r, "id": r["kind"], "from": 0, "on": True} for r in ({"kind": "sale_fee", "bps": 1000, "gstBps": 1800}, {"kind": "delivery", "amount": 4000, "gstBps": 1800}, {"kind": "night", "amount": 900, "gstBps": 1800, "gstOnTop": True}, {"kind": "packing", "amount": 1000, "gstBps": 1200}, {"kind": "buyer_fee", "amount": 500, "gstBps": 1800})]

@pytest.fixture
def rules(client, monkeypatch):
    """Switches on, our GST number in, and what a test wants as rules."""
    for k in ("taxRules", "platformGst", "gstPriceSteps"): monkeypatch.setitem(BASE["features"], k, True)
    def go(**v):
        with SessionLocal() as db: kv_put(db, "money", "gst", OURS); kv_put(db, "money", "tax_rules", v); db.commit()
        cache.clear()
    go(); yield go
    with SessionLocal() as db:
        for k in ("gst", "tax_rules"):
            if r := db.get(M.KV, ("money", k)): db.delete(r)
        db.commit()
    cache.clear()

def one(price, qty=1, offers=(), **k): return MO.quote([{"store": "s", "service": "standard", "items": [{"id": "p", "name": "Thing", "qty": qty, "price": price, "gstBps": 1200, **k.pop("item", {})}], **k}], FEES, {}, 1, offers)["parts"][0]

def test_off_and_empty(client, admin, riya):
    assert BASE["features"]["platformGst"] is False and BASE["features"]["gstPriceSteps"] is False
    with SessionLocal() as db: assert T.shop_rules(db) == {}
    assert T.DEFAULTS["platformPays"] == {} and T.DEFAULTS["priceSteps"] == {}; p = one(10000); assert "taxBy" not in str(p) and "gstByUs" not in MO.settle(p)

def test_finance_types_it_with_the_accountants_paper(client, admin, riya, rules):
    r = ok(client.get(URL, headers=admin)); assert r["platformPays"] == {} and r["priceSteps"] == {} and {"id": "kitchen", "name": "Cloud kitchen"} in r["storeKinds"] and client.get(URL, headers=riya).status_code == 403
    with SessionLocal() as db: kid = db.scalar(select(S.ShopKind.id).limit(1)) or "tk"; db.merge(S.ShopKind(id=kid, name="Kind")) if kid == "tk" else None; db.commit()
    send = lambda want, **b: ok(client.put(URL, headers=admin, json={"reason": "from the accountant", **b}), want)      # noqa: E731
    food = lambda **f: {"food": {"on": True, "bps": 500, "kinds": ["kitchen"], **f}}      # noqa: E731
    for b in ({"platformPays": food()}, {"priceSteps": {kid: STEP}}): assert "reference" in send(400, **b)["detail"]      # also while taxCare is OFF
    for b in ({"platformPays": food(bps=None)}, {"platformPays": food(kinds=[])}, {"platformPays": food(kinds=["moon"])}, {"platformPays": food(bps=700)}, {"priceSteps": {"no-kind": STEP}}, {"priceSteps": {kid: {**STEP, "bps": 7}}}): send(400, caReference="CA 7", **b)
    got = send(200, caReference="CA 7", platformPays=food(), priceSteps={kid: STEP}); assert got["platformPays"]["food"] == {"on": True, "bps": 500, "kinds": ["kitchen"]} and got["platformPays"]["delivery"] == {"on": False, "bps": None} and got["priceSteps"] == {kid: STEP}
    assert send(200, tcsBps=50)["platformPays"] == got["platformPays"]      # what isn't sent stays
    with SessionLocal() as db: assert T.shop_rules(db) == {"food": {"bps": 500, "kinds": ["kitchen"]}, "steps": {kid: STEP}}; kv_put(db, "money", "gst", {**OURS, "enabled": False}); db.commit(); assert "food" not in T.shop_rules(db)      # without our own GST number we can't pay it
    with SessionLocal() as db: kv_put(db, "money", "gst", OURS); db.commit()
    fin = finance_staff(client); client.put("/admin/approvals/settings", json={"enabled": True}, headers=admin); asked = send(202, caReference="CA 8", platformPays=food(bps=1800))["request"]; assert "food: yes, 18%" in asked["summary"]
    assert ok(client.get(URL, headers=admin))["platformPays"] == got["platformPays"]      # not before the second person said yes
    ok(client.post(f"/admin/approvals/requests/{asked['id']}/approve", json={"note": "seen the letter"}, headers=fin)); now = ok(client.get(URL, headers=admin)); assert now["platformPays"]["food"]["bps"] == 1800 and now["priceSteps"] == {kid: STEP}

@pytest.mark.parametrize("paid,bps", [(100000, 500), (100001, 1800), (99999, 500)])
def test_the_price_of_one_piece_decides(paid, bps):
    i = one(paid, 3, item={"step": STEP})["items"][0]; assert (i["bps"], i["tax"]) == (bps, MO.tax_in(paid * 3, bps))

def test_after_the_discount_and_a_part_back():
    off = [{"id": "o", "on": True, "by": "store", "amount": 4000}]; i = one(102000, 2, off, item={"step": STEP})["items"][0]; assert i["pay"] == 200000 and i["bps"] == 500      # 1,000 each after it
    p = one(102001, 2, off, item={"step": STEP}); i = p["items"][0]; assert i["pay"] == 200002 and i["bps"] == 1800
    a, b = MO.refund(p, {"p": 1}), MO.refund(p, {"p": 1}, {"p": 1}); assert a["lines"][0]["bps"] == b["lines"][0]["bps"] == 1800 and a["tax"] + b["tax"] == i["tax"]      # the rate kept with the order, also when one piece alone would be cheaper
    assert one(200000, item={"step": STEP}, gst=False)["items"][0]["tax"] == 0 and one(200000)["items"][0]["bps"] == 1200      # no number: no GST. No rule: the product's own rate

def test_the_nearest_kind_counts(client, rules):
    with SessionLocal() as db:
        db.merge(S.ShopKind(id="zz", name="Clothes")); db.flush(); db.merge(S.ShopKind(id="zz.a", name="Shirts", parent_id="zz")); db.merge(S.ShopKind(id="zz.b", name="Coats", parent_id="zz")); db.flush(); r = {"steps": {"zz": STEP, "zz.b": {**STEP, "upTo": 5}}}
        assert T.step_of(db, r, "zz.a") == STEP and T.step_of(db, r, "zz.b")["upTo"] == 5 and T.step_of(db, r, None) is None and T.step_of(db, {}, "zz") is None; db.rollback()

def food(own=False, offers=(), service="standard", **k): return one(10000, 3, offers, service=service, selfDelivery=own, foodBps=500, rideBps=1800, **k)

def test_food_is_ours_to_pay_and_the_rest_is_not():
    p = food(gst=False); i = p["items"][0]; ex = {l["kind"]: l for l in p["extra"]}; assert (i["bps"], i["taxBy"], i["tax"]) == (500, "loopvib", MO.tax_in(30000, 500))      # also for a store without a GST number
    assert ex["packing"]["taxBy"] == ex["delivery"]["taxBy"] == ex["night"]["taxBy"] == "loopvib" and ex["night"]["gross"] == 900 + 162 and "taxBy" not in p["saleFee"]
    x = MO.settle(p, tcs_bps=100, tds_bps=10); owed = i["tax"] + ex["packing"]["tax"]; assert x["gstByUs"] == owed and x["tcs"] == 0 and x["tds"] == MO.half_up((30000 - i["tax"]) * 10, 10_000) and x["toStore"] == 30000 + 1000 - 3000 - x["tds"] - owed
    own = food(own=True); assert "taxBy" not in next(l for l in own["extra"] if l["kind"] == "delivery")      # the store brings it itself: its own sale
    assert "taxBy" not in str(food(way="store"))      # paid straight to the store: not through LoopVib
    back = MO.refund(p, {"p": 1}); assert MO.settle(p, refunds=[back])["gstByUs"] == owed - back["tax"]; assert MO.settle(p, refunds=[MO.refund(p, {"p": 3}, extras=True)])["gstByUs"] == 0

@pytest.mark.parametrize("pay,service,own", [("upi", "standard", False), ("cash", "standard", False), ("cash", "collect", False), ("cash", "standard", True)])
@pytest.mark.parametrize("offer", [None, {"by": "loopvib", "amount": 3000, "freeDelivery": True}, {"by": "store", "bps": 1500}])
def test_the_books_bills_and_report(shop, rules, pay, service, own, offer):
    with SessionLocal() as db:
        db.get(S.ShopStore, shop["id"]).kind = "kitchen"; far = M.now_ms() + 10**7; was, all_ = gst.platform_pays(db, 0, far), gst.shop_booked(db, 0, far); o, p = order(db, shop, pay, service, own, (), qty=3)
        p.quote = {**food(own, [{"id": "o", "on": True, **offer}] if offer else (), service), "store": shop["id"]}; q = p.quote; p.total = q["total"]; step(db, o, p, "packed", "delivered"); r = db.scalar(select(S.ShopSettlement).where(S.ShopSettlement.part_id == p.id))
        mine = sum(l["tax"] for l in [*q["items"], *q["extra"]] if l["kind" if "kind" in l else "id"] in ("p", "packing")); ride = 0 if own else sum(l["tax"] for l in q["extra"] if l["kind"] in ("delivery", "night"))
        new = gst.platform_pays(db, 0, far); assert (new["food"] - was["food"], new["delivery"] - was["delivery"]) == (mine, ride) and r.sums["gstByUs"] == mine and mine > 0
        b = books(db, p.id); assert b.get("shop_payable", 0) == -r.sums["toStore"] - (500 if r.sums["tookCash"] else 0) and -b["tax_payable"] == mine + ride + r.sums["feeTax"]
        assert gst.shop_booked(db, 0, far) - all_ == mine + ride + r.sums["feeTax"] + MO.tax_in(500, 1800)
        ds = SP.papers(db, p); store = ds[0]; assert store["title"] == "Bill" and store["taxPaidBy"]["gstin"] == OURS["gstin"] and store["tax"] == mine and all(t["taxBy"] == "loopvib" for t in store["taxes"]) and any(f"Rs {PA.rupees(mine)}" in w and "GST number 33ABCDE1234F1Z5" in w for w in PA.words(store))
        rows = PA.gst_rows(ds); assert sum(t["cgst"] + t["sgst"] + t["igst"] for t in rows if "LoopVib pays itself" in t["paper"]) == mine + ride
        SP.money_back(db, p.id, {"p": 1}, "One was spoilt", "a", "u1"); SP.money_back(db, p.id, None, "The rest too", "b", "u1", extras=True)
        assert gst.platform_pays(db, 0, far) == was and r.sums["gstByUs"] == 0; ds = SP.papers(db, p); notes = [d for d in ds if d["kind"] == "credit" and d["who"] == shop["id"]]; assert sum(d["tax"] for d in notes) == mine and all(d["taxPaidBy"] for d in notes); books(db, p.id); db.rollback()

def test_an_order_keeps_its_rule_from_the_cart_to_the_money_back(market, rules):
    """A store without a GST number that brings things itself. The rule goes away after the order: the order doesn't change."""
    x = market; rules(platformPays={"food": {"on": True, "bps": 500, "kinds": ["grocery"]}}); ok(put(x, x.rice, 2)); c = ok(x.c.get("/shop/cart", headers=x.buyer)); assert c["gst"]["tax"] == MO.tax_in(10000, 500) and c["total"] == 10000      # the price stays, the GST is inside
    o = buy(x); p = o["parts"][0]["id"]; rules(); do(x, p, "accept"); do(x, p, "packed", media=[photo(x.c, x.seller)]); b = ok(x.c.get(f"/shop/orders/{o['id']}/bill", headers=x.buyer))["papers"][0]
    assert b["title"] == "Bill" and b["tax"] == MO.tax_in(10000, 500) and any("pays to the government itself" in w for w in b["words"]) and x.c.get(f"/shop/orders/{o['id']}/bill", headers=x.buyer, params={"format": "pdf"}).content[:4] == b"%PDF"
    code = ok(x.c.get(f"/shop/orders/{o['id']}", headers=x.buyer))["parts"][0]["doorCode"]; do(x, p, "picked_up"); do(x, p, "delivered", code=code); m = ok(x.c.get(f"/shop/stores/{x.sid}/money", headers=x.seller))["items"][0]; assert m["gstByUs"] == b["tax"] and m["toStore"] == -b["tax"]      # it took the cash with our GST in it
    ok(put(x, x.rice, 1)); assert ok(x.c.get("/shop/cart", headers=x.buyer))["gst"]["tax"] == 0      # a new order: no rule any more

def test_a_price_typed_without_gst_uses_the_rule(market, rules):
    from app.shop_view import Look
    with SessionLocal() as db:
        db.merge(S.ShopKind(id="zz", name="Clothes")); db.flush(); i = db.get(S.ShopItem, market.dal); i.kind_id, i.gst_included, i.gst_bps = "zz", False, 1200; db.flush(); L = Look(db, db.get(M.User, "u1")); assert L.gross(i, 10000) == 11200
        kv_put(db, "money", "tax_rules", {"priceSteps": {"zz": STEP}}); L = Look(db, db.get(M.User, "u1")); assert L.gross(i, 95238) == 100000 and L.gross(i, 95240) == MO.half_up(95240 * 118, 100); db.rollback()
