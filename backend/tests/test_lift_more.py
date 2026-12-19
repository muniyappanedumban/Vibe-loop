"""vibeloop6 19 Dec: split the fare, driver targets, rest for drivers (all OFF by default)."""
from app import lift_more as LM, models as M, shop_base as B
from app.db import SessionLocal
from app.kvutil import kv_put
from tests.test_lift import lift, ok, want, yes      # noqa: F401
from tests.test_shop_drivers import people      # noqa: F401

def test_split_shows_each_part(lift):      # noqa: F811
    o = want(lift, service="car", seats=2); yes(lift, o, price=None)
    r = ok(lift.c.post(f"/lift/orders/{o['id']}/split", headers=lift.u, json={"people": [lift.did]}))
    assert r["split"]["n"] == 2 and r["split"]["names"]
    assert lift.c.post(f"/lift/orders/{o['id']}/split", headers=lift.u, json={"people": ["nobody"]}).status_code == 422

def test_rest_stops_a_yes(lift, monkeypatch):      # noqa: F811
    monkeypatch.setattr(LM, "driven_min", lambda db, uid, now: 10_000)
    o = want(lift); yes(lift, o, code=409)
    monkeypatch.setattr(LM, "driven_min", lambda db, uid, now: 0); yes(lift, o)

def test_target_progress(lift):      # noqa: F811
    assert ok(lift.c.get("/lift/incentive", headers=lift.d)) == {"on": False}      # no target set
    with SessionLocal() as db: kv_put(db, "shop", "settings", {**B.settings(db), "liftTargetTrips": 5, "liftTargetRupees": 300}); db.commit()
    try:
        r = ok(lift.c.get("/lift/incentive", headers=lift.d)); assert r["on"] and r["trips"] == 5 and r["done"] == 0 and r["rupees"] == 300 and not r["reached"]
    finally:
        with SessionLocal() as db: kv_put(db, "shop", "settings", {**B.settings(db), "liftTargetTrips": 0}); db.commit()
