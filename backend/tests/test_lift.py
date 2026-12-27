"""Lift (features.lift and its parts, all OFF): nothing without a price, a fee and the state's paper; one seat once; codes; ends by itself; the plate and the door only after both said yes."""
import itertools, threading, types
import pytest
from sqlalchemy import delete, select
from app import crypto_store as C, lift as F, models as M, models_lift as L
from app.config_resolver import BASE
from app.db import SessionLocal
from app.kvutil import kv_put
from app.cache import cache
from app.models_shop_drivers import ShopDriver
from tests.test_shop_drivers import driver, people      # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")
N = itertools.count(1); A, B, MID = {"lat": 12.0, "lng": 78.0, "name": "Salem", "text": "7 Lake Road"}, {"lat": 12.2, "lng": 78.0, "name": "Erode", "text": "Blue gate"}, {"lat": 12.1, "lng": 78.0, "name": "Halfway"}
PLACE = ("TN", "TN:salem")
def k(): return f"lift-key-{next(N):05d}"
def ok(r, code=200): assert r.status_code == code, (r.status_code, r.text[:400]); return r.json()

@pytest.fixture()
def lift(client, people, monkeypatch):      # noqa: F811
    """[0] drives a bike (one seat) and a car (three), [1] another bike, [2] and [3] want to go."""
    for p in (F.MASTER, *F.PARTS): monkeypatch.setitem(BASE["features"], p, True)
    m = types.SimpleNamespace(fee={"amount": 500, "gst": 76}, why=None); m.person_fee = lambda db, u, s, price, st, di, **k: m.fee; m.driver_why = lambda db, uid, v: m.why; m.start_pay = lambda db, u, o: {"order": o.id}
    monkeypatch.setattr(F, "money", lambda: m); monkeypatch.setattr(F, "where", lambda db, a, b: PLACE); monkeypatch.setattr(F, "_parcels_ready", lambda db: True); papers = {"TN": True}; monkeypatch.setattr(F, "paper_ok", lambda db, s, st: s not in L.VEHICLES or papers.get(st) is True)
    with SessionLocal() as db:
        for t in (L.LiftStar, L.LiftTip, L.LiftFee, L.LiftAnswer, L.LiftOrder, L.LiftTrip, L.LiftVehicle): db.execute(delete(t))
        kv_put(db, "lift", "area", {"TN": {p: True for p in F.PARTS}}); kv_put(db, "lift", "prices", {"IN": {s: {"start": 1000, "least": 200, "most": 1000} for s in L.SERVICES}}); db.commit()
    ids = {}
    for n, (_, uid) in enumerate(people[:2]): driver(uid, works=["rides"], allowed=["rides"], km=15, on_since=M.now_ms())
    with SessionLocal() as db:
        for key, uid, kind, seats in (("bike", people[0][1], "bike", 1), ("car", people[0][1], "car", 3), ("bike2", people[1][1], "bike", 1)):
            v = L.LiftVehicle(user_id=uid, kind=kind, name="Splendor", seats=seats, helmets=2, works=list(L.SERVICES), per_km=400, state="open", plate_enc=C.encrypt("TN30AB1234"), plate_hash=key); db.add(v); db.flush(); ids[key] = v.id
        db.commit()
    return types.SimpleNamespace(c=client, d=people[0][0], d2=people[1][0], u=people[2][0], u2=people[3][0], did=people[0][1], uid=people[2][1], v=ids, m=m, papers=papers)
def want(x, h=None, code=200, **f): return ok(x.c.post("/lift/orders", headers=h or x.u, json={"key": k(), "service": "bike", "from": A, "to": B, **f}), code)
def yes(x, o, h=None, code=200, **f): return ok(x.c.post(f"/lift/orders/{o['id']}/answer", headers=h or x.d, json={"yes": True, **f}), code)
def see(x, o, h=None): return ok(x.c.get(f"/lift/orders/{o['id']}", headers=h or x.u))
def pick(x, o, h=None, code=200, i=0): return ok(x.c.post(f"/lift/orders/{o['id']}/pick", headers=h or x.u, json={"answerId": see(x, o, h)["answers"][i]["id"]}), code)
def do(x, o, to, want=200, **f): return ok(x.c.post(f"/lift/orders/{o['id']}/step", headers=x.d, json={"to": to, **f}), want)
def trip(x, code=200, **f): return ok(x.c.post("/lift/trips", headers=x.d, json={"key": k(), "vehicleId": x.v["car"], "from": A, "to": B, "leaveAt": M.now_ms() + 3_600_000, "seats": 1, "perKm": 300, **f}), code)
def pay(o, n="pay_1"):
    with SessionLocal() as db: r = F.paid(db, o["id"], n); db.commit(); return r

