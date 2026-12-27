"""Times and codes of an order (shop_order_times.py, OFF)."""
import json
import pytest
from sqlalchemy import select
from app import crypto_store as C, models as M, models_shop as S, shop_drivers as D, shop_order_times as X
from app.config_resolver import BASE
from app.db import SessionLocal
from app.kvutil import kv_put
from app.models_shop_drivers import ShopJob
from tests.test_shop_drivers import driver, go, people      # noqa: F401
from tests.test_v6 import upload_png as photo
from tests.test_shop_orders import buy, do, ok, put, shop      # noqa: F401

MIN, HOUR = 60_000, 3_600_000
R = {"pack": 10, "pick": 5, "late": 5}
def count(now, **k): return X.reckon(**{**dict(steps={}, rule=R, way="quick", trip=8, later=None, cook=None, job=None, over=False), **k}, now=now * MIN)
def short(t): return {k: tuple(None if x is None else x // MIN for x in (v["about"], v["at"])) + (v["late"],) for k, v in t.items()}

def test_counting():
    none = {k: (None, None, 0) for k in ("ready", "picked", "arrive")}; yes = {"accepted": 0}
    assert short(count(1)) == none and short(count(1, steps=yes, rule={**R, "pack": None})) == none      # nothing is made up
    assert short(count(1, steps=yes)) == {"ready": (10, None, 0), "picked": (15, None, 0), "arrive": (23, None, 0)}
    assert short(count(1, steps=yes, rule={**R, "pick": None}))["arrive"] == (None, None, 0) and short(count(1, steps=yes, trip=None))["arrive"] == (None, None, 0)
    assert short(count(1, steps=yes, cook={"from": 0, "minutes": 20}))["ready"] == (20, None, 10)      # the kitchen says longer than the rule: late by ten
    assert short(count(12, steps=yes))["ready"] == (None, None, 0) and short(count(16, steps=yes))["ready"] == (None, None, 6)      # a guess that has passed goes, late grows
    assert [short(count(12, steps=yes))[k][0] for k in ("picked", "arrive")] == [None, None]      # and nothing is guessed on top of it
    out = {**yes, "packed": 12 * MIN, "picked_up": 20 * MIN}; assert short(count(21, steps=out)) == {"ready": (None, 12, 0), "picked": (None, 20, 5), "arrive": (28, None, 5)}
    assert short(count(22, steps=out, job={"live": {"at": 21 * MIN, "left": 3}, "due": None}))["arrive"] == (24, None, 0) and short(count(22, steps=out, job={"live": None, "due": 50 * MIN}))["arrive"] == (50, None, 27)
    assert short(count(99, steps={**out, "delivered": 30 * MIN}, over=True))["arrive"] == (None, 30, 7) and short(count(99, steps=yes, over=True)) == none      # cancelled: no late that goes on
    assert short(count(1, steps=yes, way="collect"))["arrive"] == (None, None, 0) and short(count(1, steps=yes, way="courier", trip=None))["ready"] == (10, None, 0)
    assert short(count(1, steps=yes, later=300 * MIN)) == {"ready": (None, None, 0), "picked": (None, None, 0), "arrive": (300, None, 0)}

@pytest.fixture
def both(shop, people, monkeypatch):      # noqa: F811
    """The same store with LoopVib's drivers and everything on."""
    assert "shopHandCode" in X.PARTS
    for f in (*X.PARTS, "shopDrivers", "shopLiveMap"): monkeypatch.setitem(BASE["features"], f, True)
    x = shop
    with SessionLocal() as db: s = db.get(S.ShopStore, x.sid); s.self_delivery = False; kv_put(db, "shop", "times", {"IN": {"packQuickMin": 10, "pickMin": 5}}); db.commit()
    (x.d, x.did), (x.d2, x.did2) = people[1], people[2]      # people[0] is the store's owner
    for i in (x.did, x.did2): driver(i, works=["stores", "food", "parcels"], allowed=["stores", "food", "parcels"], pin="560001", lat=12.97, lng=77.59)
    for h in (x.d, x.d2): ok(x.c.post("/me/driver/online", headers=h, json={"on": True}))
    yield x
    with SessionLocal() as db: kv_put(db, "shop", "times", {}); db.commit()

def order(x, way=None):
    assert put(x, x.rice, 1).status_code == 200
    if way: ok(x.c.put("/shop/cart", headers=x.buyer, json={"ways": {x.sid: way}}))
    return buy(x)
def part(x, p): return ok(x.c.get(f"/shop/stores/{x.sid}/orders/{p}", headers=x.seller))
def mine(x, o): return ok(x.c.get(f"/shop/orders/{o}", headers=x.buyer))["parts"][0]
def packed(x):
    o = order(x); p = o["parts"][0]["id"]; do(x, p, "accept"); do(x, p, "packed", media=[photo(x.c, x.seller)])
    with SessionLocal() as db: return o["id"], o["number"], p, db.scalar(select(ShopJob.id).where(ShopJob.order_ref == p))

def test_the_store_hands_it_to_the_right_driver(both):
    x = both; o, num, p, j = packed(x); assert part(x, p)["needs"] == {"handover": False, "door": True, "collect": False} and part(x, p)["handCode"] is None
    t = ok(x.c.post(f"/shop-jobs/{j}/take", headers=x.d)); v = part(x, p); code = v["handCode"]; assert t["number"] == num and t["needs"] == {"handover": True, "door": True, "collect": False} and len(code) == 4 and code.isdigit()
    with SessionLocal() as db: q = db.get(S.ShopOrderPart, p).quote; assert q["hand"] != code and code not in json.dumps(q["rules"])
    seen = [ok(x.c.post("/me/driver/jobs", headers=x.d, json={})), ok(x.c.get(f"/shop/stores/{x.sid}/orders", headers=x.seller)), mine(x, o)]
    assert "handCode" not in json.dumps(seen) and f'"{code}"' not in json.dumps(seen)      # nowhere but on the store's own page
    bad = f"{(int(code) + 1) % 10_000:04d}"; go(x.c, x.d, j, "picked", 400); go(x.c, x.d, j, "picked", 400, code=bad)
    with SessionLocal() as db: assert db.get(S.ShopOrderPart, p).code_tries == 2 and db.get(ShopJob, j).state == "taken"
    ok(x.c.post(f"/shop-jobs/{j}/release", headers=x.d)); assert part(x, p)["handCode"] is None; ok(x.c.post(f"/shop-jobs/{j}/take", headers=x.d2)); new = part(x, p)["handCode"]; assert new      # another driver, another code
    with SessionLocal() as db: db.get(S.ShopOrderPart, p).code_tries = 5; db.commit()
    go(x.c, x.d2, j, "picked", 409, code=new); assert part(x, p)["handStuck"] is True
    assert x.c.post(f"/shop/stores/{x.sid}/hand-code/{p}", headers=x.buyer).status_code == 404; last = ok(x.c.post(f"/shop/stores/{x.sid}/hand-code/{p}", headers=x.seller)); assert last["handStuck"] is False
    r = go(x.c, x.d2, j, "picked", code=last["handCode"]); assert r["needs"]["handover"] is False and part(x, p)["handCode"] is None and x.c.post(f"/shop/stores/{x.sid}/hand-code/{p}", headers=x.seller).status_code == 409
    with SessionLocal() as db: a = db.get(S.ShopOrderPart, p); assert a.state == "picked_up" and "hand" not in a.quote and a.code_tries == 0

def test_three_people_see_the_same_times(both, monkeypatch):
    x = both; o, num, p, j = packed(x); ok(x.c.post(f"/shop-jobs/{j}/take", headers=x.d)); a, b = mine(x, o)["times"], part(x, p)["times"]; c = ok(x.c.post("/me/driver/jobs", headers=x.d, json={}))["running"][0]["times"]
    assert a == b == c and a["ready"]["at"] and a["picked"]["about"] and a["arrive"]["about"] > a["picked"]["about"]
    go(x.c, x.d, j, "picked", code=part(x, p)["handCode"]); m = mine(x, o); assert m["times"]["picked"]["at"] and m["driver"]["minutes"] >= 1
    monkeypatch.setitem(BASE["features"], "shopTimesShown", False); assert mine(x, o)["times"] is None and part(x, p)["times"] is None and mine(x, o)["driver"]["minutes"] is None

def test_the_admins_rule_holds_for_the_next_order(both):
    x = both; old = packed(x)
    with SessionLocal() as db: kv_put(db, "shop", "times", {"IN": {"codeDoorQuick": 0}, f"store:{x.sid}": {"codeHandQuick": 0}}); db.commit()
    assert mine(x, old[0])["doorCode"] and mine(x, old[0])["times"]["picked"]["about"]      # it keeps what it was made with
    o, num, p, j = packed(x); m = mine(x, o); assert m["doorCode"] is None and m["needs"]["door"] is False and m["times"]["picked"]["about"] is None
    t = ok(x.c.post(f"/shop-jobs/{j}/take", headers=x.d)); assert t["needs"] == {"handover": False, "door": False, "collect": False}
    cash = t["cashPaise"]; go(x.c, x.d, j, "picked"); go(x.c, x.d, j, "at_door"); go(x.c, x.d, j, "delivered", 422, cashPaise=cash)      # no code at this door: a photo is the proof
    ok(x.c.post(f"/shop-jobs/{j}/photo", headers=x.d, json={"photo": photo(x.c, x.d)})); go(x.c, x.d, j, "delivered", cashPaise=cash)
    with SessionLocal() as db: assert db.get(S.ShopOrderPart, p).state == "delivered"

def test_collecting_without_a_code_needs_a_photo(both):
    x = both
    with SessionLocal() as db: kv_put(db, "shop", "times", {"IN": {"codeCollect": 0}}); db.commit()
    o = order(x, way="collect"); p = o["parts"][0]["id"]; do(x, p, "accept"); do(x, p, "packed", media=[photo(x.c, x.seller)]); assert mine(x, o["id"])["collect"] is None and part(x, p)["needs"]["collect"] is False
    do(x, p, "delivered", 422); do(x, p, "delivered", media=[photo(x.c, x.seller)]); assert mine(x, o["id"])["state"] == "delivered"

def test_off_changes_nothing(shop, people):      # noqa: F811
    x = shop; o = order(x); p = o["parts"][0]["id"]; v = mine(x, o["id"]); assert v["times"] is None and v["needs"] == {"handover": False, "door": True, "collect": False}
    do(x, p, "accept"); do(x, p, "packed", media=[photo(x.c, x.seller)]); w = part(x, p); assert w["times"] is None and w["handCode"] is None and x.c.post(f"/shop/stores/{x.sid}/hand-code/{p}", headers=x.seller).status_code == 409
