"""Admin promotions on a drawn map area (owner 13 Dec). Only while features.mapZones is ON; a viewer is placed by their profile PIN's
post-office location; a promotion with areas is never shown to someone who cannot be placed."""
from app.db import SessionLocal
from app.geo_india import GeoPin
from tests.test_promotions import P, brand, live, place, sid, staff

CHENNAI = {"type": "circle", "lat": 13.08, "lng": 80.27, "km": 10}


def _switch(client, admin, on):
    base = client.get("/admin/config/layers", headers=admin).json()["layers"].get("base") or {}
    assert client.put("/admin/config/base", json={**base, "features": {**(base.get("features") or {}), "mapZones": on}}, headers=admin).status_code == 200


def _pins():
    with SessionLocal() as db:
        db.merge(GeoPin(pin="600001", state_code="TN", district_id="tn:chennai", office="Chennai GPO", lat=13.0827, lng=80.2707))
        db.merge(GeoPin(pin="636701", state_code="TN", district_id="tn:dharmapuri", office="Dharmapuri HO", lat=12.1211, lng=78.1582)); db.commit()


def test_refused_while_switched_off_and_for_a_bad_area(client, admin):
    bid = brand(client, admin)
    assert client.post("/admin/promotions", json=P(bid, zone={"shapes": [CHENNAI]}), headers=admin).status_code == 400      # switch OFF by default
    _switch(client, admin, True)
    assert client.post("/admin/promotions", json=P(bid, zone={"shapes": [{"type": "circle", "lat": 51.5, "lng": -0.12, "km": 5}]}), headers=admin).status_code == 400
    assert client.post("/admin/promotions", json=P(bid, zone={"shapes": [CHENNAI] * 11}), headers=admin).status_code == 422
    r = client.post("/admin/promotions", json=P(bid, zone={"shapes": [CHENNAI]}), headers=admin); assert r.status_code == 200, r.text


def test_shown_only_inside_the_area_and_never_to_someone_without_a_place(client, admin, riya):
    _pins(); _switch(client, admin, True)
    rev = staff(client, "u5"); bid = brand(client, admin)
    a = live(client, admin, rev, P(bid, klass="essential", title="Chennai only", zone={"shapes": [CHENNAI]}, perUserDaily=20))
    place(); assert sid(client, riya) is None                            # no PIN: cannot be placed
    place(pin="636701"); assert sid(client, riya) is None                # Dharmapuri: outside
    place(pin="600001"); assert sid(client, riya) == a["id"]             # Chennai: inside
    place(pin="600099"); assert sid(client, riya) is None                # a PIN with no known location
    place(pin="600001"); _switch(client, admin, False); assert sid(client, riya) is None      # switched off again: areas stop, fail closed
