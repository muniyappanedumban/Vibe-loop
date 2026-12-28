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
    assert m["tiles"] is None and "googleMap" not in m and m["googleLink"] is True     # no background chosen; Google's own map was taken out (26 Dec), its link stays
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
    assert r.status_code == 200 and r.json()["audience"]["travelMap"] == "paid"
    assert client.put("/admin/travel/audience", headers=admin, json={"key": "travelStays", "who": "paid"}).status_code == 422
    assert client.put("/admin/travel/audience", headers=admin, json={"key": "travelMap", "who": "friends"}).status_code == 422
    r = client.get("/travel/map", headers=riya); assert r.status_code == 403 and "paid plan" in r.json()["detail"]      # riya has no plan
    assert client.put("/admin/travel/audience", headers=admin, json={"key": "travelMap", "who": "everyone"}).status_code == 200
    assert client.get("/travel/map", headers=riya).status_code == 200
    assert client.put("/travel/me", headers=riya, json={"side": "glow", "key": "travelMap", "on": False}).status_code == 200
    assert client.get("/travel/map", headers=riya).status_code == 403 and client.get("/travel/map?side=hush", headers=riya).status_code == 200


def test_parts_with_no_screen_yet_are_marked_and_not_offered(client, riya, admin, on, monkeypatch):
    rows = lambda: {r["key"]: r["built"] for r in client.get("/admin/travel", headers=admin).json()["switches"]}      # noqa: E731
    assert all(rows().values()) and T.NOT_BUILT == set() and "travelGoogleMap" not in rows()      # every part has its screen
    monkeypatch.setattr(T, "NOT_BUILT", {"travelMetro"}); assert {k for k, b in rows().items() if not b} == {"travelMetro"}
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


def test_offline_city_map(client, riya, admin, on):
    """VibeMap offline (owner 13 Dec): a city's map can be kept on the phone, only with a map background set, inside the admin's limits."""
    assert client.get("/travel/map", headers=riya).json()["offline"] is False                    # no background chosen
    assert client.get("/travel/map/offline?area=Testpur", headers=riya).status_code == 404
    assert client.put("/admin/kv/settings/mapTiles", headers=admin, json={"on": True, "url": "https://tiles.example.in/{z}/{x}/{y}.png", "credit": "Test"}).status_code == 200
    cache.clear()
    assert client.get("/travel/map", headers=riya).json()["offline"] is True
    r = client.get("/travel/map/offline?area=Testpur", headers=riya); p = r.json()
    assert r.status_code == 200 and p["tiles"]["url"].startswith("https://tiles.example.in/") and 0 < p["count"] <= 800
    assert p["count"] == sum(q["n"] for q in p["zooms"]) == sum((q["x1"] - q["x0"] + 1) * (q["y1"] - q["y0"] + 1) for q in p["zooms"])
    assert p["zooms"][0]["z"] == T.OFFLINE_FROM and {"Sunset View", "Tea Corner"} <= {x["name"] for x in p["places"]} and abs(p["mid"]["lat"] - 9.96) < 0.2
    assert client.get("/travel/map/offline?area=Nowhere", headers=riya).status_code == 404
    # the admin's limit is kept: a smaller limit gives fewer pictures, never more than the limit
    assert client.put("/admin/travel/offline", headers=admin, json={"radiusKm": 3, "maxZoom": 12, "maxTiles": 50}).status_code == 200
    q = client.get("/travel/map/offline?area=Testpur", headers=riya).json()
    assert 0 < q["count"] <= 50 and q["radiusKm"] == 3 and max(z["z"] for z in q["zooms"]) <= 12
    assert client.put("/admin/travel/offline", headers=admin, json={"radiusKm": 99, "maxZoom": 12, "maxTiles": 50}).status_code == 422
    assert client.put("/admin/travel/offline", headers=riya, json={"radiusKm": 3, "maxZoom": 12, "maxTiles": 50}).status_code in (401, 403)
    # its own switch, and its own audience
    assert client.put("/admin/travel/audience", headers=admin, json={"key": "travelOfflineMap", "who": "paid"}).status_code == 200
    assert client.get("/travel/map/offline?area=Testpur", headers=riya).status_code == 403 and client.get("/travel/map", headers=riya).json()["offline"] is False
    assert client.put("/admin/travel/audience", headers=admin, json={"key": "travelOfflineMap", "who": "everyone"}).status_code == 200
    assert client.put("/admin/travel/switch", headers=admin, json={"key": "travelOfflineMap", "on": False}).status_code == 200
    cache.clear()
    assert client.get("/travel/map/offline?area=Testpur", headers=riya).status_code == 403 and client.get("/travel/map", headers=riya).status_code == 200


