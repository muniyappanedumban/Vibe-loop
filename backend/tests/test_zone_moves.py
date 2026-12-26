"""Zones: a look before places move (zoneMoves) and settings from the zones above (zoneParents). Both OFF: as before."""
import copy
import pytest
from app import config_resolver as R, models as M
from app.db import SessionLocal
from app.routes_config import bump
from app.geo_india import GeoDistrict, GeoPin, GeoState
from tests.test_zones_hierarchy import ZONES
TRY = "/admin/zones/try"

@pytest.fixture
def zones(client, admin, monkeypatch):
    monkeypatch.setitem(R.BASE["features"], "zoneMoves", True)
    with SessionLocal() as db:
        db.merge(GeoState(code="TN", name="Tamil Nadu", kind="state", gst_code="33")); db.merge(GeoState(code="KA", name="Karnataka", kind="state", gst_code="29")); db.flush()
        for d, n in (("TN:coimbatore", "Coimbatore"), ("TN:salem", "Salem")): db.merge(GeoDistrict(id=d, state_code="TN", name=n))
        db.flush(); db.merge(GeoPin(pin="641002", state_code="TN", district_id="TN:coimbatore", office="RS Puram")); db.commit()
    assert client.put("/admin/zones", headers=admin, json=ZONES).status_code == 200
    yield copy.deepcopy(ZONES)
def look(client, admin, z, code=200): r = client.post(TRY, headers=admin, json={"zones": z}); assert r.status_code == code, r.text; return r.json()
def layer(key, **features):
    with SessionLocal() as db: db.merge(M.KV(ns="config", key=key, value={"features": features})); bump(db); db.commit()
def live(state, district="", pin=""):
    with SessionLocal() as db:
        u = db.query(M.User).filter(M.User.handle == "@riya").first() or db.query(M.User).first(); u.state, u.profile = state, {**(u.profile or {}), "district": district, "pin": pin}; db.commit(); return u.id
def value(uid, key):
    with SessionLocal() as db: return R.resolve(db, db.get(M.User, uid))["features"][key]

def test_off_there_is_no_look(client, admin): assert client.post(TRY, headers=admin, json={"zones": ZONES}).status_code == 404 and client.get("/admin/zones/history", headers=admin).json()["moves"] is False
def test_only_staff_and_only_a_good_list(client, admin, riya, zones):
    assert client.post(TRY, headers=riya, json={"zones": zones}).status_code == 403
    for bad in ({}, {"A": {"countries": [], "parent": "A"}}, {"A": {"countries": ["US"]}}): look(client, admin, bad, 400)

def test_what_moves_and_nothing_is_written(client, admin, zones):
    before = client.get("/admin/zones/history", headers=admin).json(); assert look(client, admin, zones)["moved"] == []
    layer("zone:CBE", polls=False); zones["CBE"]["districts"] = []; zones["RSP"]["pins"] = []; zones["TN"]["districts"] = ["TN:nowhere"]; r = look(client, admin, zones)
    assert {(m["place"], m["from"], m["to"]) for m in r["moved"]} == {("TN:coimbatore", "CBE", "TN"), ("641002", "RSP", "TN")} and r["unknown"] == [{"kind": "districts", "place": "TN:nowhere"}]
    p = next(p for p in r["pairs"] if p["from"] == "CBE"); assert p["was"] == {"features": {"polls": False}} and p["now"] == {}
    assert client.get("/admin/zones/history", headers=admin).json() == before and client.get("/admin/zones", headers=admin).json() == ZONES

def test_accounts_are_only_counted(client, admin, zones):
    live("TN", "TN:coimbatore"); zones["CBE"]["districts"] = []; r = look(client, admin, zones); assert next(p for p in r["pairs"] if (p["from"], p["to"]) == ("CBE", "TN"))["accounts"] is None      # one person: "few"
    with SessionLocal() as db:
        for i in range(5): db.add(M.User(id=f"u_zone{i}", handle=f"@zone{i}", name="Zone", email=f"zone{i}@vibeloop.test", password_hash="x", state="TN", profile={"district": "TN:coimbatore"}))
        db.commit()
    r = look(client, admin, zones); assert next(p for p in r["pairs"] if (p["from"], p["to"]) == ("CBE", "TN"))["accounts"] == 6 and "zone0" not in str(r)

def test_a_zone_that_goes_away(client, admin, zones):
    layer("zone:RSP", polls=False)
    with SessionLocal() as db: db.merge(M.KV(ns="priceRules", key="x", value=[{"id": "a", "zones": ["RSP"]}, {"id": "b", "zones": ["TN"]}])); db.commit()
    zones.pop("RSP"); g = look(client, admin, zones)["gone"]; assert g == [{"zone": "RSP", "settings": True, "schedules": [], "festivals": [], "prices": 1}]

def test_the_way_back(client, admin, zones):
    n = copy.deepcopy(zones); n["CBE"]["districts"] = []; assert client.put("/admin/zones", headers=admin, json=n).status_code == 200; h = client.get("/admin/zones/history", headers=admin).json(); assert h["items"][0]["zones"] == ZONES
    assert client.put(f"/admin/zones?was={h['tag']}", headers=admin, json=h["items"][0]["zones"]).status_code == 200 and client.get("/admin/zones", headers=admin).json() == ZONES

def test_settings_of_the_zones_above(client, admin, zones):
    uid = live("TN", "TN:coimbatore", "641002"); was = value(uid, "polls"); layer("zone:TN", polls=not was); assert value(uid, "polls") is was      # OFF: a parent is only written down
    layer("base", zoneParents=True); assert value(uid, "polls") is (not was); layer("zone:CBE", polls=was); assert value(uid, "polls") is was; layer("zone:RSP", polls=not was); assert value(uid, "polls") is (not was)      # the nearest wins
    with SessionLocal() as db: from app.routes_config import effective; u = db.get(M.User, uid); assert "zone:RSP" in str(effective(db, u, "features.polls"))
    zones["RSP"]["parent"] = "IN"; r = look(client, admin, zones); assert r["parents"] is True and any(p["from"] == p["to"] == "RSP" for p in r["pairs"])

def test_money_is_never_handed_down():
    ls = {"base": {"features": {"zoneParents": True}}, "zone:TN": {"features": {"polls": False, "money": True, "platformFees": True, "pay_plan": True, "payments": True}, "fees": {"platformFee": 5}, "wallet": {"x": 1}}, "zone:CBE": {"fees": {"platformFee": 2}}}
    got = R.with_parents(ls, ZONES, "CBE")["zone:CBE"]; assert got == {"features": {"polls": False}, "fees": {"platformFee": 2}} and ls["zone:TN"]["fees"] == {"platformFee": 5}      # its own money stays its own

def test_a_loop_ends(): assert R.parents({"A": {"parent": "B"}, "B": {"parent": "A"}}, "A") == ["B"] and R.with_parents({"base": {}}, ZONES, "RSP") == {"base": {}}
