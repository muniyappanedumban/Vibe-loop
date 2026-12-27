"""Zones that decide and "not here" with dates (zoneRules, zoneClosed; both OFF): one zone table, one answer with its reason, nothing that runs is stopped."""
import pytest
from app import city_zone as Z, config_resolver as R, map_guard as G, models as M, models_shop as S, shop_drivers as D
from app.config_resolver import BASE
from app.db import SessionLocal
from app.routes_config import bump
from app.kvutil import kv_put
from tests.test_lift import A, B, lift, ok, want       # noqa: F401
from tests.test_shop_drivers import people      # noqa: F401
from tests.test_shop_orders import buy, put, shop      # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")
TOWN = {"type": "circle", "lat": 12.0, "lng": 78.0, "km": 3}; WIDE = {"type": "circle", "lat": 12.0, "lng": 78.0, "km": 60}

@pytest.fixture()
def zones(monkeypatch):
    """WIDE holds TOWN. Whatever a test changes is put back."""
    for k in ("zoneRules", "zoneClosed"): monkeypatch.setitem(BASE["features"], k, True)
    with SessionLocal() as db: old = db.get(M.KV, ("appcfg", "zones")); old = old and old.value; put_(db, {"WIDE": {"name": "Wide", "countries": [], "shapes": [WIDE]}, "TOWN": {"name": "Town", "countries": [], "shapes": [TOWN], "parent": "WIDE"}})
    yield
    with SessionLocal() as db: (kv_put(db, "appcfg", "zones", old) if old else db.delete(db.get(M.KV, ("appcfg", "zones")))); kv_put(db, G.NS, G.KEY, {"areas": []}); bump(db); db.commit()
def put_(db, zs): kv_put(db, "appcfg", "zones", zs); bump(db); db.commit()
def change(**f):
    with SessionLocal() as db: zs = {k: dict(z) for k, z in R.zones(db).items()}; [zs[k].update(v) for k, v in f.items()]; put_(db, zs)
def act(c, admin, desk, rid, action, code=200, **v): return ok(c.post(f"/admin/shop/desks/{desk}/{rid}", headers=admin, json={"action": action, "reason": "asked by the team", "values": v}), code)

def test_off_changes_nothing(client, admin, lift):      # noqa: F811
    assert BASE["features"]["zoneRules"] is False and BASE["features"]["zoneClosed"] is False
    for p in ("/admin/zones/check?place=636001", "/admin/zones/compare?a_=A&b_=B", "/admin/shop/desks/zones", "/admin/shop/desks/closures", "/admin/shop/desks/place-check"): assert client.get(p, headers=admin).status_code == 404, p
    want(lift)

def test_a_zone_decides(client, admin, lift, zones):      # noqa: F811
    x = lift; want(x); find = lambda **f: ok(x.c.post("/lift/search", headers=x.u, json={"from": A, "to": B, **f}))
    change(TOWN={"services": ["car"]}); assert {s["service"] for s in find()["services"]} == {"car"} and "bike" in {c["service"] for c in find()["closed"]}; assert want(x, code=409)["detail"] == "Bike lift isn't available in this area"
    assert {s["key"] for s in ok(x.c.get("/lift?lat=12&lng=78", headers=x.u))["services"]} == {"car"}
    change(TOWN={"services": None}, WIDE={"services": ["bike"]}); want(x); want(x, service="car", code=409)      # what the town doesn't say comes from the wide zone
    change(WIDE={"services": None, "vehicles": ["four"]}); assert "kind of vehicle" in Z_why("bike")[1]; assert Z_why("car") is None; change(WIDE={"vehicles": None, "on": False}); assert "switched off" in Z_why("quick")[1]; want(x, code=409)
def Z_why(s, **k):
    with SessionLocal() as db: return Z.why(db, s, 12.0, 78.0, **k)

def test_hours_over_midnight(zones):
    from app.city_base import at_of
    change(TOWN={"hours": ["22:00", "05:00"]}); assert Z_why("bike", at=at_of("2027-01-05", "23:30")) is None and Z_why("bike", at=at_of("2027-01-05", "04:59")) is None and "22:00 to 05:00" in Z_why("bike", at=at_of("2027-01-05", "05:00"))[0]