def test_offline_pack_never_passes_the_limit():
    for lat, lng in ((28.61, 77.21), (9.96, 76.24), (34.08, 74.8)):
        for rules in ({"radiusKm": 25, "maxZoom": 16, "maxTiles": 3000}, {"radiusKm": 8, "maxZoom": 14, "maxTiles": 800}, {"radiusKm": 1, "maxZoom": 11, "maxTiles": 50}):
            p = T.offline_pack(lat, lng, rules); assert 0 < p["count"] <= rules["maxTiles"] and all(q["x0"] <= q["x1"] and q["y0"] <= q["y1"] for q in p["zooms"])


def test_near_me_groups_are_their_own_switch_and_keep_nothing(client, riya, admin, on):
    near = {"area": "Testpur", "places": KOCHI["places"] + [{"id": "f1", "name": "Anna Tea Stall", "kind": "tea_stall", "lat": 9.9671, "lng": 76.2401},
            {"id": "s1", "name": "Selvi Stores", "kind": "convenience", "lat": 9.9669, "lng": 76.2403}, {"id": "p1", "name": "Testpur Fuel", "kind": "fuel", "lat": 9.9675, "lng": 76.2399},
            {"id": "far", "name": "Far Cafe", "kind": "cafe", "lat": 10.20, "lng": 76.24}]}
    assert client.post("/admin/travel/places", headers=admin, json=near).status_code == 200
    assert client.put("/admin/travel/switch", headers=admin, json={"key": "travelRoadAlerts", "on": False}).status_code == 200      # road alerts are another switch (their own test)
    assert client.put("/admin/travel/switch", headers=admin, json={"key": "travelNearMe", "on": False}).status_code == 200; cache.clear()
    assert not {x["key"] for x in client.get("/travel/map", headers=riya).json()["near"]} & {*T.NEAR, "road"}
    assert client.get("/travel/map/places?lat=9.967&lng=76.24&layer=near:food", headers=riya).status_code == 403
    assert client.put("/admin/travel/switch", headers=admin, json={"key": "travelNearMe", "on": True}).status_code == 200; cache.clear()
    assert [g["key"] for g in client.get("/travel/map", headers=riya).json()["near"]] == list(T.NEAR)
    names = lambda g: [p["name"] for p in client.get(f"/travel/map/places?lat=9.967&lng=76.24&layer=near:{g}", headers=riya).json()["places"]]
    assert "Anna Tea Stall" in names("food") and "Far Cafe" not in names("food")           # only within NEAR_KM
    assert names("shops") == ["Selvi Stores"] and names("fuel") == ["Testpur Fuel"] and names("money") == []
    assert client.get("/travel/map/places?lat=9.967&lng=76.24&layer=near:people", headers=riya).status_code == 422
    assert all(p.get("km") is not None for p in client.get("/travel/map/places?lat=9.967&lng=76.24&layer=near:food", headers=riya).json()["places"])


def test_place_reviews_are_customers_own_one_each_and_their_own_switch(client, riya, admin, on):
    assert client.post("/admin/travel/places", headers=admin, json=KOCHI).status_code == 200
    pid = KOCHI["places"][0]["id"]; url = f"/travel/places/{pid}/reviews"
    assert client.put("/admin/travel/switch", headers=admin, json={"key": "travelReviews", "on": False}).status_code == 200; cache.clear()
    assert client.get("/travel/map", headers=riya).json()["reviews"] is False
    assert client.get(url, headers=riya).status_code == 403 and client.post(url, headers=riya, json={"rating": 4}).status_code == 403
    assert client.put("/admin/travel/switch", headers=admin, json={"key": "travelReviews", "on": True}).status_code == 200; cache.clear()
    assert client.get(url, headers=riya).json() == {"avg": None, "count": 0, "items": [], "mine": None}      # nothing copied from anywhere: a place starts empty
    assert client.post(url, headers=riya, json={"rating": 6}).status_code == 422 and client.post("/travel/places/nope/reviews", headers=riya, json={"rating": 4}).status_code == 404
    r = client.post(url, headers=riya, json={"rating": 4, "text": " Good tea "}); assert r.status_code == 200 and r.json()["text"] == "Good tea" and r.json()["type"] == "place"
    assert client.post(url, headers=riya, json={"rating": 2, "text": "Closed early"}).json()["id"] == r.json()["id"]      # one per person per place: the second changes the first
    d = client.get(url, headers=riya).json(); assert (d["avg"], d["count"], d["mine"]["rating"]) == (2.0, 1, 2)
    rows = client.get("/admin/reviews?type=place", headers=admin).json(); rows = rows["items"] if isinstance(rows, dict) else rows
    assert [x["id"] for x in rows] == [r.json()["id"]]
    assert client.patch(f"/admin/reviews/{r.json()['id']}", headers=admin, json={"status": "hidden"}).status_code == 200      # staff hide it; it leaves the count too
    assert client.get(url, headers=riya).json()["count"] == 0


