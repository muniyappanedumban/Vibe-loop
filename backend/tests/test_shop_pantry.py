"""Ingredients of a store (owner 27 Dec, shopPantry OFF): units, price, batches with end dates, low notice, waste, count, what a dish needs, and orders that use and give back once."""
import datetime as dt, threading
import pytest
from sqlalchemy import func, select
from app import models as M, models_food as F, models_shop as S, shop_orders as OR, shop_pantry as PY
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import buy, do, k, ok, put, shop  # noqa: F401  shop is the fixture


@pytest.fixture
def x(shop, monkeypatch):  # noqa: F811
    monkeypatch.setitem(BASE["features"], PY.PART, True); shop.u = f"/shop/stores/{shop.sid}/pantry"; return shop
def add(x, name="Flour", unit="kg", qty=1000, **f): return ok(x.c.post(x.u, headers=x.seller, json={"name": name, "unit": unit, "qty": qty, "key": k(), **f}))
def move(x, i, kind, qty, want=200, **f): return ok(x.c.post(f"{x.u}/{i}/moves", headers=x.seller, json={"kind": kind, "qty": qty, "key": k(), **f}), want)
def needs(x, pid, *parts): return ok(x.c.put(f"{x.u}/dishes/{pid}", headers=x.seller, json={"parts": [{"itemId": i, "qty": q} for i, q in parts]}))
def mode(x, m="linked", **f): return ok(x.c.put(f"{x.u}/settings", headers=x.seller, json={"mode": m, **f}))
def card(x, pid): return ok(x.c.get(f"/shop/products/{pid}", headers=x.buyer))
def notes(title):
    with SessionLocal() as db: return db.scalar(select(func.count()).select_from(M.Notice).where(M.Notice.title == title, M.Notice.route == "ShopStorePantry"))


def test_off_is_gone_and_only_its_people(shop, monkeypatch):  # noqa: F811
    u = f"/shop/stores/{shop.sid}/pantry"; assert shop.c.get(u, headers=shop.seller).status_code == 404 and shop.c.post(u, headers=shop.seller, json={"name": "Flour", "unit": "kg", "key": k()}).status_code == 404
    monkeypatch.setitem(BASE["features"], PY.PART, True); assert ok(shop.c.get(u, headers=shop.seller))["mode"] == "hand" and shop.c.get(u, headers=shop.other).status_code == 404

def test_goods_price_waste_and_count(x):
    key = k(); b = {"name": " Wheat  flour ", "unit": "kg", "qty": 2000, "price": 4000, "low": 1000, "key": key}; a = ok(x.c.post(x.u, headers=x.seller, json=b)); assert ok(x.c.post(x.u, headers=x.seller, json=b))["id"] == a["id"] and a["name"] == "Wheat flour" and a["countedAt"]
    assert x.c.post(x.u, headers=x.seller, json={**b, "name": "wheat FLOUR", "key": k()}).status_code == 409
    key = k(); r = [ok(x.c.post(f"{x.u}/{a['id']}/moves", headers=x.seller, json={"kind": "in", "qty": 2000, "cost": 12000, "key": key})) for _ in "ab"][1]; assert r["qty"] == 4000 and r["price"] == 5000      # 2 kg at 40 and 2 kg at 60
    move(x, a["id"], "wasted", 500, 422); move(x, a["id"], "wasted", 9000, 409, why="burnt"); r = move(x, a["id"], "wasted", 500, why="burnt", note="oven"); assert r["qty"] == 3500
    w = ok(x.c.get(f"{x.u}/waste", headers=x.seller)); assert w["cost"] == 2500 and w["withoutPrice"] == 0 and w["why"][0] == {"id": "burnt", "name": "Burnt or cooked wrong", "times": 1, "cost": 2500} and w["items"][0]["qty"] == 500
    r = move(x, a["id"], "counted", 3000); assert r["qty"] == 3000 and not r["isLow"]
    n = add(x, "Salt", "g", 5000); move(x, n["id"], "wasted", 1000, why="dropped"); w = ok(x.c.get(f"{x.u}/waste", headers=x.seller)); assert w["cost"] == 2500 and w["withoutPrice"] == 1      # no price: said, never guessed
    d = ok(x.c.get(f"{x.u}/{a['id']}", headers=x.seller)); assert [m["kind"] for m in d["moves"]] == ["counted", "wasted", "in", "counted"] and d["moves"][0]["qty"] == -500

def test_low_is_told_once(x):
    a = add(x, "Milk", "l", 5000, low=2000); had = notes("An ingredient runs low"); move(x, a["id"], "wasted", 3500, why="spoiled"); move(x, a["id"], "wasted", 500, why="spoiled"); assert notes("An ingredient runs low") == had + 1
    assert [i["name"] for i in ok(x.c.get(f"{x.u}?low=true", headers=x.seller))["items"]] == ["Milk"]
    move(x, a["id"], "in", 5000); move(x, a["id"], "wasted", 5000, why="ended"); assert notes("An ingredient runs low") == had + 2

def test_batches_and_the_morning_word(x, monkeypatch):
    t = PY.today(); d = lambda n: (t + dt.timedelta(days=n)).isoformat()  # noqa: E731
    a = add(x, "Paneer", "kg", 0); move(x, a["id"], "in", 2000, endsOn=d(1)); move(x, a["id"], "in", 3000, endsOn=d(20)); r = move(x, a["id"], "wasted", 1500, why="spoiled")
    assert [(b["ends"], b["qty"]) for b in r["batches"]] == [(d(1), 500), (d(20), 3000)] and not any(b["soon"] for b in r["batches"])      # what ends first is used first; no days chosen: nothing is "soon"
    morning = int(dt.datetime.combine(t, dt.time(9), tzinfo=PY.B.IST).timestamp() * 1000); monkeypatch.setattr(M, "now_ms", lambda: morning); had = notes("Ingredients that end soon")
    with SessionLocal() as db: PY.sweep(db)
    assert notes("Ingredients that end soon") == had; mode(x, "hand", endDays=3)
    for _ in "ab":
        with SessionLocal() as db: PY.sweep(db)
    assert notes("Ingredients that end soon") == had + 1 and [b["soon"] for b in ok(x.c.get(f"{x.u}/{a['id']}", headers=x.seller))["batches"]] == [True, False]

