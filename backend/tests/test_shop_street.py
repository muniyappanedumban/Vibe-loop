"""One delivery fee for a street (shop_street.py, shopStreetFee OFF): neighbours join, the homes are counted once, each orders with its part once, only numbers are shown."""
from concurrent.futures import ThreadPoolExecutor
import copy
import pytest
from sqlalchemy import select
from app import models as M, models_shop as S, shop_money as MO, shop_street as ST
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import buy, k, ok, put, shop      # noqa: F401
from tests.test_bookings_all import me

FEE = 4000
def url(x): return f"/shop/stores/{x.sid}/street"
def join(x, h, aid, code=200): return ok(x.c.post(url(x), headers=h, json={"addressId": aid}), code)
def look(x, h, aid): return ok(x.c.get(url(x), headers=h, params={"addressId": aid}))
def way(x, h=None): return next(p for p in ok(x.c.get("/shop/cart", headers=h or x.buyer))["parts"] if p["store"]["id"] == x.sid)
def cost(x, h=None): return next((c["amount"] for c in ok(x.c.get("/shop/cart", headers=h or x.buyer))["costs"] if c["key"] == "delivery"), 0)
def shift(x, **by):
    """The clock of the runs of this store, moved."""
    with SessionLocal() as db:
        r = db.get(M.KV, (ST.NS, x.sid)); v = copy.deepcopy(r.value)
        for run in v["runs"]: run.update({n: M.now_ms() + d for n, d in by.items()})
        r.value = v; db.commit()
def row(x):
    with SessionLocal() as db: r = db.get(M.KV, (ST.NS, x.sid)); return copy.deepcopy(r.value) if r else None

@pytest.fixture
def street(shop, monkeypatch):      # noqa: F811
    x = shop; monkeypatch.setattr("app.config.CONFIG_CACHE_TTL_SEC", 0)
    with SessionLocal() as db: f = S.ShopFeeRule(kind="delivery", rule={"kind": "delivery", "amount": FEE, "gstBps": 0, "on": True}, from_at=1, by_id="t"); db.add(f); db.commit(); fid = f.id
    x.homes = {}
    for n, h in (("buyer", x.buyer), ("other", x.other)):
        x.homes[n] = ok(x.c.post("/shop/addresses", headers=h, json={"label": "Street", "name": "Asha", "phone": "9876543210", "text": f"{n} house, Lake Street", "pin": "560001", "lat": 12.98, "lng": 77.6}))["id"]
        ok(put(x, x.dal, 1, h)); ok(x.c.put("/shop/cart", headers=h, json={"addressId": x.homes[n], "ways": {x.sid: "standard"}}))
    yield x
    with SessionLocal() as db:
        db.delete(db.get(S.ShopFeeRule, fid))
        if r := db.get(M.KV, (ST.NS, x.sid)): db.delete(r)
        db.commit()

@pytest.fixture
def on(street, monkeypatch):
    x = street; assert ST.PART == "shopStreetFee" and BASE["features"][ST.PART] is False; assert cost(x) == FEE and x.c.get(url(x), headers=x.buyer, params={"addressId": x.homes["buyer"]}).status_code == 404
    monkeypatch.setitem(BASE["features"], ST.PART, True); join(x, x.buyer, x.homes["buyer"], 404)      # the store doesn't want it yet
    assert x.c.patch(f"/shop/stores/{x.sid}", headers=x.seller, json={"settings": {"streetRun": "yes"}}).status_code == 422; ok(x.c.patch(f"/shop/stores/{x.sid}", headers=x.seller, json={"settings": {"streetRun": True}})); return x

def test_two_homes_one_fee(on):
    x = on; a, b = x.homes["buyer"], x.homes["other"]; assert join(x, x.buyer, a)["homes"] == 1; seen = look(x, x.other, b); assert (seen["phase"], seen["homes"], seen["joined"]) == ("gather", 1, False) and "Asha" not in str(seen) and a not in str(seen)
    assert join(x, x.other, b)["homes"] == 2 and join(x, x.other, b)["homes"] == 2 and way(x)["street"]["phase"] == "gather" and cost(x) == FEE      # not counted yet: the usual fee
    shift(x, close=-1000)
    with SessionLocal() as db: assert ST.sweep(db) == 2 and ST.sweep(db) == 0
    p = way(x); assert p["street"]["homes"] == 2 and p["street"]["saved"] == FEE // 2 and next(w["fee"] for w in p["ways"] if w["id"] == "standard") == FEE // 2 and cost(x) == FEE // 2
    assert next((w["fee"] for w in p["ways"] if w["id"] == "quick"), FEE) == FEE
    r = x.c.delete(url(x), headers=x.buyer); assert r.status_code == 409
    o = buy(x); put(x, x.dal, 1); assert cost(x) == FEE and look(x, x.buyer, a)["ordered"]      # once
    buy(x, x.other)
    with SessionLocal() as db:
        ps = db.scalars(select(S.ShopOrderPart).where(S.ShopOrderPart.store_id == x.sid)).all(); assert [q.quote["street"]["homes"] for q in ps] == [2, 2] and sum(e["gross"] for q in ps for e in q.quote["extra"] if e["kind"] == "delivery") == FEE
    mine = ok(x.c.get(f"/shop/stores/{x.sid}/orders", headers=x.seller)); assert str(mine).count("'street': {") == 2
    ok(x.c.post(f"/shop/orders/{o['id']}/parts/{o['parts'][0]['id']}/cancel", headers=x.buyer, json={"why": "wrong thing"})); assert cost(x) == FEE // 2      # called off: the part is free again

