"""Planned rides (rideNewTime, rideRounds, rideHours, rideCaps; all OFF): no driver is promised before a yes, a new time needs the other side, nobody is asked twice, a full hour is full for two at once."""
import threading
import pytest
from sqlalchemy import delete, select
from app import city_rides as CR, lift as F, lift_times as LT, models as M, models_lift as L
from app.config_resolver import BASE
from app.db import SessionLocal
from app.kvutil import kv_put
from app.models_shop_drivers import ShopDriver
from app.shop_times import TIMES
from tests.test_city_zones import act
from tests.test_lift import A, B as TO, k, lift, ok, pick, see, want, yes      # noqa: F401
from tests.test_shop_drivers import people      # noqa: F401
pytestmark = pytest.mark.usefixtures("dated"); HOUR = 3_600_000; ALL = {d: [["00:00", "23:59"], ["23:00", "01:00"]] for d in CR.DAYS}

@pytest.fixture()
def rides(monkeypatch, lift):      # noqa: F811
    for x in ("rideNewTime", "rideRounds", "rideHours", "rideCaps"): monkeypatch.setitem(BASE["features"], x, True)
    lift.m.fee = {"amount": 0, "gst": 0}; yield lift
    with SessionLocal() as db: db.execute(delete(M.KV).where(M.KV.ns == CR.NS)); db.commit()
def at(h): return M.now_ms() + h * HOUR
def duty(uid, on):
    with SessionLocal() as db: db.get(ShopDriver, uid).on_since = M.now_ms() if on else None; db.commit()
def limit(mp, name, n): mp.setitem(TIMES, name, (n, *TIMES[name][1:]))
def tick(back=0):
    with SessionLocal() as db:
        if back:
            for o in db.scalars(select(L.LiftOrder).where(L.LiftOrder.state == "asking")): LT._write(o, round={**LT.kept(o)["round"], "at": M.now_ms() - back * 60_000})
            db.commit()
        F.sweep(db)
def book(x, h=30): o = want(x, laterAt=at(h)); yes(x, o); return pick(x, o)
def time(x, o, h, code=200, **b): return ok(x.c.post(f"/lift/orders/{o['id']}/time", headers=h, json=b), code)
def say(x, o, h, code=200, **b): return ok(x.c.post(f"/lift/orders/{o['id']}/time/answer", headers=h, json=b), code)

def test_off_is_as_before(lift, admin, monkeypatch):      # noqa: F811
    x = lift; x.m.fee = {"amount": 0, "gst": 0}; o = book(x); assert "canTime" not in o; time(x, o, x.u, 404, at=at(40)); assert x.c.get("/lift/driver/hours", headers=x.d).status_code == 404 and x.c.get("/admin/shop/desks/rides-alone", headers=admin).status_code == 404
    duty(x.did, False); duty(people_id(x), False); assert want(x, code=409, laterAt=at(5))["detail"]["code"] == "nobody"
def people_id(x):
    with SessionLocal() as db: return db.scalar(select(L.LiftVehicle.user_id).where(L.LiftVehicle.id == x.v["bike2"]))

def test_a_new_time_needs_the_other_side(rides):
    x = rides; o = book(x); assert o["canTime"]; t = at(40); long = None
    time(x, o, x.u, 422, at=M.now_ms()); time(x, o, x.u, at=t); assert see(x, o)["laterAt"] == o["laterAt"] and see(x, o)["newTime"] == {"at": t, "mine": True}; say(x, o, x.u, 409, yes=True, at=t); say(x, o, x.d, 409, yes=True, at=t + 1)
    assert say(x, o, x.d, yes=False, at=t)["laterAt"] == o["laterAt"]; time(x, o, x.d, at=t); r = say(x, o, x.u, yes=True, at=t); assert r["laterAt"] == t and r["price"] == o["price"] and "newTime" not in r
    say(x, o, x.u, 409, yes=True, at=t); time(x, o, x.u2, 404, at=at(41)); time(x, o, x.u, at=at(42)); time(x, o, x.u, at=None); assert "newTime" not in see(x, o)
def test_a_new_time_the_driver_has_not(rides):
    x = rides; o = book(x, 30); x2 = want(x, x.u2, laterAt=at(50)); yes(x, x2); pick(x, x2, x.u2); time(x, o, x.u, at=at(50)); say(x, o, x.d, 409, yes=True, at=see(x, o)["newTime"]["at"])