def test_road_alerts_are_their_own_switch_and_only_points_from_the_files(client, riya, admin, on):
    road = {"area": "Testpur", "places": KOCHI["places"] + [{"id": "c1", "name": "Speed camera, MG Road", "kind": "speed_camera", "lat": 9.9671, "lng": 76.2401},
            {"id": "t1", "name": "Testpur toll gate", "kind": "toll", "lat": 9.9690, "lng": 76.2410}, {"id": "a1", "name": "Elephant crossing", "kind": "animal_crossing", "lat": 10.30, "lng": 76.24}]}
    assert client.post("/admin/travel/places", headers=admin, json=road).status_code == 200
    for k in ("travelNearMe", "travelRoadAlerts"): assert client.put("/admin/travel/switch", headers=admin, json={"key": k, "on": False}).status_code == 200
    cache.clear(); assert not {x["key"] for x in client.get("/travel/map", headers=riya).json()["near"]} & {*T.NEAR, "road"}
    assert client.get("/travel/map/places?lat=9.967&lng=76.24&layer=near:road", headers=riya).status_code == 403
    assert client.put("/admin/travel/switch", headers=admin, json={"key": "travelRoadAlerts", "on": True}).status_code == 200; cache.clear()
    assert client.get("/travel/map", headers=riya).json()["near"] == [{"key": "road", "name": "Road alerts"}]            # without Near me too
    got = client.get("/travel/map/places?lat=9.967&lng=76.24&layer=near:road", headers=riya).json()["places"]
    assert {p["kind"] for p in got} == {"speed_camera", "toll"} and all(p["km"] <= T.NEAR_KM for p in got)              # the far crossing is not listed
    assert not {"speed_limit", "oneway"} & set(T.ROAD)


def test_drive_alerts_need_their_switch_and_road_alerts(client, riya, admin, on):
    sw = lambda k, v: client.put("/admin/travel/switch", headers=admin, json={"key": k, "on": v}).status_code == 200 and (cache.clear() or True)
    assert sw("travelDriveAlerts", False) and client.get("/travel/map", headers=riya).json()["drive"] is False
    assert sw("travelDriveAlerts", True) and sw("travelRoadAlerts", False) and client.get("/travel/map", headers=riya).json()["drive"] is False
    assert sw("travelRoadAlerts", True) and client.get("/travel/map", headers=riya).json()["drive"] is True


def test_find_a_village_by_name_or_pin_needs_its_switch(client, riya, admin, on):
    from app import geo_india as G; from app.db import SessionLocal
    sw = lambda k, v: client.put("/admin/travel/switch", headers=admin, json={"key": k, "on": v}).status_code == 200 and (cache.clear() or True)
    with SessionLocal() as db:
        G.ensure_seed(db)
        for pin, office, demo, lat in (("682991", "Vypin Test Village", False, 10.05), ("682992", "Vypin Demo", True, 10.06), ("682993", "Vypin No Point", False, None)):
            db.merge(G.GeoPin(pin=pin, state_code="KL", district_id="KL:none", office=office, demo=demo, lat=lat, lng=76.2 if lat else None))
        db.commit()
    try:
        assert sw("travelVillages", False) and client.get("/travel/map", headers=riya).json()["villages"] is False
        assert client.get("/travel/map/find?q=vypin", headers=riya).status_code == 403
        assert sw("travelVillages", True) and client.get("/travel/map", headers=riya).json()["villages"] is True
        got = client.get("/travel/map/find?q=vypin", headers=riya).json()
        assert [x["name"] for x in got["found"]] == ["Vypin Test Village"] and got["found"][0]["state"] == "Kerala" and got["source"] == "India Post open data"
        assert [x["pin"] for x in client.get("/travel/map/find?q=682991", headers=riya).json()["found"]] == ["682991"]
        assert client.get("/travel/map/find?q=%25%25", headers=riya).json()["found"] == []          # the text is matched literally
    finally:
        with SessionLocal() as db: db.query(G.GeoPin).filter(G.GeoPin.pin.in_(["682991", "682992", "682993"])).delete(); db.commit()