def test_a_dish_turns_itself_off_only_when_linked(x):
    a = add(x, "Lentils", "kg", 450); r = needs(x, x.dal, (a["id"], 200)); assert r["parts"][0]["qty"] == 200 and not r["off"]
    move(x, a["id"], "wasted", 300, why="spoiled"); assert card(x, x.dal)["stock"] is None      # by hand: nothing happens by itself
    mode(x); assert card(x, x.dal)["stock"] == 0 and next(i for i in ok(x.c.get("/shop/search?q=dal", headers=x.buyer))["items"])["stock"] == 0
    assert next(i for i in ok(x.c.get(f"{x.u}/dishes", headers=x.seller))["items"] if i["id"] == x.dal)["off"] and ok(put(x, x.dal, 1))["parts"][0]["lines"][0]["problem"] == "Sold out"
    move(x, a["id"], "in", 450); assert card(x, x.dal)["stock"] is None      # three can be made: nobody is told a number
    assert ok(put(x, x.dal, 5))["parts"][0]["lines"][0]["problem"] == "Only 3 left" and not ok(put(x, x.dal, 3))["parts"][0]["lines"][0]["problem"]
    never = add(x, "Ghee", "g", None); needs(x, x.dal, (a["id"], 200), (never["id"], 5)); assert card(x, x.dal)["stock"] is None and never["countAgain"]      # never counted: says nothing
    assert x.c.delete(f"{x.u}/{a['id']}", headers=x.seller).status_code == 409; needs(x, x.dal); assert ok(x.c.delete(f"{x.u}/{a['id']}", headers=x.seller)) == {"ok": True}

def test_an_order_uses_once_and_gives_back_once(x, monkeypatch):
    a = add(x, "Lentils", "kg", 1000, price=10000); needs(x, x.dal, (a["id"], 200)); mode(x); q = lambda: ok(x.c.get(f"{x.u}/{a['id']}", headers=x.seller))["qty"]  # noqa: E731
    ok(put(x, x.dal, 2)); p = buy(x)["parts"][0]["id"]; assert q() == 1000; do(x, p, "accept"); do(x, p, "accept"); assert q() == 600
    monkeypatch.setitem(BASE["features"], PY.PART, False)      # switched off meanwhile: what was begun is finished
    with SessionLocal() as db: OR.move(db, p, "cancelled", "", "S", "No gas today"); db.commit(); OR.move(db, p, "cancelled", "", "S", "No gas today"); db.commit()
    monkeypatch.setitem(BASE["features"], PY.PART, True); assert q() == 1000 and [m["kind"] for m in ok(x.c.get(f"{x.u}/{a['id']}", headers=x.seller))["moves"]][:2] == ["back", "used"]
    ok(put(x, x.dal, 1)); p = buy(x)["parts"][0]["id"]; do(x, p, "refuse", why="Too busy"); assert q() == 1000      # refused before it was accepted: nothing was used

def test_two_orders_at_the_same_moment(x):
    """Enough for three, two orders of two: both are counted, never below nothing, and the store is told to count."""
    a = add(x, "Lentils", "kg", 600); needs(x, x.dal, (a["id"], 200)); mode(x); ids = []; had = notes("Count your ingredients")
    for h in (x.buyer, x.other): ok(put(x, x.dal, 2, h)); ids.append(buy(x, h)["parts"][0]["id"])
    gate = threading.Barrier(2, timeout=20); got = []
    def go(p): gate.wait(); got.append(x.c.post(f"/shop/stores/{x.sid}/orders/{p}/accept", headers=x.seller, json={}).status_code)
    ts = [threading.Thread(target=go, args=(p,)) for p in ids]; [t.start() for t in ts]; [t.join() for t in ts]
    d = ok(x.c.get(f"{x.u}/{a['id']}", headers=x.seller)); assert got == [200, 200] and d["qty"] == 0 and sorted(m["qty"] for m in d["moves"] if m["kind"] == "used") == [-400, -200] and notes("Count your ingredients") == had + 1

def test_the_same_waste_twice_at_once(x):
    a = add(x, "Eggs", "piece", 10_000); key = k(); gate = threading.Barrier(2, timeout=20); got = []
    def go(): gate.wait(); got.append(x.c.post(f"{x.u}/{a['id']}/moves", headers=x.seller, json={"kind": "wasted", "qty": 6000, "why": "dropped", "key": key}).status_code)
    ts = [threading.Thread(target=go) for _ in "ab"]; [t.start() for t in ts]; [t.join() for t in ts]
    assert got == [200, 200] and ok(x.c.get(f"{x.u}/{a['id']}", headers=x.seller))["qty"] == 4000

def test_who_leaves(x):
    a = add(x, "Rice flour", "kg", 1000); needs(x, x.dal, (a["id"], 1))
    from app.routes_trust import DETACH; assert ("pantry_moves", "by_id") in DETACH
    with SessionLocal() as db: PY.erase(db, db.get(S.ShopStore, x.sid).owner_id); db.commit(); assert not any(db.scalar(select(func.count()).select_from(t).where(t.store_id == x.sid)) for t in (F.PantryItem, F.PantryMove, F.PantryPart))
