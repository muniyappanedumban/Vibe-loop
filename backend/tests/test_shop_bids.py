"""Live bids (shopBids, OFF): the price goes up one step at a time, a late bid gives more time, the seller can't bid, the winner orders it, nothing is charged."""
import threading
import pytest
from fastapi import HTTPException
from sqlalchemy import delete, select
from app import models as M, shop_bids as L
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import buy, k, ok, put, shop  # noqa: F401
from tests.test_v6 import u  # noqa: F401

@pytest.fixture
def x(shop, monkeypatch):      # noqa: F811
    monkeypatch.setitem(BASE["features"], "shopBids", True); clear(); yield shop; clear()
def clear():
    with SessionLocal() as db: db.execute(delete(M.KV).where(M.KV.ns.in_((L.NS, L.IN, L.NO)))); db.commit()
def store(x, pid=None, h=None, code=200, **b): return ok(x.c.put(f"/shop/stores/{x.sid}/products/{pid or x.rice}/bid", headers=h or x.seller, json=b), code)
def lot(x, **b): return store(x, **{"start": 10000, "step": 1000, "minutes": 60, **b})["lot"]
def bid(x, most, h=None, code=200, pid=None): return ok(x.c.post(f"/shop/products/{pid or x.rice}/bid", headers=h or x.buyer, json={"most": most}), code)
def look(x, h=None): return ok(x.c.get(f"/shop/products/{x.rice}/bid", headers=h or x.buyer))
def product(x, h=None): return ok(x.c.get(f"/shop/products/{x.rice}", headers=h or x.buyer))
def change(x, **f):
    with SessionLocal() as db: r = db.get(M.KV, (L.NS, x.rice)); r.value = {**r.value, **f}; db.commit()
def value(x):
    with SessionLocal() as db: return dict(db.get(M.KV, (L.NS, x.rice)).value)
def end(x): change(x, until=M.now_ms() - 1)

def test_off_is_off(shop):
    x = shop; assert x.c.get("/shop/bids", headers=x.buyer).status_code == x.c.get(f"/shop/products/{x.rice}/bid", headers=x.buyer).status_code == x.c.post(f"/shop/products/{x.rice}/bid", headers=x.buyer, json={"most": 10000}).status_code == 404
    store(x, code=404, start=10000); p = product(x); assert p["price"] == 5000 and p["stock"] == 5

def test_the_rule_of_the_price():
    v = {"start": 100, "step": 10, "top": None, "now": None, "most": None, "until": 100_000}; a = L.after(v, "a", 200, 0, 15); assert (a["top"], a["now"], a["until"]) == ("a", 100, 100_000)
    b = L.after(a, "b", 150, 0, 15); assert (b["top"], b["now"]) == ("a", 160); c = L.after(b, "c", 200, 0, 15); assert (c["top"], c["now"]) == ("a", 200)      # the same limit: who was first keeps it
    d = L.after(b, "d", 500, 95_000, 15); assert (d["top"], d["now"], d["until"]) == ("d", 210, 110_000); e = L.after(d, "d", 600, 99_000, 15); assert (e["now"], e["most"], e["until"]) == (210, 600, 110_000)
    for w in ((b, "b", 169), (d, "d", 499)):
        with pytest.raises(HTTPException): L.after(*w, 0, 15)
    assert (L._again(d, {"a": 200, "b": 150})["top"], L._again(d, {"a": 200, "b": 150})["now"]) == ("a", 160) and L._again(d, {})["top"] is None

def test_bidding(x):
    assert look(x)["open"] is False; bid(x, 10000, code=409); lot(x); two = u(x.c, "u2"); assert look(x)["next"] == 10000
    for h in (x.seller,): assert "works in the store" in x.c.post(f"/shop/products/{x.rice}/bid", headers=h, json={"most": 90000}).text
    bid(x, 9000, code=409); bid(x, 10050, code=422); a = bid(x, 30000); assert (a["mine"], a["price"], a["most"], a["people"]) == ("first", 10000, 30000, 1)
    b = bid(x, 20000, two); assert (b["mine"], b["price"], b["next"], b["people"]) == ("out", 21000, 22000, 2) and "30000" not in str(b)      # nobody learns what the other would pay
    s = ok(x.c.get(f"/shop/stores/{x.sid}/products/{x.rice}/bid", headers=x.seller)); assert "30000" not in str(s) and s["lot"]["price"] == 21000
    change(x, until=M.now_ms() + 5000); was = value(x)["until"]; assert bid(x, 40000, two)["mine"] == "first" and value(x)["until"] >= was + 9000 and look(x)["mine"] == "out"
    with SessionLocal() as db: assert db.scalar(select(M.Notice).where(M.Notice.title == "Somebody offers more").limit(1))
    store(x, code=409); store(x, code=409, start=5000); got = ok(x.c.get("/shop/bids", headers=x.buyer)); assert [r["id"] for r in got["mine"]] == [x.rice] and [r["id"] for r in ok(x.c.get("/shop/bids", headers=x.other))["items"]] == [x.rice]

