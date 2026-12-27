"""Offers, more to say (owner's list, coupons): start day, hours, zones, named stores and people, a discount shared with a store after its yes, why a code takes nothing off, and uses a person should look at."""
import pytest
from sqlalchemy import select
from app import code_desk as CD, models as M, models_shop as S, shop_base as B, shop_money as MO, shop_pay as SP
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import buy, k, ok, put, shop      # noqa: F401
R = "checked for the test"; AT = 1_800_000_000_000      # Friday, 15 Jan 2027, 13:30 in India

@pytest.fixture
def x(shop, monkeypatch):
    from app.cache import cache
    y = shop; y.on = lambda f: (monkeypatch.setitem(BASE["features"], f, True), cache.clear()); y.act = lambda desk, rid, a, want=200, **v: ok(y.c.post(f"/admin/shop/desks/{desk}/{rid}", headers=y.admin, json={"action": a, "reason": R, "values": v}), want); y.new = lambda want=200, **v: y.act("offers", "new", "add", want, **v)
    yield y
    with SessionLocal() as db:
        for o in db.scalars(select(S.ShopOffer)): o.state = "ended"
        db.commit()
    cache.clear()

def rule(oid):
    with SessionLocal() as db: o = db.get(S.ShopOffer, oid); return o.rule, o.from_at, o.until_at
def cart(x, **b): return ok(x.c.put("/shop/cart", headers=x.buyer, json=b))

def test_the_form_keeps_all_of_it(x):
    r, a, z = rule(x.new(name="Evening", amount=500, hours="18:00-22:00", onDays="sat, sun", store=x.sid, person="u1", zone="z1", service="quick", plan="p1", brand="b1", tag="Selvi blog", days=2, **{"from": "2099-01-01"})["id"])
    assert r["hours"] == [1080, 1320] and r["days"] == ["sat", "sun"] and r["scope"] == {"zone": ["z1"], "service": ["quick"], "store": [x.sid], "person": ["u1"], "brand": ["b1"], "plan": ["p1"]} and r["tag"] == "Selvi blog" and z - a == 2 * SP.DAY and a > M.now_ms()
    x.new(422, name="Old", amount=500, **{"from": "2020-01-01"}); x.new(422, name="No store", amount=500, store="sst_nobody"); x.new(422, name="Hours", amount=500, hours="late"); x.new(422, name="Shared", amount=500, storePart=50); x.new(422, name="Shared", freeDelivery=True, storePart=50, store=x.sid)

def test_hours_and_days_count():
    o = {"on": True, "amount": 100, "hours": [1080, 1320], "id": "o"}; assert MO.offer_off(o, 1000, {}, AT) == 0 and MO.offer_off({**o, "hours": [780, 840]}, 1000, {}, AT) == 100 and MO.offer_off({**o, "hours": None, "days": ["fri"]}, 1000, {}, AT) == 100 and MO.offer_off({**o, "hours": None, "days": ["sat"]}, 1000, {}, AT) == 0

def test_a_shared_discount_waits_for_the_stores_yes(x):
    oid = x.new(name="Together", code="TOGETHER", amount=1000, store=x.sid, storePart=40)["id"]; url = f"/shop/stores/{x.sid}/offers"
    assert x.c.put("/shop/cart", headers=x.buyer, json={"offer": "TOGETHER"}).status_code == 404      # nothing runs in the store's name yet
    a = ok(x.c.get(url, headers=x.seller))["asked"]; assert [(i["id"], i["storeBps"], i["yes"]) for i in a] == [(oid, 4000, None)]
    assert x.c.post(f"{url}/{oid}/share", headers=x.buyer, json={"yes": True}).status_code == 404 and x.c.post(f"{url}/sof_nobody/share", headers=x.seller, json={"yes": True}).status_code == 404
    assert ok(x.c.post(f"{url}/{oid}/share", headers=x.seller, json={"yes": True}))["asked"][0]["yes"] is True
    ok(put(x, x.rice, 2)); c = cart(x, offer="TOGETHER"); assert c["total"] == 9000 and "offerWhy" not in c
    o = buy(x)
    with SessionLocal() as db: p = db.scalar(select(S.ShopOrderPart).where(S.ShopOrderPart.order_id == o["id"])); q = p.quote; s = MO.settle(q); assert q["offer"]["storeBps"] == 4000 and (s["gift"], s["toStore"]) == (600, 9600)
    ok(x.c.post(f"{url}/{oid}/share", headers=x.seller, json={"yes": False}))
    with SessionLocal() as db: assert oid not in [i["id"] for i in B.offers(db)]