def test_add_a_place_goes_to_the_staff_desk_and_shows_only_when_accepted(client, riya, admin, on):
    sw = lambda k, v: client.put("/admin/travel/switch", headers=admin, json={"key": k, "on": v}).status_code == 200 and (cache.clear() or True)
    new = {"what": "add", "name": "Biju Tea Stall", "kind": "tea_stall", "lat": 9.9671, "lng": 76.2401}
    assert sw("travelSuggest", False) and client.get("/travel/map", headers=riya).json()["suggest"] == []
    assert client.post("/travel/map/suggest", headers=riya, json=new).status_code == 403
    assert sw("travelSuggest", True) and {"kind": "tea_stall", "name": "Tea stall"} in client.get("/travel/map", headers=riya).json()["suggest"]
    assert client.post("/travel/map/suggest", headers=riya, json={**new, "kind": "speed_camera"}).status_code == 422      # only the listed kinds
    assert client.post("/travel/map/suggest", headers=riya, json={**new, "lat": 51.5, "lng": 0}).status_code == 422       # India only
    assert client.post("/travel/map/suggest", headers=riya, json={"what": "fix", "placeId": "nope", "lat": 9.96, "lng": 76.24, "note": "closed for good"}).status_code == 404
    s = client.post("/travel/map/suggest", headers=riya, json=new).json(); assert s["state"] == "new"
    near_ = lambda: [p["name"] for p in client.get("/travel/map/places?lat=9.967&lng=76.24&layer=near:food", headers=riya).json()["places"]]
    assert "Biju Tea Stall" not in near_()                                    # nothing shows before staff accept it
    d = client.get("/admin/travel/suggestions", headers=admin).json(); assert d["waiting"] >= 1 and "user_id" not in d["items"][0] and "userId" not in d["items"][0]
    assert client.put(f"/admin/travel/suggestions/{s['id']}", headers=riya, json={"ok": True}).status_code in (401, 403)
    assert client.put(f"/admin/travel/suggestions/{s['id']}", headers=admin, json={"ok": True}).json()["state"] == "shown"
    assert client.put(f"/admin/travel/suggestions/{s['id']}", headers=admin, json={"ok": True}).status_code == 404        # decided once
    assert "Biju Tea Stall" in near_() and T.PEOPLE_AREA not in [c["area"] for c in client.get("/travel/map", headers=riya).json()["cities"]]
    assert client.get("/travel/map/suggest", headers=riya).json()["mine"][0]["state"] == "shown"
    for i in range(T.OPEN_MAX): assert client.post("/travel/map/suggest", headers=riya, json={**new, "name": f"Shop {i}"}).status_code == 200
    assert client.post("/travel/map/suggest", headers=riya, json={**new, "name": "One more"}).status_code == 429
    from app.db import SessionLocal
    with SessionLocal() as db: db.query(T.TravelSuggestion).delete(); db.query(T.TravelPlace).filter(T.TravelPlace.area == T.PEOPLE_AREA).delete(); db.commit()


def test_places_looked_at_before_is_a_switch_only_the_server_keeps_nothing(client, riya, admin, on):
    sw = lambda k, v: client.put("/admin/travel/switch", headers=admin, json={"key": k, "on": v}).status_code == 200 and (cache.clear() or True)
    assert sw("travelHistory", False) and client.get("/travel/map", headers=riya).json()["history"] is False
    assert sw("travelHistory", True) and client.get("/travel/map", headers=riya).json()["history"] is True
    import inspect; assert "TravelHistory" not in inspect.getsource(T)          # no table: the list lives on the phone


