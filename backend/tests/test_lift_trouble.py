"""Lift when things go wrong: presses at the same moment, money and cancel together, a time that ran out, switched off half way, and each kind and state alone. Local only: no 112, no real payment (the money part is a stand-in)."""
import threading
import pytest
from sqlalchemy import select
from app import lift as F, models as M, models_lift as L
from app.config_resolver import BASE
from app.db import SessionLocal
from app.kvutil import kv_put
from tests.test_lift import A, B, do, k, lift, ok, pay, pick, see, trip, want, yes      # noqa: F401
from tests.test_shop_drivers import driver, people      # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")

def at_once(*calls):
    out, gate = [None] * len(calls), threading.Barrier(len(calls))
    def run(i, f):
        gate.wait(20)
        try: out[i] = f()
        except Exception as e: out[i] = e      # noqa: BLE001
    ts = [threading.Thread(target=run, args=q) for q in enumerate(calls)]; [t.start() for t in ts]; [t.join(60) for t in ts]; return out
def post(x, o, what, h=None, **b): return x.c.post(f"/lift/orders/{o['id']}/{what}", headers=h or x.u, json=b)
def row(o):
    with SessionLocal() as db: r = db.get(L.LiftOrder, o["id"]); return r.state, r.driver_id, r.pay_id, r.trip_id
def free(t):
    with SessionLocal() as db: return db.get(L.LiftTrip, t["id"]).free
def later(monkeypatch, minutes): now = M.now_ms() + minutes * F.MIN; monkeypatch.setattr(M, "now_ms", lambda: now)
@pytest.fixture
def steps(monkeypatch): seen = []; monkeypatch.setattr(F, "ON_STEP", [lambda db, o, old: seen.append((o.id, old, o.state))]); return seen

def test_one_driver_wanted_by_two_at_the_same_moment(lift):
    x = lift; x.m.fee = {"amount": 0, "gst": 0}
    for _ in range(4):
        a, b = want(x), want(x, x.u2); yes(x, a); yes(x, b); i, j = see(x, a)["answers"][0]["id"], see(x, b, x.u2)["answers"][0]["id"]
        r = at_once(lambda: post(x, a, "pick", answerId=i), lambda: post(x, b, "pick", x.u2, answerId=j)); assert sorted(q.status_code for q in r) == [200, 409], [q.text for q in r]  # noqa: B023
        assert sorted((row(a)[0], row(b)[0])) == ["asking", "booked"]; ok(post(x, a, "cancel")); ok(post(x, b, "cancel", x.u2))

def test_the_same_tap_many_times_is_one_order_one_yes_one_step(lift, steps):
    x = lift; key = k(); r = at_once(*[lambda: x.c.post("/lift/orders", headers=x.u, json={"key": key, "service": "bike", "from": A, "to": B})] * 4); assert {q.status_code for q in r} == {200} and len({q.json()["id"] for q in r}) == 1, [q.text for q in r]
    o = r[0].json(); yes(x, o); i = see(x, o)["answers"][0]["id"]; r = at_once(*[lambda: post(x, o, "pick", answerId=i)] * 4); assert {q.status_code for q in r} == {200}
    r = at_once(*[lambda: pay(o)] * 4); assert r == [True] * 4
    r = at_once(*[lambda: post(x, o, "step", x.d, to="here")] * 4); assert {q.status_code for q in r} == {200}; mine = [s[1:] for s in steps if s[0] == o["id"]]
    assert mine == [("", "asking"), ("asking", "paying"), ("paying", "booked"), ("booked", "here")]      # the fee and the chat hang on these: each once

def test_money_and_cancel_at_the_same_moment(lift, steps):
    """Either it is booked and then cancelled (the fee goes back by the cancel), or it was cancelled and the payment is refused. Never lost, never both."""
    x = lift
    for n in range(6):
        o = want(x); yes(x, o); pick(x, o); p, c = at_once(lambda: pay(o, f"pay_{n}"), lambda: post(x, o, "cancel")); assert c.status_code == 200 and p in (True, False), (p, c)  # noqa: B023
        s = [q[2] for q in steps if q[0] == o["id"]]; assert row(o)[0] == "cancelled" and s.count("cancelled") == 1 and (("booked" in s) is p), (p, s)

