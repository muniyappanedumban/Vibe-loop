"""Two offers on one order (shopTwoOffers, OFF): one of the store and one of LoopVib, only when staff marked both, and the bill says which, how much and who gives it."""
from sqlalchemy import select
from app import code_desk as CD, models_shop as S, shop_base as B, shop_money as MO, shop_papers as PA, shop_pay as SP
from app.db import SessionLocal
from tests.test_offer_more import cart, x      # noqa: F401
from tests.test_shop_orders import buy, ok, put, shop      # noqa: F401
F = [{"id": "f", "kind": "sale_fee", "bps": 1000, "gstBps": 1800, "on": True, "from": 0}]
def of(i, by, **k): return {"id": i, "name": i, "on": True, "by": by, "scope": {}, "joins": True, **k}
def q(*offers, price=3333, n=3, code=None): return MO.quote([{"store": "s", "service": "collect", "items": [{"id": "a", "qty": n, "price": price, "gstBps": 500}]}], F, {}, 5, list(offers), code)

def test_only_one_of_each_side_and_only_when_both_are_marked():
    s, l = of("s1", "store", amount=1000), of("l1", "loopvib", bps=1000)
    p = q(s, l, price=10000, n=1)["parts"][0]; assert p["off"] == 1900 and (p["offer"]["id"], p["offer"]["off"], p["offer2"]["id"], p["offer2"]["off"]) == ("s1", 1000, "l1", 900)
    for a, b in (({**s, "joins": False}, l), (s, {**l, "joins": False})): one = q(a, b, price=10000, n=1)["parts"][0]; assert one["off"] == 1000 and "offer2" not in one and set(one["offer"]) == {"id", "by"}
    three = q(s, of("s2", "store", amount=900), l, of("l2", "loopvib", amount=500), price=10000, n=1)["parts"][0]; assert three["off"] == 1900      # never a third
    assert "offer2" not in q(s, of("s2", "store", amount=900))["parts"][0] and "offer2" not in q(s, {**l, "code": "TYPED"})["parts"][0] and q(s, {**l, "code": "TYPED"}, code="TYPED")["parts"][0]["offer2"]["id"] == "l1"
    p = q(of("s1", "store", amount=9000), of("l1", "loopvib", amount=9000))["parts"][0]; assert p["off"] == p["goods"] and p["offer2"]["off"] == 999 and p["total"] == 0      # never below nothing

def test_the_money_adds_up_with_a_shared_offer_and_money_back():
    p = q(of("s1", "store", amount=1001), of("l1", "loopvib", amount=777, storeBps=3333))["parts"][0]; part = MO.half_up(777 * 3333, 10000)
    assert MO.of_store(p, p["off"]) == 1001 + part and p["saleFee"]["gross"] == MO.half_up((9999 - 1001 - part) * 1000, 10000) and MO.settle(p)["gift"] == 777 - part
    done, backs = {}, []
    for n in range(4):
        y = MO.settle(p, refunds=backs); assert sum(SP._booked(y, p, backs, "gateway").values()) == 0, n
        if n < 3: backs.append(MO.refund(p, {"a": 1}, done)); done["a"] = n + 1
    assert y["toStore"] == 0 and y["gift"] == 0

def test_staff_mark_both_and_everything_names_them(x):
    a = x.new(name="Rice week", amount=1000)["id"]; b = x.new(name="LoopVib days", amount=500, budget=100000)["id"]
    with SessionLocal() as db: db.get(S.ShopOffer, a).store_id = x.sid; db.commit()      # the first one is the store's own
    x.act("offers", a, "join", 409); ok(put(x, x.rice, 2)); before = cart(x); assert before["total"] == 9000 and [c["name"] for c in before["costs"] if c["key"] == "offer"] == ["Offer"]
    x.on("shopTwoOffers"); assert cart(x)["total"] == 9000; x.act("offers", a, "join"); assert cart(x)["total"] == 9000; x.act("offers", b, "join")
    c = cart(x); lines = {i["name"]: i["amount"] for i in c["costs"] if i["key"] == "offer"}; assert c["total"] == 8500 and len(lines) == 2 and lines["LoopVib days, given by LoopVib"] == -500 and next(v for k, v in lines.items() if k.startswith("Rice week, given by ")) == -1000
    o = buy(x)
    with SessionLocal() as db:
        p = db.scalar(select(S.ShopOrderPart).where(S.ShopOrderPart.order_id == o["id"])); assert CD.given(db, [a, b]) == {a: 1000, b: 500} and [db.get(S.ShopOffer, i).used for i in (a, b)] == [1, 1]
        assert B.used_up(db, x.uid if hasattr(x, "uid") else db.get(S.ShopOrder, o["id"]).buyer_id, [{"id": a, "perPerson": 1}, {"id": b, "perPerson": 1}, {"id": "other", "perPerson": 1}]) == {a, b}
        d = PA.bills({**p.quote, "parts": [p.quote], "buyerFee": None}, "N1", 1, {x.sid: {"name": "Selvi", "state": "33", "gstin": "33AAAAA0000A1Z5"}, "loopvib": {"name": "LoopVib", "state": "33", "gstin": "33AAAAA0000A1Z5"}}, {"state": "33"})[0]
        assert [(i["name"], i["off"], i["who"]) for i in d["offers"]] == [("Rice week", 1000, "given by Selvi"), ("LoopVib days", 500, "given by LoopVib")] and "Offer Rice week: Rs 10.00 less, given by Selvi." in PA.words(d); pid = p.id
    ok(x.c.post(f"/shop/orders/{o['id']}/parts/{pid}/cancel", headers=x.buyer, json={}))
    with SessionLocal() as db: assert CD.given(db, [a, b]) == {} and [db.get(S.ShopOffer, i).used for i in (a, b)] == [0, 0]
    x.act("offers", b, "alone"); ok(put(x, x.rice, 2)); assert cart(x)["total"] == 9000

def test_free_delivery_is_never_joined(x):
    x.on("shopTwoOffers"); i = x.new(name="Free way", freeDelivery=True)["id"]; x.act("offers", i, "join", 409)
