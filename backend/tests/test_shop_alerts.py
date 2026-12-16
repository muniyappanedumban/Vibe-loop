"""A new order rings in the store (shopRing, OFF): for the people of the store who are told, until somebody answers; never when closed, quiet or switched off."""
import pytest
from sqlalchemy import select
from app import models as M, models_shop as S, ring, shop_alerts as A, shop_base as B
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_shop_orders import buy, do, ok, put, shop  # noqa: F401

ALL = {d: [["00:00", "24:00"]] for d in B.DAYS}
@pytest.fixture
def x(shop, monkeypatch):
    assert BASE["features"]["shopRing"] is False; x = shop; assert x.c.get(f"/shop/stores/{x.sid}/alerts", headers=x.seller).status_code in (403, 404); monkeypatch.setitem(BASE["features"], "shopRing", True)
    with SessionLocal() as db: s = db.get(S.ShopStore, x.sid); s.hours = ALL; db.commit(); x.boss = s.owner_id
    return x
def rings(part=None):
    with SessionLocal() as db: return [k for k in db.scalars(select(M.KV.key).where(M.KV.ns == ring.NS)) if part is None or k.endswith(part)]

def test_hours():
    at = lambda h: int(__import__("datetime").datetime(2026, 12, 16, h, 30, tzinfo=B.IST).timestamp() * 1000)  # noqa: E731
    v = {"from": "22:00", "to": "07:00"}; assert [A.quiet(v, at(h)) for h in (23, 3, 7, 12)] == [True, True, False, False] and not A.quiet({"from": None, "to": None}, at(3)) and A.quiet({"from": "13:00", "to": "15:00"}, at(14))

def test_rings_until_answered(x):
    put(x, x.rice, 1); p = buy(x)["parts"][0]["id"]; assert rings(p) == [f"{x.boss}:{A.rid(p)}"]
    r = ok(x.c.get("/me/rings", headers=x.seller))["items"][-1]; assert (r["route"], r["params"]) == ("ShopStoreOrder", {"id": x.sid, "part": p})
    do(x, p, "accept"); assert rings(p) == []

def test_closed_quiet_and_off(x):
    at = f"/shop/stores/{x.sid}/alerts"; new = lambda: (put(x, x.rice, 1), buy(x)["parts"][0]["id"])[1]  # noqa: E731
    v = ok(x.c.put(at, headers=x.seller, json={"person": x.boss, "personOn": False})); assert v["mayChange"] and [q["on"] for q in v["people"] if q["me"]] == [False] and rings(new()) == []
    ok(x.c.put(at, headers=x.seller, json={"personOn": True})); assert rings(new())
    ok(x.c.put(at, headers=x.seller, json={"on": False})); assert rings(new()) == []
    assert ok(x.c.put(at, headers=x.seller, json={"on": True, "from": "00:00", "to": "23:59"}))["from"] == "00:00" and x.c.put(at, headers=x.seller, json={"from": "25:00", "to": "07:00"}).status_code == 422 and x.c.put(at, headers=x.seller, json={"from": "22:00"}).status_code == 422
    assert ok(x.c.put(at, headers=x.seller, json={"noQuiet": True}))["from"] is None and x.c.get(at, headers=x.buyer).status_code in (403, 404)
