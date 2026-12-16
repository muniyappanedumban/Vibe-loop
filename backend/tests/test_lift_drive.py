"""Lift, the driver's side (lift_drive.py, OFF): vehicles with a sealed plate, the live place, the way that changed, ringing without the shop, and the day."""
from sqlalchemy import delete, select
from app import crypto_store as C, lift as F, lift_drive as X, models as M, models_lift as L, ring, shop_drivers as D
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_lift import A, B, do, k, lift, ok, pick, see, trip, want, yes      # noqa: F401
from tests.test_shop_drivers import people      # noqa: F401

def new(x, h=None, code=200, **f): return ok(x.c.post("/lift/vehicles", headers=h or x.d2, json={"key": k(), "kind": "car", **f}), code)

def test_off(client, riya):
    for m, p in (("get", "/lift/vehicles"), ("post", "/lift/vehicles")): assert client.request(m, p, headers=riya, json={"kind": "car"} if m == "post" else None).status_code == 404

def test_a_vehicle_from_the_draft_to_the_check(lift, monkeypatch):
    x = lift; monkeypatch.setattr("app.shop_base.files", lambda db, u, urls, most, had=(): list(urls or []))
    key = k(); a = new(x, key=key, name="Swift"); assert (a["state"], a["seats"], a["plate"]) == ("draft", 3, "") and new(x, key=key)["id"] == a["id"]      # the same tap twice
    p = f"/lift/vehicles/{a['id']}"; r = x.c.post(p + "/send", headers=x.d2); assert r.status_code == 422 and {"plate", "photos", "colour"} <= set(r.json()["detail"]["missing"])
    assert x.c.put(p, headers=x.d2, json={"plate": "hello"}).status_code == 422
    v = ok(x.c.put(p, headers=x.d2, json={"plate": "tn 37-cd 1234", "colour": "White", "seats": 6, "works": ["bike", "car", "way"], "perKm": 500, "photos": ["/media/a.jpg", "/media/b.jpg"]})); assert v["plate"] == "TN37CD1234" and v["works"] == ["car", "way"]      # a car is no bike
    with SessionLocal() as db: row = db.get(L.LiftVehicle, a["id"]); assert "TN37" not in row.plate_enc and C.decrypt(row.plate_enc) == "TN37CD1234" and "TN37" not in row.plate_hash
    assert new(x, h=x.d, code=409, plate="TN37CD1234")      # somebody else's running number
    assert ok(x.c.post(p + "/send", headers=x.d2))["state"] == "waiting" and x.c.put(p, headers=x.d2, json={"perKm": 1}).status_code == 409 and x.c.get(p, headers=x.d).status_code in (404, 405)
    with SessionLocal() as db: adm = db.scalar(select(M.User).where(M.User.role == "owner")) or db.scalar(select(M.User).where(M.User.role != "user")); F.decide_vehicle(db, adm, a["id"], "open"); db.commit()
    assert x.c.put(p, headers=x.d2, json={"plate": "TN37CD9999"}).status_code == 409 and ok(x.c.put(p, headers=x.d2, json={"perKm": 450, "works": ["way"]}))["works"] == ["way"]
    assert ok(x.c.post(p + "/end", headers=x.d2)) and a["id"] not in [i["id"] for i in ok(x.c.get("/lift/vehicles", headers=x.d2))["items"]] and new(x, h=x.d, plate="TN37CD1234")      # the number is free again

def test_only_your_own_and_never_while_it_runs(lift):
    x = lift; v = x.v["bike"]; assert x.c.put(f"/lift/vehicles/{v}", headers=x.d2, json={"perKm": 1}).status_code == 404
    o = want(x); yes(x, o); pick(x, o); F_paid(o); assert x.c.post(f"/lift/vehicles/{v}/end", headers=x.d).status_code == 409
def F_paid(o):
    with SessionLocal() as db: assert F.paid(db, o["id"], "pay_" + o["id"]); db.commit()

def test_the_place_lives_only_while_it_runs(lift, monkeypatch):
    x = lift; monkeypatch.setattr(D, "_places", lambda db, u: True); o = want(x); yes(x, o); pick(x, o); p = f"/lift/orders/{o['id']}/place"
    assert x.c.put(p, headers=x.u, json=A).status_code == 404 and ok(x.c.put(p, headers=x.d, json=A)) == {"live": False}      # not paid yet
    F_paid(o); assert ok(x.c.put(p, headers=x.d, json=A))["live"] and ok(x.c.get(f"/lift/orders/{o['id']}", headers=x.u))["live"]["lat"] == A["lat"]
    ok(x.c.post(f"/lift/orders/{o['id']}/cancel", headers=x.u)); assert ok(x.c.put(p, headers=x.d, json=A)) == {"live": False}
    with SessionLocal() as db: assert db.get(L.LiftOrder, o["id"]).live is None