def test_off_is_gone(client, riya):
    assert not any(BASE["features"][p] for p in (F.MASTER, *F.PARTS))
    for m, p in (("get", "/lift"), ("post", "/lift/search"), ("post", "/lift/orders"), ("post", "/lift/trips")):
        assert client.request(m, p, headers=riya, json={"key": k(), "service": "bike", "from": A, "to": B, "vehicleId": "xxx", "leaveAt": 1, "seats": 1, "perKm": 1} if m == "post" else None).status_code == 404, p
    assert client.get("/lift/orders", headers=riya).json()["items"] == []      # the history is always there

def test_empty_is_off(lift):
    """No fee, no price, no paper, a closed place or the person's own switch: each alone takes it away, everywhere."""
    x = lift; kinds = lambda: {s["key"] for s in ok(x.c.get("/lift?lat=12&lng=78", headers=x.u))["services"]}; assert kinds() == set(L.SERVICES)
    x.papers["TN"] = False; assert kinds() == {"way", "parcel"}; want(x, code=409); x.papers["TN"] = True
    x.m.fee = None; assert kinds() == set(); want(x, code=409); x.m.fee = {"amount": 0, "gst": 0}
    with SessionLocal() as db: kv_put(db, "lift", "prices", {"TN": {"bike": {"start": 0, "least": 1, "most": 2}}}); db.commit()
    assert kinds() == {"bike"}
    ok(x.c.put("/lift/me", headers=x.u, json={"off": ["liftBike"]})); assert kinds() == set(); ok(x.c.put("/lift/me", headers=x.u, json={"off": []})); x.c.put("/lift/me", headers=x.u, json={"off": ["nope"]}).status_code == 422
    with SessionLocal() as db: kv_put(db, "lift", "area", {"IN": {"liftBike": True}, "TN:salem": {"liftBike": False}}); db.commit()
    assert kinds() == set()      # the closest place wins

def test_the_whole_way(lift):
    x = lift; s = ok(x.c.post("/lift/search", headers=x.u, json={"from": A, "to": B})); b = next(i for i in s["services"] if i["service"] == "bike"); assert b["about"] and b["freeNow"] == 2 and b["fee"]["amount"] == 500 and b["least"] < b["most"]
    key = k(); o = want(x, key=key); assert want(x, key=key)["id"] == o["id"] and o["asked"] == 2 and o["answers"] == []
    w = ok(x.c.get("/lift/work", headers=x.d))["asked"][0]; assert w["id"] == o["id"] and "Lake" not in str(w) and w["person"].keys() == {"name"}
    yes(x, o, price=1, code=422); p = yes(x, o)["price"]; assert w["least"] <= p <= w["most"]; yes(x, o, x.d2)
    a = see(x, o)["answers"]; assert len(a) == 2 and "plate" not in str(a) and "TN30" not in str(a) and all("id" in i for i in a)
    i = next(n for n, q in enumerate(a) if q["price"] == p); r = pick(x, o, i=i); assert r["state"] == "paying" and r["pay"] and r["fee"] == 500 and "plate" not in r["driver"]["vehicle"] and r["code"] is None; assert pick_again(x, o, a[i]["id"])["state"] == "paying" and pick_again(x, o, None)["pay"]
    assert ok(x.c.get("/lift/work", headers=x.d2))["asked"] == []      # the other one is told it is over
    assert pay(o) and pay(o) and not (st := see(x, o)) is None and st["state"] == "booked"; side = r["driver"]; assert st["driver"]["vehicle"]["plate"] == "TN30AB1234" and side
    who = x.d if ok(x.c.get("/lift/work", headers=x.d))["running"] else x.d2; go = lambda to, want=200, **f: ok(x.c.post(f"/lift/orders/{o['id']}/step", headers=who, json={"to": to, **f}), want)
    v = ok(x.c.get("/lift/work", headers=who))["running"][0]; assert v["from"]["text"] == "7 Lake Road" and st["code"] not in str({k2: y for k2, y in v.items() if k2 in ("code", "steps")})
    go("riding", 409); go("here"); go("riding", 409, code="xxxx"); assert go("riding", code=st["code"])["state"] == "riding" and x.c.post(f"/lift/orders/{o['id']}/cancel", headers=x.u, json={}).status_code == 409
    d = go("done"); assert d["state"] == "done" and go("done")["state"] == "done" and d["from"]["text"] == "" and [q["to"] for q in d["steps"]] == ["asking", "paying", "booked", "here", "riding", "done"]
    assert x.c.get(f"/lift/orders/{o['id']}", headers=x.u2).status_code == 404 and ok(x.c.get("/lift/orders?over=true", headers=x.u))["items"][0]["id"] == o["id"]
