"""A ride's price in parts (rideFares, rideWaiting, rideKinds; all OFF): the parts make the price, a request keeps its prices, waiting is said before and added once."""
import pytest
from app import city_fare as CF, lift as F, lift_times as LT, models as M, models_lift as L, shop_base as B
from app.config_resolver import BASE
from app.db import SessionLocal
from app.kvutil import kv_put
from app.shop_times import TIMES
from tests.test_city_zones import act
from tests.test_lift import A, B as TO, do, lift, ok, pick, see, want, yes      # noqa: F401
from tests.test_shop_drivers import people      # noqa: F401
pytestmark = pytest.mark.usefixtures("dated"); HOUR = 3_600_000

@pytest.fixture()
def fares(monkeypatch, lift):      # noqa: F811
    for k in ("rideFares", "rideWaiting", "rideKinds"): monkeypatch.setitem(BASE["features"], k, True)
    lift.m.fee = {"amount": 0, "gst": 0}; yield lift
    with SessionLocal() as db:
        for k in (CF.KEY, CF.KINDS):
            if r := db.get(M.KV, ("lift", k)): db.delete(r)
        db.commit()
def rows(*rs, place="IN", s="bike"):
    with SessionLocal() as db: kv_put(db, "lift", CF.KEY, {place: {s: list(rs)}}); db.commit()
def find(x, s="bike", **f): return [i for i in ok(x.c.post("/lift/search", headers=x.u, json={"from": A, "to": TO, **f}))["services"] if i["service"] == s]
def total(o): return sum(p["amount"] for p in o["fareParts"])

def test_off_is_as_before(lift, admin):      # noqa: F811
    assert not any(BASE["features"][k] for k in ("rideFares", "rideWaiting", "rideKinds")); rows({"from": 0, "floor": 900_000}); b = find(lift)[0]; assert b["least"] == (1000 + 200 * b["km"]) // 100 * 100 and "waits" not in b
    o = want(lift); yes(lift, o); assert "fareParts" not in see(lift, o) and lift.c.get("/admin/shop/desks/ride-fares", headers=admin).status_code == 404; rows()

def test_the_parts_make_the_price(fares):
    x = fares; b0 = find(x)[0]; km, mins = b0["km"], b0["minutes"]; day = CF.day_of(M.now_ms()); rows({"from": 0, "start": 2000, "least": 300, "most": 900, "minute": 50, "days": [{"day": day, "name": "Fair", "pct": 20}]})
    b = find(x)[0]; assert b["adds"] == ["day"] and b["least"] == (2000 + 300 * km + 50 * mins) * 120 // 100 // 100 * 100
    o = want(x); rows({"from": 0, "floor": 900_000}); p = yes(x, o)["price"]; s = pick(x, o); assert s["price"] == p and total(s) == p and {q["key"] for q in s["fareParts"]} == {"start", "way", "time", "day"}      # new prices don't touch a request that is made
    w = want(x); yes(x, w, x.d2, 422, price=100); assert yes(x, w, x.d2, price=900_000)["price"] == 900_000

@pytest.mark.parametrize("lim,km,per", [({"start": 1000, "least": 200, "most": 900, "minute": 0, "mins": 9, "floor": 9000, "night": 0, "day": 0}, 3, 200), ({"start": 1000, "least": 200, "most": 900, "minute": 33, "mins": 17, "floor": 0, "night": 15, "day": 20}, 7, 431), ({"start": 0, "least": 200, "most": 900, "minute": 0, "mins": 9, "floor": 5000, "night": 7, "day": 0}, 40, 900)])
def test_the_sum_is_always_right(lim, km, per):
    lim = {**lim, "plus": True}; p = F.fare(lim, per, km); ps = CF.parts(lim, p, km); assert sum(x["amount"] for x in ps) == p and all(x["amount"] > 0 for x in ps) and p % 100 == 0 and p * 100 >= lim["floor"] * 100
    assert any(x["key"] == "least" for x in ps) == (lim["floor"] == 9000); assert sum(x["amount"] for x in CF.parts(lim, 700, km)) == 700