def test_staff_picks_show_near_the_map_only_with_their_switch(client, riya, admin, on):
    sw = lambda k, v: client.put("/admin/travel/switch", headers=admin, json={"key": k, "on": v}).status_code == 200 and (cache.clear() or True)
    from app.db import SessionLocal
    with SessionLocal() as db:
        db.merge(T.TravelPlace(id="pickt1", area="Pick Town", name="Pick Cafe", kind="cafe", cell="{}:{}".format(*T._cell(9.9672, 76.2402)), lat=9.9672, lng=76.2402)); db.commit()
    try:
        assert client.post("/admin/travel/picks", headers=riya, json={"name": "Pick Cafe", "area": "Pick Town"}).status_code in (401, 403)
        assert client.post("/admin/travel/picks", headers=admin, json={"name": "No Such", "area": "Pick Town"}).status_code == 404
        v = client.post("/admin/travel/picks", headers=admin, json={"name": "Pick Cafe", "area": "Pick Town", "line": "Good filter coffee"}).json()
        assert [(x["name"], x["gone"]) for x in v["picks"] if x["id"] == "pickt1"] == [("Pick Cafe", False)]
        assert sw("travelPicks", False) and client.get("/travel/map", headers=riya).json()["picks"] is False
        assert client.get("/travel/map/picks?lat=9.967&lng=76.24", headers=riya).status_code == 403
        assert sw("travelPicks", True); got = client.get("/travel/map/picks?lat=9.967&lng=76.24", headers=riya).json()
        assert got["label"] == "Picked by our team" and [(p["name"], p["line"]) for p in got["picks"]] == [("Pick Cafe", "Good filter coffee")]
        assert client.get("/travel/map/picks?lat=28.6&lng=77.2", headers=riya).json()["picks"] == []           # far away: nothing
        left = client.delete("/admin/travel/picks?id=pickt1", headers=admin).json()["picks"]; assert all(x["id"] != "pickt1" for x in left)
        assert client.get("/travel/map/picks?lat=9.967&lng=76.24", headers=riya).json()["picks"] == []
    finally:
        with SessionLocal() as db: db.query(T.TravelPlace).filter(T.TravelPlace.id == "pickt1").delete(); db.query(T.M.KV).filter(T.M.KV.ns == "settings", T.M.KV.key == "travelPicks").delete(); db.commit()


# Owner 14 Dec 2026 (TRAVEL_14DEC 2-6): rental, chargers, night, public, one filter, the emergency page. All OFF until the admin turns them on.
MORE_PLACES = [{"id": "r1", "name": "Testpur Bike Rent", "kind": "motorcycle_rental", "lat": 9.9670, "lng": 76.2400, "hours": "09:00-21:00", "more": {"wheels": [2], "fuel": ["petrol"], "rent": "Rs 500 a day"}},
               {"id": "r2", "name": "No Details Rent", "kind": "car_rental", "lat": 9.9671, "lng": 76.2401},
               {"id": "c1", "name": "Testpur Charger", "kind": "charging_station", "lat": 9.9669, "lng": 76.2403, "hours": "24/7", "more": {"plugs": ["ccs2", "type2"], "wheels": [4]}},
               {"id": "c2", "name": "Old Charger", "kind": "charging_station", "lat": 9.9675, "lng": 76.2404, "more": {"plugs": ["socket"]}},
               {"id": "n1", "name": "Testpur Bar", "kind": "bar", "lat": 9.9668, "lng": 76.2401}, {"id": "p1", "name": "Testpur Park", "kind": "park", "lat": 9.9667, "lng": 76.2402},
               {"id": "h1", "name": "Testpur Hospital", "kind": "hospital", "lat": 9.9690, "lng": 76.2410, "phone": "0484 000000"}, {"id": "po1", "name": "Testpur Police", "kind": "police", "lat": 9.9650, "lng": 76.2390}]
NEW = ("travelParking", "travelRental", "travelChargers", "travelNight", "travelPublic", "travelFit", "travelPets", "travelFilter", "travelMap3d")

def _load_more(client, admin): assert client.post("/admin/travel/places", headers=admin, json={**KOCHI, "places": KOCHI["places"] + MORE_PLACES}).status_code == 200
def _sw(client, admin, key, on_=True):
    assert client.put("/admin/travel/switch", headers=admin, json={"key": key, "on": on_}).status_code == 200; cache.clear()

def test_new_parts_start_off():
    assert not any(BASE["features"][k] for k in (*NEW, "travelEmergency", "travelHome"))