def pick_again(x, o, aid): return ok(x.c.post(f"/lift/orders/{o['id']}/pick", headers=x.u, json={"answerId": aid}))

def test_two_people_and_the_last_seat(lift):
    """Both press at the same moment: one gets it, the other is told, and never less than 0 seats."""
    x = lift; t = trip(x); assert t["free"] == 1; a, b = (want(x, h, service="way", tripId=t["id"]) for h in (x.u, x.u2)); yes(x, a); yes(x, b)
    ids = [see(x, a)["answers"][0]["id"], see(x, b, x.u2)["answers"][0]["id"]]; out = []; gate = threading.Barrier(2)
    def press(o, h, i): gate.wait(10); out.append(x.c.post(f"/lift/orders/{o['id']}/pick", headers=h, json={"answerId": ids[i]}).status_code)
    ts = [threading.Thread(target=press, args=q) for q in ((a, x.u, 0), (b, x.u2, 1))]; [q.start() for q in ts]; [q.join(30) for q in ts]; assert sorted(out) == [200, 409]
    with SessionLocal() as db: assert db.get(L.LiftTrip, t["id"]).free == 0
    won = a if see(x, a)["state"] == "paying" else b; h = x.u if won is a else x.u2; ok(x.c.post(f"/lift/orders/{won['id']}/cancel", headers=h, json={}))
    with SessionLocal() as db: assert db.get(L.LiftTrip, t["id"]).free == 1      # it can be taken again

def test_one_driver_one_order_at_a_time(lift):
    x = lift; x.m.fee = {"amount": 0, "gst": 0}; a, b = want(x), want(x, x.u2); yes(x, a); yes(x, b); assert pick(x, a)["state"] == "booked"; pick(x, b, x.u2, 409); assert see(x, b, x.u2)["answers"] == []
    ok(x.c.post(f"/lift/orders/{a['id']}/cancel", headers=x.d, json={}), 422); assert ok(x.c.post(f"/lift/orders/{a['id']}/cancel", headers=x.d, json={"why": "Flat tyre"}))["state"] == "cancelled" and see(x, a)["why"] == "Flat tyre"

def test_it_ends_by_itself_and_late_money_goes_back(lift, monkeypatch):
    x = lift; a = want(x); b = want(x, x.u2, service="bike"); yes(x, b); pick(x, b, x.u2); now = M.now_ms(); seen = []; monkeypatch.setattr(F, "ON_STEP", [lambda db, o, old: seen.append((o.id, old, o.state))]); monkeypatch.setattr(M, "now_ms", lambda: now + 10 * F.MIN)
    with SessionLocal() as db: assert F.sweep(db) == 2 and F.sweep(db) == 0
    assert see(x, a)["state"] == "ended" and see(x, b, x.u2)["state"] == "ended" and pay(b) is False and (b["id"], "paying", "ended") in seen; yes(x, a, code=409)

def test_only_the_same_way(lift):
    x = lift; x.m.fee = {"amount": 0, "gst": 0}; t = trip(x, seats=3); find = lambda a, b, **f: [p["tripId"] for p in ok(x.c.post("/lift/search", headers=x.u, json={"from": a, "to": b, "service": "way", "laterAt": t["leaveAt"], **f}))["people"]]
    assert find(A, B) == [t["id"]] and find(MID, B) == [t["id"]] and find(B, A) == [] and find(A, {"lat": 12.1, "lng": 78.2}) == [] and find(A, B, seats=4) == [] and find(A, B, laterAt=t["leaveAt"] + 6 * F.HOUR) == []
    half, whole = (ok(x.c.post("/lift/search", headers=x.u, json={"from": a, "to": B, "service": "way", "laterAt": t["leaveAt"]}))["people"][0]["price"] for a in (MID, A)); assert half < whole
    trip(x, code=409); trip(x, code=422, perKm=9999, leaveAt=M.now_ms() + 20 * F.HOUR); trip(x, code=422, seats=6, leaveAt=M.now_ms() + 20 * F.HOUR)
    o = want(x, service="way", tripId=t["id"], seats=2); yes(x, o); pick(x, o); ok(x.c.post(f"/lift/trips/{t['id']}/cancel", headers=x.d, json={}), 422); ok(x.c.post(f"/lift/trips/{t['id']}/cancel", headers=x.u, json={"why": "no no"}), 404)
    assert ok(x.c.post(f"/lift/trips/{t['id']}/cancel", headers=x.d, json={"why": "Vehicle broke down"}))["free"] == 3 and see(x, o)["state"] == "cancelled"