def test_alone_far_and_the_same_home(on):
    x = on; a, b = x.homes["buyer"], x.homes["other"]
    far = ok(x.c.post("/shop/addresses", headers=x.other, json={"label": "Far", "name": "A", "phone": "9876543210", "text": "9 Hill", "pin": "560001", "lat": 13.0, "lng": 77.6}))["id"]; none = ok(x.c.post("/shop/addresses", headers=x.other, json={"label": "No map", "name": "A", "phone": "9876543210", "text": "9 Hill", "pin": "560001"}))["id"]
    join(x, x.buyer, a); assert look(x, x.other, far)["phase"] == "none" and look(x, x.other, none)["needsPlace"]; join(x, x.other, none, 422); join(x, x.other, a, 404)      # somebody else's address
    same = ok(x.c.post("/shop/addresses", headers=x.other, json={"label": "Same", "name": "B", "phone": "9876543210", "text": "BUYER house Lake street", "pin": "560001", "lat": 12.98, "lng": 77.6}))["id"]; assert join(x, x.other, same)["homes"] == 1      # one home counts once
    shift(x, close=-1000); assert look(x, x.buyer, a)["phase"] == "alone" and cost(x) == FEE and b

def test_who_doesnt_order_waits(on):
    x = on
    for _ in range(ST.MISSES): join(x, x.buyer, x.homes["buyer"]); join(x, x.other, x.homes["other"]); shift(x, close=-2000, end=-1000)
    join(x, x.buyer, x.homes["buyer"], 409); assert cost(x) == FEE
    with SessionLocal() as db: ST.sweep(db); assert set(db.get(M.KV, (ST.NS, x.sid)).value) == {"runs", "missed"}; ST.erase(db, me(x.c, x.buyer)); db.commit()
    assert me(x.c, x.buyer) not in str(row(x)); ok(x.c.delete(url(x), headers=x.buyer))

def test_two_taps_take_one_share(on):
    x = on; join(x, x.buyer, x.homes["buyer"]); join(x, x.other, x.homes["other"]); shift(x, close=-1000); run = row(x)["runs"][0]["id"]; uid = me(x.c, x.buyer); o = [buy(x, x.other)["id"]] * 2
    def take(order):
        with SessionLocal() as db:
            try: ST.used(db, uid, x.sid, run, order); db.commit(); return 1
            except Exception as e: assert getattr(e, "status_code", 0) == 409; return 0
    with ThreadPoolExecutor(2) as two: assert sum(two.map(take, o)) == 1
    with SessionLocal() as db: ST.erase(db, uid); db.commit()
    assert uid not in str(row(x)) and ST.homes(row(x)["runs"][0]) == 2      # the number stays, so nobody's price moves

def test_the_part_of_a_home(street):
    with SessionLocal() as db: assert [ST.share(db, 1000, n) for n in (1, 3, 5, 50)] == [1000, 334, 200, 200]
    part = {"store": "s", "service": "standard", "selfDelivery": True, "metres": 0, "grams": 0, "items": [{"id": "i", "qty": 1, "price": 10_000, "gstBps": 0}], "street": {"run": "r", "homes": 3, "fee": 1000}}; rules = [{"kind": "delivery", "amount": 3000, "gstBps": 1800, "id": "f", "from": 0, "on": True}]
    q = MO.quote([part], rules, {}, 5); assert q["total"] == 11_000 and q["parts"][0]["extra"][0]["tax"] == MO.tax_in(1000, 1800) and q["parts"][0]["street"] == {"run": "r", "homes": 3}
    assert MO.quote([{**part, "service": "quick"}], rules, {}, 5)["total"] == 13_000 and MO.quote([{**part, "street": {**part["street"], "fee": 9000}}], rules, {}, 5)["total"] == 13_000      # only the normal delivery, never more