def test_the_desk_writes_the_one_table(client, admin, zones):
    act(client, admin, "zones", "TOWN", "set", on=True, own=True, s_bike=True, s_quick=True, ownv=True, v_two=True, **{"from": "08:00", "to": "22:00"}); z = ok(client.get("/admin/zones", headers=admin))
    assert z["TOWN"]["services"] == ["bike", "quick"] and z["TOWN"]["vehicles"] == ["two"] and z["TOWN"]["hours"] == ["08:00", "22:00"] and z["TOWN"]["shapes"] == [TOWN] and list(z) == ["WIDE", "TOWN"]
    assert "services" not in ok(client.get("/admin/zones/history", headers=admin))["items"][0]["zones"]["TOWN"]; ok(client.put("/admin/zones", headers=admin, json=z)); assert client.put("/admin/zones", headers=admin, json={"X": {"services": ["rocket"]}}).status_code == 400
    act(client, admin, "zones", "TOWN", "set", 422, on=True, **{"from": "08:00", "to": ""}); act(client, admin, "zones", "TOWN", "set", on=True); assert "services" not in ok(client.get("/admin/zones", headers=admin))["TOWN"]
    c = ok(client.get("/admin/zones/compare?a_=TOWN&b_=WIDE", headers=admin))["zones"]; assert c[0]["services"] == "All" and set(c[0]) == set(c[1]) and c[1]["stores"] >= c[0]["stores"]
    assert len(ok(client.get("/admin/shop/desks/zones?tab=side&q=town, wide", headers=admin))["rows"]) == 2 and client.get("/admin/zones/compare?a_=TOWN&b_=TOWN", headers=admin).status_code == 404

def test_closed_days_open_by_themselves(client, admin, lift, zones):      # noqa: F811
    x = lift; o = want(x); act(client, admin, "closures", "new", "add", 422, name="Flood"); act(client, admin, "closures", "new", "add", 422, name="Flood", point="12.0, 78.0", km="2", d2="2020-01-01")
    act(client, admin, "closures", "new", "add", name="Flood", note="the road is under water", point="12.0, 78.0", km="2", what="from", s_bike=True, d2="2099-01-01"); assert "until 2 January: the road is under water" in want(x, code=409)["detail"]
    want(x, service="car"); assert Z_why("bike", end="to") is None; assert ok(x.c.get(f"/lift/orders/{o['id']}", headers=x.u))["state"] == "asking"      # only bikes, only from there; what runs goes on
    ok(client.put("/admin/map-guard/areas", headers=admin, json={"areas": [], "useZones": False})); assert ok(client.get("/admin/map-guard/areas", headers=admin))["areas"] == []      # the older page never sees or drops it
    r = next(r for r in ok(client.get("/admin/shop/desks/closures", headers=admin))["rows"] if r["id"] != "new"); assert r["cells"][-1] == "Closed now"; act(client, admin, "closures", r["id"], "end"); want(x); act(client, admin, "closures", r["id"], "gone")
    act(client, admin, "closures", "new", "add", name="Festival", zone="WIDE", d1="2098-01-01"); assert Z_why("bike") is None; from app.city_base import at_of; assert Z_why("bike", at=at_of("2098-01-02")) is not None

def test_one_place_checked(client, admin, lift, zones):      # noqa: F811
    change(TOWN={"services": ["bike"]}); r = ok(client.get("/admin/zones/check?place=12.0, 78.0", headers=admin)); by = {s["service"]: s for s in r["services"]}
    assert r["zone"] == "TOWN" and by["bike"]["ok"] and by["car"]["why"] == "Zone Town doesn't have this service" and by["quick"]["why"] and set(by) == set(Z.SERVICES)
    assert client.get("/admin/zones/check?place=nowhere", headers=admin).status_code == 422 and client.get("/admin/zones/check?place=12.0, 78.0", headers=lift.u).status_code == 403
    assert "PIN code of India" in ok(client.get("/admin/shop/desks/place-check?q=nowhere", headers=admin))["note"]

def test_the_shop_follows_and_keeps_the_zone(shop, zones):      # noqa: F811
    x = shop; put(x, x.rice, 1)
    with SessionLocal() as db: put_(db, {"BLR": {"name": "Bengaluru", "countries": [], "shapes": [{"type": "circle", "lat": 12.97, "lng": 77.59, "km": 20}]}})
    ways = lambda: {w["id"]: w["why"] for w in ok(x.c.get("/shop/cart", headers=x.buyer))["parts"][0]["ways"]}      # noqa: E731
    change(BLR={"services": ["standard", "collect"]}); w = ways(); assert w["quick"] == "Quick delivery isn't available in this area" and w["standard"] is None
    change(BLR={"services": None}); assert ways()["quick"] is None; o = buy(x)
    with SessionLocal() as db: assert db.get(S.ShopOrder, o["id"]).zone_id == "BLR"
def test_a_vehicle_the_area_doesnt_allow(people, zones):      # noqa: F811
    from tests.test_shop_drivers import driver, job
    driver(people[0][1], on_since=1); change(TOWN={"vehicles": ["three"]}); j = job("sop_zone")
    with SessionLocal() as db: d, q = db.get(D.ShopDriver, people[0][1]), db.get(D.ShopJob, j); assert D._fits(d, q, None) is False; d.vehicle = "three"; assert D._fits(d, q, None) is True; db.rollback()