def test_a_parcel_fits_the_vehicle(lift, monkeypatch):
    x = lift; x.m.fee = {"amount": 0, "gst": 0}; monkeypatch.setattr(F, "PARCEL", [lambda db, u, p: p]); monkeypatch.setattr(F, "BEFORE_STEP", []); box = {"size": "box", "kg": 8, "what": "Books"}; want(x, service="parcel", parcel=box, code=409)      # nobody can carry 8 kg
    with SessionLocal() as db: db.get(L.LiftVehicle, x.v["bike"]).parcel_kg = 10; db.commit()
    o = want(x, service="parcel", parcel=box); assert o["asked"] == 1 and ok(x.c.get("/lift/work", headers=x.d))["asked"][0]["parcel"] == box; yes(x, o); p = pick(x, o); assert p["code"] and p["endCode"]
    do(x, o, "here"); do(x, o, "riding", code=p["code"]); do(x, o, "done", 409); assert do(x, o, "done", code=p["endCode"])["state"] == "done"

def test_offer_planned_and_who_may(lift):
    x = lift; x.m.fee = {"amount": 0, "gst": 0}; r = want(x, offer=100, code=422); n = r["detail"]["least"]; o = want(x, offer=n, laterAt=M.now_ms() + 5 * F.HOUR); assert yes(x, o)["price"] == n; pick(x, o); want(x, laterAt=M.now_ms() + 60 * F.DAY, code=422)
    ok(x.c.post(f"/lift/orders/{o['id']}/not-there", headers=x.u), 409)      # not before its time
    x.m.why = "Pay the opening fee first"; want(x, x.u2, code=409); x.m.why = None
    with SessionLocal() as db: db.get(ShopDriver, x.did).state = "paused"; db.commit()
    assert want(x, x.u2)["asked"] == 1

def test_the_desk(lift, admin, monkeypatch):
    x = lift; monkeypatch.undo()
    with SessionLocal() as db:
        from fastapi import HTTPException
        a = db.scalar(select(M.User).where(M.User.role == "owner"))
        for place in ("IN", "TN"):
            with pytest.raises(HTTPException) as e: F.set_area(db, a, place, {"liftBike": True})
            assert e.value.status_code == 409
        assert F.set_area(db, a, "IN", {"liftWay": True})["IN"]["liftWay"] is True
        with pytest.raises(HTTPException): F.set_prices(db, a, "TN", "bike", {"start": 0, "least": 5, "most": 1})
        assert F.set_prices(db, a, "TN", "bike", {"start": 0, "least": 1, "most": 5})["TN"]["bike"]["most"] == 5; v = db.get(L.LiftVehicle, x.v["bike"]); v.state = "waiting"; db.flush()
        with pytest.raises(HTTPException): F.decide_vehicle(db, a, v.id, "refused")
        assert F.decide_vehicle(db, a, v.id, "open").state == "open" and F.running(db) == []; db.rollback()

def test_leaving(lift):
    x = lift; x.m.fee = {"amount": 0, "gst": 0}; o = want(x); yes(x, o); pick(x, o)
    with SessionLocal() as db: F.erase(db, x.uid); db.commit(); r = db.get(L.LiftOrder, o["id"]); assert r.state == "cancelled" and r.exact_enc is None and r.from_name == "" and r.code_enc is None
    with SessionLocal() as db: F.erase(db, x.did); db.commit(); v = db.get(L.LiftVehicle, x.v["bike"]); assert v.state == "ended" and v.plate_enc is None

def test_deleting_the_account_empties_a_lift_before_it_is_unlinked(lift):
    """The whole deletion, not only our part of it: unlinked first, the addresses would stay for good."""
    from app import routes_trust as RT
    x = lift; x.m.fee = {"amount": 0, "gst": 0}; o = want(x); yes(x, o); pick(x, o)
    with SessionLocal() as db:
        left = RT.erase_steps(db, x.uid); db.flush(); db.expire_all(); r = db.get(L.LiftOrder, o["id"])
        assert not left and r.person_id is None and r.state == "cancelled" and r.exact_enc is None and r.from_name == r.to_name == "" and r.from_lat is None and r.code_enc is None; db.rollback()

