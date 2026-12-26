"""Repairs of 27 Dec: a driver has one kind of work at a time (a ride or a delivery, never both), and no delivery ends without a proof."""
import threading
import pytest
from app import models as M, models_lift as L
from app.db import SessionLocal
from app.models_shop_drivers import ShopDriver, ShopJob
from tests.test_lift import do, lift, pick, want, yes      # noqa: F401
from tests.test_shop_drivers import driver, go, job, people      # noqa: F401
from tests.test_shop_proof import photo
pytestmark = pytest.mark.usefixtures("dated")

def both(uid):
    with SessionLocal() as db: d = db.get(ShopDriver, uid); d.works = d.allowed = ["rides", "stores"]; db.commit()

def test_on_a_ride_no_delivery(lift):      # noqa: F811
    x = lift; x.m.fee = {"amount": 0, "gst": 0}; both(x.did); j = job("sop_r1"); o = want(x); yes(x, o); pick(x, o)
    assert x.c.post(f"/shop-jobs/{j}/take", headers=x.d).json()["detail"].startswith("You have a ride") and x.c.post("/me/driver/jobs", headers=x.d, json={}).json()["free"] == []
    with SessionLocal() as db:
        from app import shop_drivers as D
        assert x.did not in D._free(db, db.get(ShopJob, j))
    p = x.c.get(f"/lift/orders/{o['id']}", headers=x.u).json(); do(x, o, "here"); do(x, o, "riding", code=p["code"]); do(x, o, "done"); assert x.c.post(f"/shop-jobs/{j}/take", headers=x.d).status_code == 200

def test_on_a_delivery_no_ride_now_but_tomorrow(lift):      # noqa: F811
    x = lift; x.m.fee = {"amount": 0, "gst": 0}; both(x.did); a = want(x); yes(x, a); later = want(x, x.u2, laterAt=M.now_ms() + 86_400_000); yes(x, later)
    j = job("sop_r2"); assert x.c.post(f"/shop-jobs/{j}/take", headers=x.d).status_code == 200      # a yes alone holds nobody
    assert x.c.post(f"/lift/orders/{a['id']}/pick", headers=x.u, json={"answerId": x.c.get(f"/lift/orders/{a['id']}", headers=x.u).json()["answers"][0]["id"]}).status_code == 409
    assert pick(x, later, x.u2)["state"] == "booked"      # tomorrow is free
    n = want(x)["asked"]; assert n == 1      # only the other driver is asked now

def test_ride_and_delivery_at_the_same_moment(lift):      # noqa: F811
    x = lift; x.m.fee = {"amount": 0, "gst": 0}; both(x.did)
    for i in range(4):
        o = want(x, x.u if i % 2 else x.u2); h = x.u if i % 2 else x.u2; yes(x, o); j = job(f"sop_p{i}"); aid = x.c.get(f"/lift/orders/{o['id']}", headers=h).json()["answers"][0]["id"]; gate = threading.Barrier(2); out = {}
        def ride(): gate.wait(10); out["ride"] = x.c.post(f"/lift/orders/{o['id']}/pick", headers=h, json={"answerId": aid}).status_code
        def bring(): gate.wait(10); out["job"] = x.c.post(f"/shop-jobs/{j}/take", headers=x.d).status_code
        ts = [threading.Thread(target=f) for f in (ride, bring)]; [t.start() for t in ts]; [t.join(30) for t in ts]; assert sorted(out.values()) == [200, 409], out
        with SessionLocal() as db: db.query(ShopJob).delete(); db.query(L.LiftAnswer).delete(); db.query(L.LiftOrder).delete(); db.commit()

def test_no_code_needs_a_photo(client, people):      # noqa: F811
    (h, uid), _, (hb, buyer), _ = people; driver(uid); client.post("/me/driver/online", headers=h, json={"on": True}); j = job("sop_n1", buyer_id=buyer, code=""); client.post(f"/shop-jobs/{j}/take", headers=h); go(client, h, j, "picked")
    pic = {"photo": photo(uid)}; assert client.post(f"/shop-jobs/{j}/photo", headers=h, json=pic).status_code == 404      # at the door, not before
    v = go(client, h, j, "at_door"); assert v["needsPhoto"] and not v["photoThere"]; go(client, h, j, "delivered", 422)
    assert client.post(f"/shop-jobs/{j}/photo", headers=hb, json=pic).status_code == 404 and client.post(f"/shop-jobs/{j}/photo", headers=h, json={"photo": photo(buyer)}).status_code == 400
    assert client.post(f"/shop-jobs/{j}/photo", headers=h, json=pic).status_code == 200; go(client, h, j, "delivered")
    with SessionLocal() as db: assert db.get(ShopJob, j).steps[-1]["proof"] == "photo"
    k = job("sop_n2", buyer_id=buyer); client.post(f"/shop-jobs/{k}/take", headers=h); go(client, h, k, "picked"); go(client, h, k, "at_door"); assert client.post(f"/shop-jobs/{k}/photo", headers=h, json={"photo": photo(uid)}).status_code == 404      # a code is asked: a photo doesn't replace it
    go(client, h, k, "delivered", 400); go(client, h, k, "delivered", code="4821")
    with SessionLocal() as db: assert db.get(ShopJob, k).steps[-1]["proof"] == "code"