def test_the_way_changed_is_told_once(lift, monkeypatch):
    x = lift; monkeypatch.setattr(D, "_places", lambda db, u: True); line = [[12.0, 78.0], [12.05, 78.0], [12.1, 78.0], [12.2, 78.0]]; monkeypatch.setattr(F, "road", lambda a, b, s: (22, 33, line, True))
    monkeypatch.setattr(F, "busy", lambda *a, **k: False); t = trip(x); o = want(x, service="way", tripId=t["id"]); yes(x, o); pick(x, o); F_paid(o); p = f"/lift/orders/{o['id']}/place"; off = {"lat": 12.1, "lng": 78.2}
    with SessionLocal() as db: r = db.get(L.LiftOrder, o["id"]); r.state = "riding"; r.begin_at = M.now_ms(); db.commit()
    said = lambda: [n for n in _notices(x.uid) if n == "The way changed"]
    for at in (off, off, A, off, off): assert ok(x.c.put(p, headers=x.d, json=at))["turned"] is None      # a bad point or two is nothing
    assert ok(x.c.put(p, headers=x.d, json=off))["turned"]; n = len(said()); ok(x.c.put(p, headers=x.d, json=off)); assert n == 1 == len(said())
    assert not X.off_way([[12, 78], [12.2, 78]], 12.1, 78.2, 100)      # a straight guess is never called a way
def _notices(uid):
    with SessionLocal() as db: return list(db.scalars(select(M.Notice.title).where(M.Notice.user_id == uid)))

def test_it_rings_without_the_shop(lift, monkeypatch):
    x = lift
    for f, v in (("shop", False), ("shopRing", False), ("liftRing", False)): monkeypatch.setitem(BASE["features"], f, v)
    rings = lambda: [r["id"] for r in ok(x.c.get("/me/rings", headers=x.d))["items"]]; o = want(x); assert o["id"] not in rings()
    monkeypatch.setitem(BASE["features"], "liftRing", True); o = want(x); assert o["id"] in rings(); yes(x, o); assert o["id"] not in rings()
    assert ring.WHAT["lift"] == "driver_job"

def test_joining_and_the_day_without_the_shop(lift, monkeypatch):
    x = lift; monkeypatch.setitem(BASE["features"], "shop", False); me = ok(x.c.get("/me/driver", headers=x.d)); assert me["works"] == ["rides"] and x.c.post("/me/driver/cost", headers=x.d, json={"what": "fuel", "paise": 5}).status_code == 404
    assert D.carries("four", "three") and not D.carries("two", "three") and not D.carries("four", "two") and D.carries("two", None)
    o = want(x); yes(x, o); pick(x, o); F_paid(o); assert ok(x.c.get("/me/driver/day", headers=x.d))["lift"] is None
    with SessionLocal() as db: r = db.get(L.LiftOrder, o["id"]); r.state = "done"; r.state_at = M.now_ms(); r.driver_fee = 300; price = r.price; db.commit()
    d = ok(x.c.get("/me/driver/day", headers=x.d))["lift"]; assert (d["lifts"], d["pricePaise"], d["feePaise"]) == (1, price, 300)

def test_a_request_shows_no_door(lift):
    x = lift; want(x); a = ok(x.c.get("/lift/work", headers=x.d))["asked"][0]; assert a["fromAt"] == {"lat": 12.0, "lng": 78.0} and "Lake Road" not in str(a)

def test_a_blocked_pair_never_meets(lift):
    """Blocked after it rang: gone from the list, a yes gets the words of an ended request, and the person no longer sees the answer."""
    x = lift; o = want(x); asked = lambda: [a["id"] for a in ok(x.c.get("/lift/work", headers=x.d))["asked"]]; assert o["id"] in asked()
    edge = lambda: M.Edge(user_id=x.uid, target=x.did, kind="block")
    def off():
        with SessionLocal() as db: db.execute(delete(M.Edge).where(M.Edge.kind == "block", M.Edge.user_id == x.uid)); db.commit()
    try:
        with SessionLocal() as db: db.add(edge()); db.commit()
        assert o["id"] not in asked() and yes(x, o, code=409)["detail"] == "This request has ended" and x.did not in str(want(x))
        off(); yes(x, o); assert len(see(x, o)["answers"]) == 1
        with SessionLocal() as db: db.add(edge()); db.commit()
        assert see(x, o)["answers"] == []
    finally: off()