def test_a_part_that_fails_keeps_its_links_for_the_next_try(lift, monkeypatch):
    from app import routes_trust as RT
    x = lift; x.m.fee = {"amount": 0, "gst": 0}; o = want(x)
    with SessionLocal() as db:
        with monkeypatch.context() as m: m.setattr(F, "erase", lambda db, uid: 1 / 0); assert RT.erase_steps(db, x.uid) == ["lift"]
        db.expire_all(); assert db.get(L.LiftOrder, o["id"]).person_id == x.uid
        assert RT.erase_steps(db, x.uid) == []; db.expire_all(); assert db.get(L.LiftOrder, o["id"]).person_id is None; db.rollback()

def test_the_driver_forgets_where_somebody_lives(lift):
    x = lift; x.m.fee = {"amount": 0, "gst": 0}; o = want(x); yes(x, o); p = pick(x, o); do(x, o, "here"); do(x, o, "riding", code=p["code"]); assert see(x, o, x.d)["to"]["lat"] == 12.2; do(x, o, "done")
    d = see(x, o, x.d); assert d["from"]["lat"] is None and d["to"]["lng"] is None and see(x, o)["from"]["lat"] == 12.0

def test_here_too_early_starts_no_clock(lift, monkeypatch):
    x = lift; x.m.fee = {"amount": 0, "gst": 0}; o = want(x, laterAt=M.now_ms() + 5 * F.HOUR); yes(x, o); pick(x, o); do(x, o, "here"); now = M.now_ms(); monkeypatch.setattr(M, "now_ms", lambda: now + F.HOUR)
    ok(x.c.post(f"/lift/orders/{o['id']}/not-there", headers=x.d), 409); monkeypatch.setattr(M, "now_ms", lambda: now + 6 * F.HOUR); assert ok(x.c.post(f"/lift/orders/{o['id']}/not-there", headers=x.d))["state"] == "not_there"

def test_a_stopped_driver_doesnt_come(lift):
    x = lift; x.m.fee = {"amount": 0, "gst": 0}; o = want(x, laterAt=M.now_ms() + 5 * F.HOUR); yes(x, o); pick(x, o)
    with SessionLocal() as db: assert F.sweep(db) == 0; db.get(ShopDriver, x.did).state = "blocked"; db.commit(); assert F.sweep(db) == 1
    assert see(x, o)["state"] == "cancelled"

def test_women_only_needs_papers_seen(lift, monkeypatch):
    x = lift; x.m.fee = {"amount": 0, "gst": 0}; monkeypatch.setattr(F, "is_woman", lambda db, u: u.id in (x.did, x.uid)); want(x, women=True, code=409); trip(x, women=True, code=409)
    with SessionLocal() as db: a = db.scalar(select(M.User).where(M.User.role == "owner")); F.set_woman(db, a, x.did, True); db.commit()
    try: assert want(x, women=True)["asked"] == 1
    finally:
        with SessionLocal() as db: F.set_woman(db, db.scalar(select(M.User).where(M.User.role == "owner")), x.did, False); db.commit()

def test_a_refused_vehicle_gets_its_money_back(lift):
    x = lift; seen = []; x.m.vehicle_refused = lambda db, v, why: seen.append((v.id, why))
    with SessionLocal() as db: v = db.get(L.LiftVehicle, x.v["bike"]); v.state = "waiting"; db.flush(); F.decide_vehicle(db, db.scalar(select(M.User).where(M.User.role == "owner")), v.id, "refused", "Plate not readable"); db.rollback()
    assert seen == [(x.v["bike"], "Plate not readable")]