def test_cancel_by_both_at_the_same_moment_gives_the_seat_back_once(lift, steps):
    x = lift; x.m.fee = {"amount": 0, "gst": 0}; t = trip(x, seats=3); o = want(x, service="way", tripId=t["id"], seats=2); yes(x, o); pick(x, o); assert free(t) == 1
    r = at_once(lambda: post(x, o, "cancel"), lambda: post(x, o, "cancel", x.d, why="Flat tyre"), lambda: post(x, o, "cancel")); assert {q.status_code for q in r} == {200} and free(t) == 3 and [s[2] for s in steps].count("cancelled") == 1

def test_too_late_to_choose(lift, monkeypatch):
    """The time of the request is over, the clock just hasn't come round yet: nobody may be booked any more."""
    x = lift; x.m.fee = {"amount": 0, "gst": 0}; o = want(x); yes(x, o); i = see(x, o)["answers"][0]["id"]; later(monkeypatch, 30); assert post(x, o, "pick", answerId=i).status_code == 409

def test_money_after_the_trip_is_over(lift):
    """The driver goes and finishes while somebody still stands on the pay page: that payment must not book a seat in a trip that is over."""
    x = lift; t = trip(x, seats=2); o = want(x, service="way", tripId=t["id"]); yes(x, o); assert pick(x, o)["state"] == "paying"; go = lambda w: x.c.post(f"/lift/trips/{t['id']}/{w}", headers=x.d, json={})  # noqa: E731
    ok(go("go")); d = go("done"); assert d.status_code == 409 or pay(o) is False, "booked into a trip that is over"

def test_switched_off_half_way(lift, monkeypatch):
    """OFF, the paper or the price gone: nothing new, and what was booked is finished. A yes that wasn't chosen yet isn't booked any more."""
    x = lift; x.m.fee = {"amount": 0, "gst": 0}; o = want(x); yes(x, o); p = pick(x, o); q = want(x, x.u2); yes(x, q, x.d2); i = see(x, q, x.u2)["answers"][0]["id"]
    for part in (F.MASTER, "liftBike"): monkeypatch.setitem(BASE["features"], part, False); assert post(x, q, "pick", x.u2, answerId=i).status_code in (404, 409), part; want(x, code=404); monkeypatch.setitem(BASE["features"], part, True)
    x.papers["TN"] = False; assert post(x, q, "pick", x.u2, answerId=i).status_code == 409; want(x, code=409); x.papers["TN"] = True
    fee, x.m.fee = x.m.fee, None; assert post(x, q, "pick", x.u2, answerId=i).status_code == 409; x.m.fee = fee
    monkeypatch.setitem(BASE["features"], F.MASTER, False); do(x, o, "here"); do(x, o, "riding", code=p["code"]); assert do(x, o, "done")["state"] == "done" and see(x, o)["state"] == "done"; ok(post(x, q, "cancel", x.u2))