def test_weekly_hours_ask_people_who_are_off_now(rides):
    x = rides; duty(x.did, False); duty(people_id(x), False); put = lambda h, code=200: ok(x.c.put("/lift/driver/hours", headers=x.d, json={"hours": h}), code)      # noqa: E731
    put({"mon": [["9", "x"]]}, 422); put(ALL); o = want(x, laterAt=at(5)); assert o["asked"] == 1; want(x, code=409)      # for now only people on duty
    d = CR.ist(at(24)); day = d.date().isoformat(); q = f"/lift/free-hours?lat=12&lng=78&service=bike&day={day}"; r = ok(x.c.get(q, headers=x.u)); assert len(r["hours"]) == 24 and {h["free"] for h in r["hours"]} == {"few"} and "Salem" not in str(r) and x.did not in str(r)
    put({}); assert {h["free"] for h in ok(x.c.get(q, headers=x.u))["hours"]} == {"none"}
def test_hours_over_midnight():
    from app.city_base import at_of
    h = {"fri": [["22:00", "02:00"]]}; a = at_of("2027-01-01", "23:00"); assert CR.covers(h, a, a + 2 * HOUR) and not CR.covers(h, a, a + 4 * HOUR) and not CR.covers(h, a - 2 * HOUR, a)      # 1 January 2027 is a Friday

def test_rounds_then_staff(rides, admin, monkeypatch):
    x = rides; limit(monkeypatch, "liftRounds", 2); duty(x.did, False); duty(people_id(x), False); o = want(x, laterAt=at(20)); assert o["asked"] == 0 and o["driver"] is None and o["round"] == {"n": 1, "staff": False}; want(x, code=409)
    tick(); assert see(x, o)["round"]["n"] == 1; duty(x.did, True); tick(16); s = see(x, o); assert s["asked"] == 1 and s["round"]["n"] == 2 and s["state"] == "asking"; tick(16); s = see(x, o); assert s["round"]["staff"] and s["asked"] == 1
    desk = "/admin/shop/desks/rides-alone"; assert [r["id"] for r in ok(x.c.get(desk, headers=admin))["rows"]] == [o["id"]]; d2 = people_id(x); h = lambda: ok(x.c.get(f"{desk}/{o['id']}", headers=admin))["actions"][1]["fields"][0]["choices"]      # noqa: E731
    act(x.c, admin, "rides-alone", o["id"], "offer", 409, near=x.did); duty(d2, True); assert d2 in [c[0] for c in h()]; act(x.c, admin, "rides-alone", o["id"], "offer", near=d2); assert see(x, o)["state"] == "asking" and see(x, o)["answers"] == []      # offered, not given
    yes(x, o, x.d2); assert ok(x.c.get(desk, headers=admin))["rows"] == []; assert pick(x, o)["state"] == "booked"; act(x.c, admin, "rides-alone", o["id"], "again", 404)

def test_a_full_hour_for_two_at_once(rides, monkeypatch):
    x = rides; limit(monkeypatch, "liftHourMost", 1); t = at(30) // HOUR * HOUR + 60_000; got = []
    def one(h): got.append(x.c.post("/lift/orders", headers=h, json={"key": k(), "service": "bike", "from": A, "to": TO, "laterAt": t}).status_code)
    ts = [threading.Thread(target=one, args=(h,)) for h in (x.u, x.u2)]; [q.start() for q in ts]; [q.join() for q in ts]; assert sorted(got) == [200, 409]; want(x, laterAt=t + 2 * HOUR)
def test_a_day_and_open_requests(rides, monkeypatch):
    x = rides; limit(monkeypatch, "liftDayMost", 1); t = at(30); want(x, laterAt=t); want(x, code=409, laterAt=t + 60_000); limit(monkeypatch, "liftDayMost", 0); limit(monkeypatch, "liftOpenMost", 2); want(x, laterAt=t); assert "2 requests" in want(x, code=409, laterAt=t)["detail"]

def test_hours_go_when_a_person_leaves(rides):
    x = rides; ok(x.c.put("/lift/driver/hours", headers=x.d, json={"hours": ALL}))
    with SessionLocal() as db: assert db.get(M.KV, (CR.NS, x.did)); F.erase(db, x.did); db.flush(); db.expire_all(); assert db.get(M.KV, (CR.NS, x.did)) is None; db.rollback()