def test_times_are_about_or_real(lift, monkeypatch):
    x = lift; now = M.now_ms(); at = now + 2 * F.HOUR; o = want(x, laterAt=at); yes(x, o); assert see(x, o)["times"] is None; pick(x, o); pay(o); t = see(x, o)["times"]
    assert t["here"] == {"about": at, "at": None, "late": 0} and t["start"]["about"] == at and t["arrive"]["about"] > at and see(x, o, x.d)["times"] == t and see(x, o, x.d)["needs"] == {"start": True, "end": False}
    monkeypatch.setattr(M, "now_ms", lambda: at + 12 * F.MIN); t2 = see(x, o)["times"]; assert t2["here"] == {"about": None, "at": None, "late": 12} and t2["arrive"]["about"] is None      # the estimate has passed: only the delay
    do(x, o, "here"); do(x, o, "riding", code=see(x, o)["code"]); t3 = see(x, o)["times"]; assert t3["start"]["at"] == at + 12 * F.MIN and t3["arrive"]["about"] == t["arrive"]["about"] + 12 * F.MIN and t3["arrive"]["late"] == 12
    ok(x.c.put("/lift/me", headers=x.u, json={"off": ["liftTimes"]})); assert see(x, o)["times"] is None and see(x, o, x.d)["times"]      # each for themselves
    do(x, o, "done"); assert see(x, o, x.d)["times"]["arrive"]["at"] == at + 12 * F.MIN

def test_a_lift_for_now_is_unknown_until_the_driver_moves(lift, monkeypatch):
    x = lift; o = want(x); yes(x, o); pick(x, o); pay(o); assert see(x, o)["times"]["here"] == {"about": None, "at": None, "late": 0}
    ok(x.c.put(f"/lift/orders/{o['id']}/place", headers=x.d, json={"lat": 12.02, "lng": 78.0})); a = see(x, o)["times"]["here"]["about"]; assert a > M.now_ms() and see(x, o)["times"]["arrive"]["about"] > a
    now = M.now_ms(); monkeypatch.setattr(M, "now_ms", lambda: now + 8 * F.MIN); t = see(x, o)["times"]["here"]; assert t["late"] == 0 or t["late"] >= 5      # an old place says nothing new
    monkeypatch.setattr(M, "now_ms", lambda: now + 40 * F.MIN); assert see(x, o)["times"]["here"]["late"] > 20

def test_own_way_shows_only_their_part_and_the_switch(lift):
    x = lift; t = trip(x); o = want(x, service="way", tripId=t["id"], **{"from": MID}); yes(x, o); pick(x, o); pay(o); m = see(x, o)["times"]; assert m["here"]["about"] > t["leaveAt"] and (w := ok(x.c.get("/lift/trips", headers=x.d))["items"][0]["people"][0])["times"] == m and w["name"] == see(x, o, x.d)["person"]["name"] != ""
    with SessionLocal() as db: kv_put(db, "lift", "area", {"TN": {p: p != "liftTimes" for p in F.PARTS}}); db.commit()
    assert see(x, o)["times"] == m      # a running order keeps what it was made with
    n = want(x, x.u2); yes(x, n, x.d2); pick(x, n, x.u2); pay(n); assert see(x, n, x.u2)["times"] is None

def test_the_admin_says_which_codes(lift):
    """A change touches new orders only, and the closest place wins."""
    x = lift; o = want(x); yes(x, o); pick(x, o); pay(o)
    with SessionLocal() as db: kv_put(db, "shop", "times", {"TN:salem": {"liftStartCodeBike": 0, "liftEndCodeBike": 1}}); db.commit()
    try:
        do(x, o, "here"); do(x, o, "riding", 409); do(x, o, "riding", code=see(x, o)["code"]); do(x, o, "done")
        o = want(x); yes(x, o); pick(x, o); pay(o); assert see(x, o)["code"] is None and see(x, o, x.d)["needs"] == {"start": False, "end": True} and "endCode" not in see(x, o, x.d)
        do(x, o, "here"); do(x, o, "riding"); do(x, o, "done", 409); do(x, o, "done", code=see(x, o)["endCode"])
    finally:
        with SessionLocal() as db: kv_put(db, "shop", "times", {}); db.commit()


def test_only_the_age_is_missing_is_said(client, riya, monkeypatch):
    """Lift is open here: somebody without a date of birth hears what to do; while Lift is OFF it is still "not there"."""
    from app.db import SessionLocal
    from app import models as M
    uid = client.get("/me", headers=riya).json()["id"]
    with SessionLocal() as db: u = db.get(M.User, uid); old = dict(u.profile or {}); u.profile = {k: v for k, v in old.items() if k not in ("birthDate", "teen")}; db.commit()
    try:
        assert client.get("/lift", headers=riya).status_code == 404
        monkeypatch.setitem(BASE["features"], "lift", True); cache.clear(); r = client.get("/lift", headers=riya)
        assert r.status_code == 403 and "date of birth" in r.json()["detail"], r.text
    finally:
        with SessionLocal() as db: db.get(M.User, uid).profile = old; db.commit()
        cache.clear()