def test_new_groups_are_off_then_each_has_its_own_switch(client, riya, admin, on):
    _load_more(client, admin); at = "lat=9.967&lng=76.24"
    for k in (*NEW, "travelEmergency"): _sw(client, admin, k, False)
    for layer in ("rental", "charge", "night", "public", "fit", "pets"): assert client.get(f"/travel/map/places?{at}&layer=near:{layer}", headers=riya).status_code == 403
    m = client.get("/travel/map", headers=riya).json(); assert m["filter"] is None and m["emergency"] is False and m["more"] == []
    _sw(client, admin, "travelRental")
    got = client.get(f"/travel/map/places?{at}&layer=near:rental", headers=riya).json()["places"]
    assert {p["name"] for p in got} == {"Testpur Bike Rent", "No Details Rent"}
    assert next(p for p in got if p["id"] == "r1")["more"] == {"wheels": [2], "fuel": ["petrol"], "rent": "Rs 500 a day"} and "more" not in next(p for p in got if p["id"] == "r2")   # never invented
    assert client.get(f"/travel/map/places?{at}&layer=near:night", headers=riya).status_code == 403
    assert [x["key"] for x in client.get("/travel/map", headers=riya).json()["more"]] == ["rental"]

def test_pet_places_have_their_own_switch(client, riya, admin, on):
    pets = [{"id": "v1", "name": "Testpur Animal Clinic", "kind": "veterinary", "lat": 9.9668, "lng": 76.2402, "phone": "0484 000001"}, {"id": "v2", "name": "Testpur Pet Shop", "kind": "pet", "lat": 9.9669, "lng": 76.2401}]
    assert client.post("/admin/travel/places", headers=admin, json={**KOCHI, "places": KOCHI["places"] + MORE_PLACES + pets}).status_code == 200; _sw(client, admin, "travelPets")
    assert {p["id"] for p in client.get("/travel/map/places?lat=9.967&lng=76.24&layer=near:pets", headers=riya).json()["places"]} == {"v1", "v2"}

def test_filter_leaves_out_what_is_not_known_and_counts_it(client, riya, admin, on):
    _load_more(client, admin); at = "lat=9.967&lng=76.24"
    _sw(client, admin, "travelFilter", False)
    assert client.get(f"/travel/map/places?{at}&layer=near:charge&plug=ccs2", headers=riya).status_code == 403      # the filter has its own switch
    _sw(client, admin, "travelFilter")
    assert set(client.get("/travel/map", headers=riya).json()["filter"]) == {"wheels", "fuel", "plugs"}
    r = client.get(f"/travel/map/places?{at}&layer=near:charge&plug=ccs2", headers=riya).json(); assert [p["name"] for p in r["places"]] == ["Testpur Charger"] and r["notKnown"] == 0
    r = client.get(f"/travel/map/places?{at}&layer=near:charge&h24=true", headers=riya).json(); assert [p["name"] for p in r["places"]] == ["Testpur Charger"] and r["notKnown"] == 1
    r = client.get(f"/travel/map/places?{at}&layer=near:rental&wheels=2&rent=true", headers=riya).json(); assert [p["name"] for p in r["places"]] == ["Testpur Bike Rent"] and r["notKnown"] == 1
    assert client.get(f"/travel/map/places?{at}&layer=near:rental&wheels=4", headers=riya).json()["places"] == []
    assert client.get(f"/travel/map/places?{at}&layer=near:rental&km=0.5", headers=riya).json()["notKnown"] == 0
    assert client.get(f"/travel/map/places?{at}&layer=places&open=true", headers=riya).status_code == 422
    assert client.get(f"/travel/map/places?{at}&layer=near:rental&plug=usb", headers=riya).status_code == 422

def test_open_now_is_only_said_for_plain_hours():
    mon10, sun23 = (0, 600), (6, 1380)
    assert T.open_now("24/7") is True and T.open_now("") is None and T.open_now("sunrise-sunset") is None and T.open_now("Mo-Fr 09:00-17:00; PH off", mon10) is None
    assert T.open_now("09:00-21:00", mon10) is True and T.open_now("09:00-21:00", sun23) is False
    assert T.open_now("Mo-Sa 09:00-21:00; Su off", mon10) is True and T.open_now("Mo-Sa 09:00-21:00; Su off", sun23) is False
    late = "Mo-Sa 18:00-02:00; Su off"      # vibeloop8: Monday 01:00 is Sunday night, and Sunday is off
    assert T.open_now(late, (0, 60)) is False and T.open_now(late, (6, 60)) is True and T.open_now(late, (6, 1200)) is False and T.open_now(late, (0, 1200)) is True and T.open_now("18:00-02:00", (2, 60)) is True
    assert T.open_now("18:00-02:00", sun23) is True and T.open_now("Sa,Su 10:00-12:00, 22:00-23:30", sun23) is True and T.open_now("Sa,Su 10:00-12:00", mon10) is None

