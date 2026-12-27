"""Every switch of Lift by itself: off and all the others on, it is closed; on, it works once; a person it isn't for is refused."""
import pytest
from app import lift_more as LM, models as M, shop_base as B
from app.config_resolver import BASE
from app.db import SessionLocal
from app.kvutil import kv_put
from tests.test_lift import A, k, lift, want, yes      # noqa: F401
from tests.test_shop_drivers import people      # noqa: F401
from tests.test_v6 import upload_png
pytestmark = pytest.mark.usefixtures("dated")
NOBODY = {"Authorization": "Bearer nobody"}; FAR = {"lat": 14.0, "lng": 78.0, "name": "Far town"}; ROUTE = {"days": [0, 2], "at": "08:30", "fromName": "Salem", "toName": "Erode"}

is_ = lambda *codes: lambda r: r.status_code in codes      # noqa: E731
OK, GONE, NO = is_(200), is_(404), is_(404, 409)
def on_lift(what, body): return lambda x, o, h: x.c.post(f"/lift/orders/{o['id']}/{what}", headers=h, json=body(x) if callable(body) else body)
def ask(**f): return lambda x, o, h: x.c.post("/lift/orders", headers=h, json={"key": k(), "service": "bike", "from": A, "to": {"lat": 12.2, "lng": 78.0, "name": "Erode"}, **{n: v() if callable(v) else v for n, v in f.items()}})
def queue(x, o, h):
    with SessionLocal() as db: kv_put(db, "lift_queue", "places", {"items": [{"id": "q1", "name": "Bus stand", "state": "TN"}]}); db.commit()
    return x.c.post("/lift/queues/q1/join", headers=h)
def get(path): return lambda x, o, h: x.c.get(path, headers=h)
look = lambda x, o, h: x.c.get(f"/lift/orders/{o['id']}", headers=h)      # noqa: E731
# switch: (what is done, who does it, how it looks when it is closed, what the wrong person tries, who that is)
CASES = {
    "liftOffer": (ask(offer=9_000), "u", NO, look, "u2"),
    "liftPlanned": (ask(laterAt=lambda: M.now_ms() + 3 * 3_600_000), "u", NO, look, "u2"),
    "liftFar": (ask(to=FAR), "u", NO, look, "u2"),
    "liftParcels": (get("/lift/parcels/rules"), "u", GONE, lambda x, o, h: x.c.get(f"/lift/orders/{o['id']}/parcel", headers=h), "u2"),
    "liftHourly": (on_lift("package", {"i": 0}), "u", NO, on_lift("package", {"i": 0}), "u2"),
    "liftStops": (on_lift("stops", {"name": "Shop", "lat": 12.1, "lng": 78.0}), "u", NO, on_lift("stops", {"name": "Shop", "lat": 12.1, "lng": 78.0}), "u2"),
    "liftForOther": (on_lift("for", {"name": "Amma"}), "u", NO, on_lift("for", {"name": "Amma"}), "u2"),
    "liftSplit": (lambda x, o, h: x.c.post(f"/lift/orders/{o['id']}/split", headers=h, json={"people": [x.did]}), "u", GONE, lambda x, o, h: x.c.post(f"/lift/orders/{o['id']}/split", headers=h, json={"people": [x.did]}), "u2"),
    "liftCommute": (lambda x, o, h: x.c.put("/lift/me/commute?state=TN", headers=h, json=ROUTE), "u", GONE, lambda x, o, h: x.c.put("/lift/me/commute?state=TN", headers=h, json=ROUTE), None),
    "liftLuggage": (on_lift("notes", {"bag": "M"}), "u", GONE, on_lift("notes", {"bag": "M"}), "u2"),
    "liftPets": (on_lift("notes", {"pet": True}), "u", GONE, on_lift("notes", {"pet": True}), "u2"),
    "liftSpot": (on_lift("notes", lambda x: {"spot": upload_png(x.c, x.u)}), "u", GONE, on_lift("notes", lambda x: {"spot": upload_png(x.c, x.u)}), "u2"),
    "liftCheck": (on_lift("check", {"ok": True}), "u", GONE, on_lift("check", {"ok": True}), "u2"),
    "liftQueue": (queue, "d", GONE, queue, "u2"),
    "liftGreen": (get("/lift/me/green?state=TN"), "u", GONE, get("/lift/me/green?state=TN"), None),
    "liftIncentive": (get("/lift/incentive"), "d", lambda r: r.json() == {"on": False}, get("/lift/incentive"), None),
}

@pytest.mark.parametrize("key", CASES)
def test_closed_when_off_works_when_on_and_not_for_the_wrong_person(lift, monkeypatch, key):      # noqa: F811
    from app.cache import cache
    x = lift; do, who, closed, wrong, stranger = CASES[key]; head = lambda n: getattr(x, n) if n else NOBODY      # noqa: E731
    def put(v): monkeypatch.setitem(BASE["features"], key, v); cache.clear()
    with SessionLocal() as db:
        was = B.settings(db); kv_put(db, "shop", "settings", {**was, "liftTargetTrips": 5}); kv_put(db, "lift_rides", "config", {"packages": [{"service": "bike", "hours": 2, "km": 20, "price": 30_000}]}); db.commit()
    try:
        o = want(x); put(False); r = do(x, o, head(who)); assert closed(r), (key, r.status_code, r.text[:300])
        put(True); r = do(x, o, head(who)); assert r.status_code == 200 and (key != "liftIncentive" or r.json()["on"] is True), (key, r.status_code, r.text[:300])
        r = wrong(x, o, head(stranger)); assert r.status_code in (401, 403, 404, 409), (key, r.status_code, r.text[:300])
    finally:
        with SessionLocal() as db: kv_put(db, "shop", "settings", was); kv_put(db, "lift_rides", "config", {}); kv_put(db, "lift_queue", "places", {}); db.commit()

def test_rest_holds_a_tired_driver_only_when_it_is_on(lift, monkeypatch):      # noqa: F811
    """liftRest is a guard: off, the driver takes the lift as before; on, the same driver has to rest; a person who doesn't drive can't answer at all."""
    from app.cache import cache
    x = lift; monkeypatch.setattr(LM, "driven_min", lambda db, uid, now: 10_000); monkeypatch.setitem(BASE["features"], "liftRest", True); cache.clear(); o = want(x); yes(x, o, code=409)
    monkeypatch.setitem(BASE["features"], "liftRest", False); cache.clear(); yes(x, o); assert x.c.post(f"/lift/orders/{o['id']}/answer", headers=x.u2, json={"yes": True}).status_code in (403, 404, 409)
