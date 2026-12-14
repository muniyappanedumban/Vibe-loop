"""Drawn map areas on zones: circle, hexagon, polygon. Pure geometry, the zones editor's checks, and the resolver (features.mapZones, OFF by default)."""
from app import map_shapes as S, models as M
from app import config_resolver as R
from app.db import SessionLocal
from app.geo_india import GeoPin

CHENNAI = (13.0827, 80.2707); DHARMAPURI = (12.1211, 78.1582)
CIRCLE = {"type": "circle", "lat": 13.08, "lng": 80.27, "km": 10}
SMALL = {"type": "circle", "lat": 13.08, "lng": 80.27, "km": 2}
HEX = {"type": "hexagon", "lat": 12.12, "lng": 78.16, "km": 5}
POLY = {"type": "polygon", "points": [[12.9, 80.1], [12.9, 80.4], [13.2, 80.4], [13.2, 80.1]]}


def test_geometry():
    assert S.contains(CIRCLE, *CHENNAI) and not S.contains(CIRCLE, *DHARMAPURI)
    assert S.contains(HEX, *DHARMAPURI) and not S.contains(HEX, *CHENNAI)
    assert S.contains(POLY, *CHENNAI) and not S.contains(POLY, 13.3, 80.2)
    assert len(S.hexagon_points(12.12, 78.16, 5)) == 6
    assert all(4.8 < S.km_between(12.12, 78.16, la, ln) < 5.2 for la, ln in S.hexagon_points(12.12, 78.16, 5))
    assert 300 < S.area_km2(CIRCLE) < 330 and 60 < S.area_km2(HEX) < 70


def test_validation_words():
    assert S.validate(CIRCLE) is None and S.validate(HEX) is None and S.validate(POLY) is None
    assert S.validate({"type": "circle", "lat": 51.5, "lng": -0.12, "km": 5})            # outside India
    assert S.validate({"type": "circle", "lat": 13, "lng": 80, "km": 0})
    assert S.validate({"type": "circle", "lat": 13, "lng": 80, "km": 9999})
    assert S.validate({"type": "polygon", "points": [[13, 80], [13, 81]]})
    assert S.validate({"type": "polygon", "points": [[13, 80], [13, 80], [13, 80]]})    # no area
    assert S.validate({"type": "square"}) and S.validate("circle")
    assert S.validate({"type": "circle", "lat": True, "lng": 80, "km": 5})


def test_smallest_area_wins_and_zone_for_takes_a_point():
    zs = {"IN-ALL": {"name": "All India", "countries": ["IN"]}, "CITY": {"name": "City", "shapes": [CIRCLE]}, "CORE": {"name": "Core", "parent": "CITY", "shapes": [SMALL]}}
    assert S.pick(zs, *CHENNAI) == "CORE" and S.pick(zs, 13.14, 80.27) == "CITY" and S.pick(zs, *DHARMAPURI) is None
    assert R.zone_for("IN", zs, point=CHENNAI) == "CORE"
    assert R.zone_for("IN", zs) == "IN-ALL"                      # a zone with only a drawn area never catches people without a point
    assert R.zone_for("IN", zs, point=DHARMAPURI) == "IN-ALL"


def _zones(client, admin, shapes):
    z = client.get("/admin/zones", headers=admin).json()
    z["MAPTEST"] = {"name": "Map test", "countries": [], "level": "city", "shapes": shapes}
    return client.put("/admin/zones", json=z, headers=admin)


def test_editor_refuses_bad_areas_and_keeps_good_ones(client, admin, riya):
    assert _zones(client, admin, [{"type": "circle", "lat": 51.5, "lng": -0.12, "km": 5}]).status_code == 400
    assert _zones(client, admin, [CIRCLE] * 21).status_code == 400
    assert _zones(client, admin, [CIRCLE, HEX, POLY]).status_code == 200
    assert client.get("/admin/zones", headers=admin).json()["MAPTEST"]["shapes"][1]["type"] == "hexagon"
    at = client.get("/admin/zones/at", params={"lat": CHENNAI[0], "lng": CHENNAI[1]}, headers=admin).json()
    assert at["zone"] == "MAPTEST" and at["on"] is False        # drawn, and switched off by default
    assert client.get("/admin/zones/at", params={"lat": 51.5, "lng": -0.12}, headers=admin).status_code == 400
    assert client.get("/admin/zones/at", params={"lat": 13, "lng": 80}, headers=riya).status_code in (401, 403)
    assert client.get("/admin/zones/reach", params={"zone": "NOPE"}, headers=admin).status_code == 404


def test_resolver_uses_the_saved_pin_only_while_switched_on(client, admin):
    assert _zones(client, admin, [CIRCLE]).status_code == 200
    with SessionLocal() as db:
        db.merge(GeoPin(pin="600001", state_code="TN", district_id="tn:chennai", office="Chennai GPO", lat=CHENNAI[0], lng=CHENNAI[1]))
        u = db.query(M.User).filter(M.User.email == "riya@vibeloop.app").order_by(M.User.id).first()
        u.profile = {**(u.profile or {}), "pin": "600001"}; uid = u.id; db.commit()
    assert client.get("/admin/zones/reach", params={"zone": "MAPTEST"}, headers=admin).json()["pins"] == 1
    with SessionLocal() as db:
        assert R.resolve(db, db.get(M.User, uid))["resolvedFor"]["zone"] != "MAPTEST"          # OFF: a drawn area changes nothing
    base = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}
    assert client.put("/admin/config/base", json={**base, "features": {**(base.get("features") or {}), "mapZones": True}}, headers=admin).status_code == 200
    with SessionLocal() as db:
        assert R.resolve(db, db.get(M.User, uid))["resolvedFor"]["zone"] == "MAPTEST"


def test_the_ads_website_gets_the_admins_map_background_only_when_it_is_on_and_valid(client, admin):
    from app.map_shapes import map_tiles
    put = lambda v: client.put("/admin/kv/settings/mapTiles", json=v, headers=admin).status_code
    with SessionLocal() as db: assert map_tiles(db) is None
    good = "https://maps.example/{z}/{x}/{y}.png"
    for v in ({"on": False, "url": good}, {"on": True, "url": "http://maps.example/{z}/{x}/{y}.png"}, {"on": True, "url": "https://maps.example/tiles.png"}, {"on": True, "url": 'https://maps.example/{z}/{x}/{y}.png" onerror="x'}):
        assert put(v) == 200
        with SessionLocal() as db: assert map_tiles(db) is None, v
    assert put({"on": True, "url": good, "credit": "© Example maps"}) == 200
    with SessionLocal() as db: assert map_tiles(db) == {"url": good, "credit": "© Example maps", "name": "VibeMap"}