def test_emergency_page(client, riya, admin, on):
    _load_more(client, admin)
    _sw(client, admin, "travelEmergency", False)
    assert client.get("/travel/emergency", headers=riya).status_code == 403
    _sw(client, admin, "travelEmergency")
    e = client.get("/travel/emergency", headers=riya).json()
    assert [x["n"] for x in e["numbers"]] == ["112", "108", "101", "181", "1033", "1363", "1098"] and e["hospitals"] == [] and e["state"] == []
    e = client.get("/travel/emergency?lat=9.967&lng=76.24&state=KL", headers=riya).json()
    assert e["hospitals"][0]["name"] == "Testpur Hospital" and e["hospitals"][0]["phone"] and e["police"][0]["name"] == "Testpur Police"
    assert client.put("/admin/travel/emergency", headers=riya, json={"state": "KL", "numbers": []}).status_code == 403
    assert client.put("/admin/travel/emergency", headers=admin, json={"state": "KL", "numbers": [{"n": "call me", "name": "Bad"}]}).status_code == 422
    assert client.put("/admin/travel/emergency", headers=admin, json={"state": "kl", "numbers": [{"n": "1077", "name": "Disaster help"}]}).json()["states"] == {"KL": [{"n": "1077", "name": "Disaster help"}]}
    assert client.get("/travel/emergency?state=KL", headers=riya).json()["state"] == [{"n": "1077", "name": "Disaster help"}] and client.get("/travel/emergency?state=TN", headers=riya).json()["state"] == []
    assert client.put("/admin/travel/emergency", headers=admin, json={"state": "KL", "numbers": []}).json()["states"] == {}
    _sw(client, admin, "travel", False)                      # works without Places and travel, as the 360 viewer does
    assert client.get("/travel/emergency", headers=riya).status_code == 200


def test_the_map_has_its_own_name_from_the_admin(client, riya, admin, on):
    from app.map_shapes import map_tiles
    from app.db import SessionLocal
    assert client.get("/travel/map", headers=riya).json()["mapName"] == "VibeMap"
    assert client.put("/admin/kv/settings/mapTiles", headers=admin, json={"on": True, "url": "https://tiles.example/{z}/{x}/{y}.png", "credit": "© OpenStreetMap contributors", "name": "  Our   Map  "}).status_code == 200
    cache.clear(); m = client.get("/travel/map", headers=riya).json()
    assert m["mapName"] == "Our Map" and m["tiles"]["credit"] == "Map data credits: loopvib.com/licences" and m["tiles"]["name"] == "Our Map"      # the credit always travels with the map
    with SessionLocal() as db: assert map_tiles(db)["name"] == "Our Map"