def test_the_thing_is_kept_and_the_winner_orders_it(x):
    lot(x); assert product(x)["stock"] == 0; assert put(x, x.rice, 1, x.other).status_code >= 400 or ok(x.c.get("/shop/cart", headers=x.other))["parts"][0]["lines"][0]["problem"]
    bid(x, 30000); end(x); w = look(x); assert (w["state"], w["mine"]) == ("won", "first") and w["payBy"] > M.now_ms(); bid(x, 90000, x.other, 409); assert look(x, x.other)["payBy"] is None
    assert product(x, x.other)["stock"] == 0; p = product(x); assert p["price"] == 10000 and p["stock"] == 1
    ok(put(x, x.rice, 1)); c = ok(x.c.get("/shop/cart", headers=x.buyer)); assert c["parts"][0]["lines"][0]["price"] == 10000
    o = buy(x); assert value(x)["order"] == o["id"] and look(x)["state"] == "sold"; assert product(x)["price"] == 5000 and product(x, x.other)["stock"] == 4      # the others are sold at the usual price again

def test_who_wins_and_does_not_order(x):
    with SessionLocal() as db: me = db.scalar(select(M.User.id).where(M.User.handle == ok(x.c.get("/me", headers=x.buyer))["handle"]))
    for n in range(2):
        lot(x); bid(x, 10000); end(x); assert look(x)["state"] == "won"; change(x, payBy=M.now_ms() - 1); assert look(x)["state"] == "unpaid" and product(x)["price"] == 5000 and product(x)["stock"] == 5
    lot(x); assert "did not order" in x.c.post(f"/shop/products/{x.rice}/bid", headers=x.buyer, json={"most": 10000}).text
    with SessionLocal() as db: L.erase(db, me); db.commit()
    bid(x, 10000)

def test_the_clock_nobody_and_staff(x):
    lot(x); end(x)
    with SessionLocal() as db: assert L.sweep(db) == 1 and L.sweep(db) == 0
    assert value(x)["state"] == "unsold" and product(x)["stock"] == 5; assert lot(x)["state"] == "open"; assert store(x)["lot"]["state"] == "stopped"
    lot(x); bid(x, 30000); d = ok(x.c.get("/admin/shop/desks/live-bids", headers=x.admin)); assert [r["id"] for r in d["rows"]] == [x.rice]
    one = ok(x.c.get(f"/admin/shop/desks/live-bids/{x.rice}", headers=x.admin)); assert "₹300" not in str(one["facts"]) and one["actions"]   # the buyer's most (₹300) stays private; a bare "300" also sits inside the end time
    ok(x.c.post(f"/admin/shop/desks/live-bids/{x.rice}", headers=x.admin, json={"action": "stop", "reason": "a test", "values": {}})); assert look(x)["state"] == "stopped" and product(x)["price"] == 5000

def test_what_can_be_bid_on(x):
    assert x.c.put(f"/shop/stores/{x.sid}/products/{x.rice}/bid", headers=x.buyer, json={"start": 10000}).status_code == 404
    store(x, code=422, start=10050); store(x, code=422, start=10000, minutes=1); now = M.now_ms(); lot(x, **{"from": now + 3_600_000}); bid(x, 10000, code=409); assert product(x)["stock"] == 5      # not begun: sold as usual

def test_somebody_leaves(x):
    lot(x); two = u(x.c, "u2"); bid(x, 20000, two); bid(x, 50000); assert look(x)["price"] == 21000; me = value(x)["top"]
    with SessionLocal() as db: L.erase(db, me); db.commit()
    v = value(x); assert (v["now"], v["n"], v["most"]) == (10000, 1, 20000) and look(x, two)["mine"] == "first"

def test_two_at_the_same_moment(x):
    lot(x); two = u(x.c, "u2"); hs = [x.buyer, two, x.other]; out = []
    ts = [threading.Thread(target=lambda h=h, m=m: out.append(x.c.post(f"/shop/products/{x.rice}/bid", headers=h, json={"most": m}).status_code)) for h, m in zip(hs, (20000, 30000, 40000))]
    for t in ts: t.start()
    for t in ts: t.join()
    v = value(x); assert v["most"] == 40000 and look(x, x.other)["mine"] == "first" and v["now"] <= 31000 and v["n"] == out.count(200)
