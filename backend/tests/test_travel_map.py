"""Maps (owner 13 Dec 2026): part of Places and travel, OFF by default; each part has its own switch and its own audience; only imported public places."""
from app import travel as T
from app.cache import cache
from app.config_resolver import BASE
from tests.test_travel import KOCHI, on  # noqa: F401

STOPS = {"area": "Testpur", "places": [{"id": "m1", "name": "Testpur Metro", "kind": "metro", "lat": 9.9672, "lng": 76.2402},
                                        {"id": "b1", "name": "Testpur Bus Stand", "kind": "bus_station", "lat": 9.9668, "lng": 76.2405}]}


def test_off_by_default(client, riya):
    assert not any(BASE["features"][k] for k in T.MAP_KEYS)
    assert client.get("/travel/map", headers=riya).status_code == 403
    assert client.get("/travel/map/places?lat=9.96&lng=76.24", headers=riya).status_code == 403
    assert client.get("/travel/map").status_code == 401


def test_map_shows_places_and_layers(client, riya, admin, on):
    assert client.post("/admin/travel/places", headers=admin, json={**KOCHI, "places": KOCHI["places"] + STOPS["places"]}).status_code == 200
    m = client.get("/travel/map", headers=riya).json()
    assert m["tiles"] is None and m["googleMap"] is False and m["googleLink"] is True     # no background chosen, no Google key entered
    assert set(m["layers"]) == set(T.LAYERS) and any(c["area"] == "Testpur" and abs(c["lat"] - 9.96) < 0.2 and abs(c["lng"] - 76.24) < 0.05 for c in m["cities"])
    names = lambda layer: {p["name"] for p in client.get(f"/travel/map/places?lat=9.967&lng=76.24&layer={layer}", headers=riya).json()["places"]}
    assert {"Sunset View", "Tea Corner", "Testpur Metro"} <= names("places")      # "Getting there" already lists stations
    assert names("travelMetro") == {"Testpur Metro"} and names("travelBus") == {"Testpur Bus Stand"} and names("travelFlights") == set()
    assert client.get("/travel/map/places?lat=9.967&lng=76.24&layer=people", headers=riya).status_code == 422


def test_each_layer_has_its_own_switch(client, riya, admin, on):
    assert client.put("/admin/travel/switch", headers=admin, json={"key": "travelBus", "on": False}).status_code == 200
    cache.clear()
    assert "travelBus" not in client.get("/travel/map", headers=riya).json()["layers"]
    assert client.get("/travel/map/places?lat=9.967&lng=76.24&layer=travelBus", headers=riya).status_code == 403
    assert client.put("/admin/travel/switch", headers=admin, json={"key": "travelMap", "on": False}).status_code == 200
    cache.clear()
    assert client.get("/travel/map", headers=riya).status_code == 403


def test_paid_audience_and_own_switch(client, riya, admin, on):
    r = client.put("/admin/travel/audience", headers=admin, json={"key": "travelMap", "who": "paid"})
    assert r.status_code == 200 and r.json()["audience"]["travelMap"] == "paid" and r.json()["googleKeySet"] is False
    assert client.put("/admin/travel/audience", headers=admin, json={"key": "travelStays", "who": "paid"}).status_code == 422
    assert client.put("/admin/travel/audience", headers=admin, json={"key": "travelMap", "who": "friends"}).status_code == 422
    r = client.get("/travel/map", headers=riya); assert r.status_code == 403 and "paid plan" in r.json()["detail"]      # riya has no plan
    assert client.put("/admin/travel/audience", headers=admin, json={"key": "travelMap", "who": "everyone"}).status_code == 200
    assert client.get("/travel/map", headers=riya).status_code == 200
    assert client.put("/travel/me", headers=riya, json={"side": "glow", "key": "travelMap", "on": False}).status_code == 200
    assert client.get("/travel/map", headers=riya).status_code == 403 and client.get("/travel/map?side=hush", headers=riya).status_code == 200


def test_parts_with_no_screen_yet_are_marked_and_not_offered(client, riya, admin, on):
    rows = {r["key"]: r["built"] for r in client.get("/admin/travel", headers=admin).json()["switches"]}
    assert {k for k, b in rows.items() if not b} == T.NOT_BUILT == {"travelGoogleMap"}
    mine = {x["key"] for x in client.get("/travel/me", headers=riya).json()["glow"]}
    assert "travelMap" in mine and not (mine & T.NOT_BUILT)


def test_a_place_from_the_map_can_be_sent_in_a_chat(client, riya, admin, on, monkeypatch):
    monkeypatch.setitem(BASE["features"], "placeDrop", False); cache.clear()
    card = {"text": "[[place:9.9670,76.2400|Sunset View]]"}
    assert client.post("/conv/cv_u1/messages", headers=riya, json=card).status_code == 200          # Send a place is on, Place Drop is off
    assert client.put("/admin/travel/switch", headers=admin, json={"key": "travelSendPlace", "on": False}).status_code == 200
    cache.clear()
    assert client.post("/conv/cv_u1/messages", headers=riya, json=card).status_code == 403          # both off
    assert client.get("/travel/map", headers=riya).json()["sendPlace"] is False
