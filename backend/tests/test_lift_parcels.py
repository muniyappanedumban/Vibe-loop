"""Parcels with people on the way (lift_parcels.py): nothing without sizes, a photo and a yes to the rules; a photo at each hand-over; nobody else opens them."""
import itertools
import pytest
from app import lift as F, lift_parcels as LP, models as M, models_lift as L
from app.db import SessionLocal
from tests.test_lift import A, B, do, lift, ok, pay, pick, see, want, yes      # noqa: F401
from tests.test_shop_drivers import people      # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")
N = itertools.count(1)

def photo(uid, public=False):
    with SessionLocal() as db: f = M.MediaFile(id=f"mlp{next(N)}x", owner_id=uid, kind="image", mime="image/jpeg", size=10, public=public, scan_status="clean", at=M.now_ms()); db.add(f); db.commit(); return f"/media/{f.id}.jpg"
def rules(**v):
    with SessionLocal() as db: LP.save(db, v); db.commit()
@pytest.fixture()
def parcels(lift):      # noqa: F811
    rules(small=3, medium=10, large=None)
    with SessionLocal() as db:
        for v in lift.v.values(): db.get(L.LiftVehicle, v).parcel_kg = 2 if v == lift.v["bike2"] else 20
        db.commit()
    yield lift
    with SessionLocal() as db: db.delete(db.get(M.KV, (LP.NS, LP.KEY))); db.commit()
def box(x, **f): return {"size": "small", "kg": 2, "what": "Books", "to": "Meena", "photo": photo(x.uid), "allowed": True, **f}

def test_rules_come_from_the_admin(lift, monkeypatch):      # noqa: F811
    monkeypatch.setattr(F, "_parcels_ready", LP.ready); x = lift; assert "parcel" not in {s["key"] for s in ok(x.c.get("/lift?lat=12&lng=78", headers=x.u))["services"]} and ok(x.c.get("/lift/parcels/rules", headers=x.u))["ready"] is False; want(x, service="parcel", parcel=box(x), code=409)
    with SessionLocal() as db: assert [f["value"] for f in LP.fields(db)][:3] == [None] * 3
    for bad in ({"small": 0}, {"small": 2.5}, {"small": True}, {"never": " "}, {"huge": 4}):
        with pytest.raises(Exception) as e: rules(**bad)
        assert e.value.status_code == 422, bad
    rules(small=3); r = ok(x.c.get("/lift/parcels/rules", headers=x.u)); assert r["ready"] and [(s["key"], s["kg"]) for s in r["sizes"]] == [("small", 3)] and "gas" in r["never"]; rules(small=None)

def test_what_can_not_be_sent(parcels):
    x = parcels
    for f in ({"kg": 4}, {"size": "large"}, {"allowed": False}, {"what": " "}, {"to": ""}, {"photo": photo(x.did)}, {"photo": "/media/nothere.jpg"}): want(x, service="parcel", parcel=box(x, **f), code=422)
    want(x, service="parcel", parcel=box(x, photo=photo(x.uid, True)), code=409); want(x, service="parcel", code=422)

def test_a_photo_at_every_hand_over(parcels):
    x = parcels; x.m.fee = {"amount": 0, "gst": 0}; b = box(x); o = want(x, service="parcel", parcel=b); want(x, x.u, service="parcel", parcel=box(x, photo=b["photo"]), code=409)      # one photo, one parcel
    w = ok(x.c.get("/lift/work", headers=x.d))["asked"][0]; assert w["parcel"] == {"size": "small", "kg": 2, "what": "Books"}
    assert set(see(x, o)["parts"]) <= {"liftSpot"} and x.c.post(f"/lift/orders/{o['id']}/notes", headers=x.u, json={"bag": "S"}).status_code == 409      # bags, pets and stops are for people
    url = f"/lift/orders/{o['id']}/parcel"; assert x.c.get(url, headers=x.d).status_code == 404 and ok(x.c.get(url, headers=x.u))["photo"].startswith(b["photo"])
    yes(x, o); pick(x, o); s = see(x, o); assert s["state"] == "booked" and s["code"] and s["endCode"] and ok(x.c.get(url, headers=x.d))["to"] == "Meena" and x.c.get(url, headers=x.u2).status_code == 404
    do(x, o, "here"); assert ok(x.c.get(url, headers=x.d))["needs"] == "riding" and ok(x.c.get(url, headers=x.u))["needs"] is None
    do(x, o, "riding", 409, code=s["code"]); do(x, o, "riding", 422, code=s["code"], photo=photo(x.uid)); do(x, o, "riding", code=s["code"], photo=(p1 := photo(x.did)))
    do(x, o, "done", 409, code=s["endCode"]); do(x, o, "done", 409, code=s["endCode"], photo=p1); do(x, o, "done", code=s["endCode"], photo=photo(x.did))
    r = ok(x.c.get(url, headers=x.u)); assert [q["to"] for q in r["steps"]] == ["riding", "done"] and all(q["photo"] for q in r["steps"]) and r["needs"] is None
    links = [r["photo"], *(q["photo"] for q in r["steps"])]; assert all("vsig=" in q for q in links) and "vsig=" in ok(x.c.get(url, headers=x.d))["photo"]      # each side opens the other's photo with its own link
    with SessionLocal() as db: assert {(f.public, f.scope) for q in links if (f := db.get(M.MediaFile, q[7:].split(".")[0]))} == {(True, "audience")}      # and nobody else
    with SessionLocal() as db:
        assert LP.may_see(db, db.get(M.User, x.did), o["id"]) and LP.sweep(db) == 0
        db.get(L.LiftOrder, o["id"]).state_at = 1; db.commit(); assert LP.sweep(db) == 1 and LP.sweep(db) == 0 and db.get(M.MediaFile, b["photo"][7:].split(".")[0]) is None
    r = ok(x.c.get(url, headers=x.u)); assert r["what"] == "Books" and r["photo"] is None and r["steps"] == []

def test_a_heavy_one_is_not_offered_to_a_small_vehicle(parcels):
    x = parcels; o = want(x, service="parcel", parcel=box(x, size="medium", kg=8)); assert o["asked"] == 1 and [q["id"] for q in ok(x.c.get("/lift/work", headers=x.d2))["asked"]] == []