def test_a_price_begins_on_its_day(fares, admin):
    x = fares; a = lambda code=200, **v: act(x.c, admin, "ride-fares", "bike|TN", "price", code, **v)      # noqa: E731
    a(422, start="1000"); a(422, floor="5050"); a(422, np="20"); a(422, d="2020-01-01", floor="5000"); a(422, days="2027-13-01 Fair 20"); a(floor="5000"); a(d="2099-01-01", floor="700000", days="2099-01-02 New Year fair 20")
    with SessionLocal() as db: g = lambda at: CF.row_of(db, "bike", "TN", None, at); assert g(M.now_ms() + 1000)["floor"] == 5000 and g(4_100_000_000_000)["floor"] == 700_000 and g(4_100_000_000_000)["days"][0]["name"] == "New Year fair"; assert CF.row_of(db, "bike", "KA", None, M.now_ms()) is None      # noqa: E702
    act(x.c, admin, "ride-fares", "bike|TN", "drop"); one = ok(x.c.get("/admin/shop/desks/ride-fares/bike|TN", headers=admin)); assert len(one["table"]["rows"]) == 1; act(x.c, admin, "ride-fares", "bike|TN", "same")

def test_waiting_is_added_once(fares, monkeypatch):
    x = fares; monkeypatch.setitem(B.NUMBERS, "liftWaitPaiseMin", (200, *B.NUMBERS["liftWaitPaiseMin"][1:])); assert find(x)[0]["waits"] == {"free": 3, "per": 200, "most": 20}
    o = want(x); assert see(x, o)["waits"]["per"] == 200; p = yes(x, o)["price"]; s = pick(x, o); do(x, o, "here")
    with SessionLocal() as db: r = db.get(L.LiftOrder, o["id"]); r.begin_at -= HOUR; r.steps = [{**q, "at": q["at"] - (13 * 60_000 + 5000 if q["to"] == "here" else 0)} for q in r.steps]; db.commit()
    r = do(x, o, "riding", code=s["code"]); assert r["price"] == p + 2000 and do(x, o, "riding")["price"] == p + 2000 and sum(q["amount"] for q in r["fareParts"]) == p + 2000      # 13 minutes, 3 free
    assert do(x, o, "done")["price"] == p + 2000 
    with SessionLocal() as db: assert db.query(M.Notice).filter_by(user_id=x.uid, title="Waiting was added").count() == 1
def test_early_is_the_drivers_own_time(fares, monkeypatch):
    x = fares; monkeypatch.setitem(B.NUMBERS, "liftWaitPaiseMin", (200, *B.NUMBERS["liftWaitPaiseMin"][1:])); o = want(x, laterAt=M.now_ms() + HOUR); p = yes(x, o)["price"]; s = pick(x, o); do(x, o, "here")
    with SessionLocal() as db: r = db.get(L.LiftOrder, o["id"]); r.steps = [{**q, "at": q["at"] - 30 * 60_000} for q in r.steps]; db.commit()
    assert do(x, o, "riding", code=s["code"])["price"] == p

def test_kinds_of_vehicle(fares, admin):
    x = fares; act(x.c, admin, "ride-kinds", "new", "set", 422, name="Family car", seats="6"); act(x.c, admin, "ride-kinds", "new", "set", name="Family car", base="car", seats="6", on=True); act(x.c, admin, "ride-kinds", "new", "set", 409, name="family car", base="car", seats="4")
    act(x.c, admin, "ride-kinds", "new", "set", name="Small car", base="car", seats="3", on=True); act(x.c, admin, "ride-kinds", "new", "set", name="Hidden", base="car", seats="3", on=False)
    ks = {i.get("kindName"): i for i in find(x, "car")}; assert set(ks) == {None, "Family car", "Small car"} and ks["Family car"]["freeNow"] == 0 and ks["Small car"]["freeNow"] == 1
    rows({"from": 0, "floor": 500_000}, s=f"car:{ks['Small car']['kind']}"); by = {i.get("kindName"): i["least"] for i in find(x, "car")}; assert by["Small car"] == 500_000 and by[None] < 500_000
    want(x, service="car", kind=ks["Family car"]["kind"], code=409); o = want(x, service="car", kind=ks["Small car"]["kind"]); assert o["kind"] == "Small car"; want(x, service="car", kind="gone", code=422); want(x, kind=ks["Small car"]["kind"], code=422)