def test_the_shares_add_up_with_a_fee_and_money_back():
    q = MO.quote([{"store": "s", "service": "collect", "items": [{"id": "a", "qty": 3, "price": 3333, "gstBps": 500}]}], [{"id": "f", "kind": "sale_fee", "bps": 1000, "gstBps": 1800, "on": True, "from": 0}], {}, 5, [{"id": "o", "on": True, "amount": 1001, "by": "loopvib", "storeBps": 3333, "scope": {}}]); p = q["parts"][0]
    assert p["saleFee"]["gross"] == MO.half_up((9999 - MO.half_up(1001 * 3333, 10000)) * 1000, 10000)
    done = {}; backs = []
    for n in range(4):
        x = MO.settle(p, refunds=backs); lines = SP._booked(x, p, backs, "gateway"); assert sum(lines.values()) == 0, (n, lines)
        if n < 3: backs.append(MO.refund(p, {"a": 1}, done)); done["a"] = n + 1
    assert x["toStore"] == 0 and x["gift"] == 0

def test_why_a_code_takes_nothing_off(x):
    x.new(name="Big orders", code="BIGONES", amount=1000, leastOrder=15000); x.new(name="Kerala", code="KERALA", amount=1000, state="KL"); end = x.new(name="Over", code="OVERNOW", amount=1000)["id"]; x.act("offers", end, "stop")
    ok(put(x, x.rice, 2)); assert "offerWhy" not in cart(x, offer="BIGONES") and x.c.put("/shop/cart", headers=x.buyer, json={"offer": "OVERNOW"}).status_code == 404      # OFF: as before
    x.on("shopCodeWhy"); assert cart(x, offer="BIGONES")["offerWhy"] == "Buy for ₹50.00 more to use this code" and cart(x, offer="KERALA")["offerWhy"] == "This code doesn't work at this place"
    r = x.c.put("/shop/cart", headers=x.buyer, json={"offer": "OVERNOW"}); assert (r.status_code, r.json()["detail"]) == (409, "This code has ended") and x.c.put("/shop/cart", headers=x.buyer, json={"offer": "GUESSED"}).status_code == 404
    ok(put(x, x.rice, 3)); assert "offerWhy" not in cart(x, offer="BIGONES")

def test_only_the_named_person_sees_it_and_strange_uses_are_shown(x):
    x.new(name="For Asha", code="FORASHA", amount=100, person="u1", perPerson=20); oid = x.new(name="Open", amount=100, perPerson=20)["id"]
    names = lambda h: {o["name"] for o in ok(x.c.get("/shop/offers", headers=h))}; assert "For Asha" in names(x.buyer) and "For Asha" not in names(x.other)
    ok(put(x, x.dal, 1)); buy(x); facts = {f[0]: f[2] for f in ok(x.c.get(f"/admin/shop/desks/codes/offer-{oid}", headers=x.admin))["facts"]}; assert facts["Strange uses"] == "None seen"
    with SessionLocal() as db: db.merge(S.ShopStaff(store_id=x.sid, user_id="u1", role="orders")); db.commit(); assert CD.signs(db, oid) == [["Look: orders by people of the same store", "", 1]]