@pytest.mark.parametrize("service", ["bike", "auto", "car", "way", "parcel"])
def test_each_kind_alone_by_state(lift, monkeypatch, service):
    """Only this kind is on, and only in one state: no other kind and no other state is open. A paid one needs the state's paper too."""
    x = lift; monkeypatch.setattr(F, "PARCEL", [lambda db, u, p: p]); part = F.SWITCH[service]
    for p in F.PARTS: monkeypatch.setitem(BASE["features"], p, p == part)
    here = {"v": ("TN", "TN:salem")}; monkeypatch.setattr(F, "where", lambda db, a, b: here["v"]); x.papers["KL"] = True; price = {"start": 0, "least": 100, "most": 900}
    with SessionLocal() as db: kv_put(db, "lift", "prices", {"IN": {s: price for s in L.SERVICES}}); kv_put(db, "lift", "area", {"TN": {part: True}}); db.commit()
    kinds = lambda: {s["key"] for s in r.json()["services"]} if (r := x.c.get("/lift?lat=12&lng=78", headers=x.u)).status_code == 200 else set()      # noqa: E731
    assert kinds() == {service}; here["v"] = ("KL", "KL:kochi"); assert kinds() == set(); r = x.c.post("/lift/orders", headers=x.u, json={"key": k(), "service": service, "from": A, "to": B, **({"parcel": {"kg": 1}} if service == "parcel" else {})}); assert r.status_code in (404, 409), r.text
    here["v"] = ("TN", "TN:salem"); x.papers["TN"] = False; assert kinds() == (set() if service in L.VEHICLES else {service}); x.papers["TN"] = True
    with SessionLocal() as db: kv_put(db, "lift", "area", {"TN": {part: True}, "TN:salem": {part: False}}); db.commit()
    assert kinds() == set(); monkeypatch.setitem(BASE["features"], part, False)
    with SessionLocal() as db: kv_put(db, "lift", "area", {"IN": {part: True}}); db.commit()
    assert kinds() == set()

def test_women_only_needs_the_persons_own_word(lift, monkeypatch):
    x = lift; assert post(x, {"id": "x"}, "pick").status_code in (404, 422); want(x, women=True, code=409); monkeypatch.setattr(F, "is_woman", lambda db, u: u.id == x.uid); r = want(x, women=True, code=409); assert r["detail"]["code"] == "nobody"      # no woman drives now
    monkeypatch.setattr(F, "is_woman", lambda db, u: u.id in (x.uid, x.did)); want(x, women=True, code=409)      # the driver only says so: staff haven't seen the papers
    with SessionLocal() as db: F.set_woman(db, db.scalar(select(M.User).where(M.User.role == "owner")), x.did, True); db.commit()
    assert want(x, women=True)["asked"] == 1; monkeypatch.setitem(BASE["features"], "liftWomen", False); want(x, women=True, code=409)

def test_wrong_codes_and_strangers(lift):
    x = lift; x.m.fee = {"amount": 0, "gst": 0}; o = want(x); yes(x, o); p = pick(x, o); do(x, o, "here"); bad = "0000" if p["code"] != "0000" else "1111"
    for w, h in (("cancel", x.u2), ("not-there", x.u2), ("step", x.d2), ("step", x.u)): assert post(x, o, w, h, **({"to": "done"} if w == "step" else {"why": "not mine"})).status_code == 404, w
    r = at_once(*[lambda: post(x, o, "step", x.d, to="riding", code=bad)] * 8); assert {q.status_code for q in r} == {409}; do(x, o, "riding", 409, code=p["code"])      # guessing is over, also for the right one
    with SessionLocal() as db: assert db.get(L.LiftOrder, o["id"]).tries == 5
    assert p["code"] not in x.c.get("/lift/work", headers=x.d).text

def test_a_market_of_many(lift):
    """30 requests and both drivers pressing in any order: nobody is in two lifts at one time, nothing hangs, every step is one of the known ones."""
    x = lift; x.m.fee = {"amount": 0, "gst": 0}
    for _ in range(10):
        os = [(q, h) for h in (x.u, x.u2) for q in [want(x, h)]]; at_once(*[lambda q=q, d=d: post(x, q, "answer", d, yes=True) for q, _ in os for d in (x.d, x.d2)])
        picks = [(q, h, a["id"]) for q, h in os for a in see(x, q, h)["answers"]]; r = at_once(*[lambda q=q, h=h, i=i: post(x, q, "pick", h, answerId=i) for q, h, i in picks]); assert {z.status_code for z in r} <= {200, 409}, [z.text for z in r]
        with SessionLocal() as db: held = list(db.scalars(select(L.LiftOrder.driver_id).where(L.LiftOrder.state.in_(L.HOLDS)))); assert len(held) == len(set(held)) and held
        r = at_once(*[lambda q=q, h=h: post(x, q, "cancel", h) for q, h in os]); assert {z.status_code for z in r} == {200}