def test_travel_home_and_all_india_lists(client, riya, admin, on):
    from app import geo_india as G
    from app.db import SessionLocal
    _load_more(client, admin); _sw(client, admin, "travelHome", False)
    assert client.get("/travel/home", headers=riya).status_code == 403 and client.get("/travel/browse", headers=riya).status_code == 403
    _sw(client, admin, "travelHome"); _sw(client, admin, "travelNight", False)
    h = client.get("/travel/home", headers=riya).json(); keys = [b["key"] for b in h["buttons"]]
    assert h["mapName"] == "VibeMap" and {"map", "fuel", "rental", "charge", "emergency", "list"} <= set(keys) and "night" not in keys and any(c["area"] == "Testpur" for c in h["cities"])
    has = lambda: "drive" in [b["key"] for b in client.get("/travel/home", headers=riya).json()["buttons"]]      # road and speed alerts: both switches, or no button
    _sw(client, admin, "travelRoadAlerts"); _sw(client, admin, "travelDriveAlerts"); assert has()
    _sw(client, admin, "travelRoadAlerts", False); assert not has()
    _sw(client, admin, "travelRoadAlerts"); _sw(client, admin, "travelDriveAlerts", False); assert not has()
    with SessionLocal() as db:
        if db.get(G.GeoState, "KL") is None: db.add(G.GeoState(code="KL", name="Kerala", kind="state", gst_code="32"))
        db.merge(G.GeoDistrict(id="KL:testd", state_code="KL", name="Test District", demo=False)); db.merge(G.GeoDistrict(id="KL:demo", state_code="KL", name="Demo District", demo=True))
        db.merge(G.GeoPin(pin="682981", state_code="KL", district_id="KL:testd", office="Testgram", demo=False, lat=9.96, lng=76.24))
        db.merge(G.GeoPin(pin="682982", state_code="KL", district_id="KL:testd", office="No Point", demo=False)); db.commit()
    try:
        assert any(s["code"] == "KL" for s in client.get("/travel/browse", headers=riya).json()["items"])
        d = client.get("/travel/browse?state=kl", headers=riya).json(); names = [x["name"] for x in d["items"]]; assert d["level"] == "districts" and "Test District" in names and "Demo District" not in names
        t = client.get("/travel/browse?district=KL:testd", headers=riya).json(); assert t["level"] == "towns" and [x["name"] for x in t["items"]] == ["Testgram"]
        assert client.get("/travel/browse?district=KL:demo", headers=riya).status_code == 404 and client.get("/travel/browse?state=ZZ", headers=riya).status_code == 404
        e = client.get("/travel/emergency?lat=9.961&lng=76.241", headers=riya)      # the nearest post office names the state
        assert client.put("/admin/travel/emergency", headers=admin, json={"state": "KL", "numbers": [{"n": "1077", "name": "Disaster help"}]}).status_code == 200 and e.status_code == 200
        assert client.get("/travel/emergency?lat=9.961&lng=76.241", headers=riya).json()["state"] == [{"n": "1077", "name": "Disaster help"}]
        _sw(client, admin, "travelMap", False)      # without the map: only the buttons that don't need it
        assert {b["key"] for b in client.get("/travel/home", headers=riya).json()["buttons"]} <= {"emergency", "local", "cost", "list", "trips"}
    finally:
        with SessionLocal() as db:
            db.query(G.GeoPin).filter(G.GeoPin.pin.in_(["682981", "682982"])).delete(); db.query(G.GeoDistrict).filter(G.GeoDistrict.id.in_(["KL:testd", "KL:demo"])).delete(); db.commit()
        client.put("/admin/travel/emergency", headers=admin, json={"state": "KL", "numbers": []})


def test_3d_look_is_its_own_switch(client, riya, admin, on):
    _sw(client, admin, "travelMap3d", False)      # `on` puts everything on; that it starts off is in test_new_parts_start_off
    assert client.get("/travel/map", headers=riya).json()["tilt"] is False
    _sw(client, admin, "travelMap3d")
    assert client.get("/travel/map", headers=riya).json()["tilt"] is True
    _sw(client, admin, "travelMap3d", False)
    assert client.get("/travel/map", headers=riya).json()["tilt"] is False


def test_the_drawn_ground_is_its_own_switch(client, riya, admin, on, monkeypatch):
    """Owner 27 Dec (via vibeloop1): an empty map box is never shown; with no background the phone draws a ground once mapGround is on."""
    from app.config_resolver import BASE
    monkeypatch.setitem(BASE["features"], "mapGround", False)      # the default; the `on` fixture opens every switch
    assert client.get("/travel/map", headers=riya).json()["ground"] is None
    monkeypatch.setitem(BASE["features"], "mapGround", True); cache.clear()
    assert client.get("/travel/map", headers=riya).json()["ground"] == "drawn"
    assert client.put("/admin/kv/settings/mapTiles", headers=admin, json={"on": True, "url": "https://tiles.example.in/{z}/{x}/{y}.png", "credit": "Test"}).status_code in (200, 201)
    cache.clear()
    m = client.get("/travel/map", headers=riya).json(); assert m["ground"] == "tiles" and m["tiles"]["url"].startswith("https://tiles.example.in/")


def test_an_empty_map_says_when_every_kind_is_off(client, riya, on, monkeypatch):
    """29 Dec phone round: with every kind of place switched off, Agra showed "No places here yet", which was untrue; the answer now says so."""
    for k in T.KINDS: monkeypatch.setitem(BASE["features"], k, False)
    cache.clear(); r = client.get("/travel/map/places?lat=9.967&lng=76.24", headers=riya).json(); assert r == {"places": [], "noKinds": True}
    monkeypatch.setitem(BASE["features"], "travelStays", True); cache.clear(); r = client.get("/travel/map/places?lat=9.967&lng=76.24", headers=riya).json(); assert "noKinds" not in r and r["places"]
