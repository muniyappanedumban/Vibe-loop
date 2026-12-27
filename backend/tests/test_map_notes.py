"""Next phase #2 map memories, #12 trip story, #51 rain/road notes: OFF = 404; own posts only; road notes from real public posts nearby."""
import time
from app.config_resolver import BASE


def _post(client, h, text, lat, lng, place="Dharmapuri"):
    r = client.post("/posts", headers=h, json={"kind": "thought", "text": text, "place": place, "lat": lat, "lng": lng})
    assert r.status_code < 300, r.text; return r.json()


def test_all_three(client, riya, monkeypatch):
    for p in ("/me/map-memories",): assert client.get(p, headers=riya).status_code == 404
    assert client.get("/map/road-notes?lat=12.1&lng=78.1", headers=riya).status_code == 404
    t0 = int(time.time() * 1000) - 1000
    _post(client, riya, "Heavy rain, road closed near the bus stand", 12.127, 78.158)
    _post(client, riya, "Lovely evening", 12.20, 78.20)
    for k in ("mapMemories", "tripStory", "monsoonAlerts"): monkeypatch.setitem(BASE["features"], k, True)
    pins = client.get("/me/map-memories", headers=riya).json()["pins"]
    assert len(pins) >= 2 and all(p["lat"] is not None for p in pins)
    st = client.post("/me/trip-story", headers=riya, json={"fromAt": t0, "toAt": t0 + 3600000}).json()
    assert len(st["stops"]) == 2 and st["km"] > 5 and st["stops"][0]["at"] <= st["stops"][1]["at"]
    assert client.post("/me/trip-story", headers=riya, json={"fromAt": 10, "toAt": 5}).status_code == 400
    notes = client.get("/map/road-notes?lat=12.127&lng=78.158&km=5", headers=riya).json()["notes"]
    assert [n["text"][:5] for n in notes if n["text"].startswith(("Heavy", "Lovely"))] == ["Heavy"]


def test_route_story(client, riya, monkeypatch):
    t0 = int(time.time() * 1000) - 1000
    a = _post(client, riya, "Start", 9.93, 76.26, "Kochi"); b = _post(client, riya, "Tea", 10.08, 77.06, "Munnar")
    body = {"fromAt": t0, "toAt": t0 + 3600000, "mode": "bike"}
    assert client.post("/me/route-story/preview", headers=riya, json=body).status_code == 404
    monkeypatch.setitem(BASE["features"], "routeStory", True)
    pv = client.post("/me/route-story/preview", headers=riya, json={**body, "order": [b["id"], a["id"], "nope"]}).json()
    assert [s["place"] for s in pv["stops"]] == ["Munnar", "Kochi"] and pv["km"] > 50 and pv["mode"] == "bike"
    assert client.post("/me/route-story/preview", headers=riya, json={**body, "mode": "rocket"}).status_code == 400
    assert client.post("/me/route-story/preview", headers=riya, json={**body, "order": [a["id"]]}).status_code == 400
    r = client.post("/me/route-story", headers=riya, json={**body, "title": "Kerala loop"}).json()
    assert r["tripStory"]["title"] == "Kerala loop"
    post = client.get(f"/posts/{r['id']}", headers=riya).json()
    assert (post.get("canvas") or {}).get("tripStory", {}).get("mode") == "bike"


def test_raji_opens_trip_maker(client, riya, monkeypatch):
    from app.db import SessionLocal
    from app import models as M, rji_zero as Z
    db = SessionLocal(); u = db.get(M.User, "usr_riya")
    assert Z.trip_story_answer(db, u, "make my trip video") is None; db.close()
    monkeypatch.setitem(BASE["features"], "routeStory", True)
    db = SessionLocal(); __import__("app.config_resolver", fromlist=["x"]).invalidate(db); u = db.get(M.User, "usr_riya")
    a = Z.trip_story_answer(db, u, "make my bike trip video for 5 days")
    assert a["open"] == "TripStory" and a["params"] == {"mode": "bike", "days": 5}
    assert Z.trip_story_answer(db, u, "what's the weather") is None; db.close()


def test_route_story_cards(client, riya, monkeypatch):
    t0 = int(time.time() * 1000) - 1000
    _post(client, riya, "Home start", 9.93, 76.26, "Kochi"); _post(client, riya, "Chai stop", 10.08, 77.06, "Munnar"); _post(client, riya, "Back", 9.95, 76.27, "Kochi")
    monkeypatch.setitem(BASE["features"], "routeStory", True)
    r = client.post("/me/route-story/preview", headers=riya, json={"fromAt": t0, "toAt": t0 + 3600000, "mode": "train", "cards": ["board", "hideHome", "rain", "bogus"], "cover": "Coach S4"}).json()
    assert r["cards"] == ["board", "hideHome", "rain"] and r["cover"] == "Coach S4"
    assert r["stops"][0]["place"] is None and r["stops"][-1]["place"] is None and r["stops"][1]["note"] == "Chai stop"
    assert all("rain" in s for s in r["stops"])


def test_travel_timeline_kinds(client, riya, admin, monkeypatch):
    """Owner 27 Dec: four more kinds of the trip story. The admin's list decides which are offered; the loop map's answer stays as it was."""
    from app import map_notes as MN, models as M, rji_zero as Z
    from app.db import SessionLocal
    assert MN.spread(list(range(10)), 4) == [0, 3, 6, 9] and MN.spread([1, 2], 5) == [1, 2]
    thin = MN.spread(list(range(100)), 60); assert thin[0] == 0 and thin[-1] == 99 and len(set(thin)) == 60 and thin == sorted(thin)
    t0 = int(time.time() * 1000) - 1000
    _post(client, riya, "Start", 9.93, 76.27, "Kochi"); _post(client, riya, "Beach", 11.26, 75.78, "Kozhikode"); _post(client, riya, "Port", 12.91, 74.86, "Mangaluru")
    monkeypatch.setitem(BASE["features"], "routeStory", True); monkeypatch.setitem(BASE["features"], "routeStoryVideo", True)
    pv = lambda b: client.post("/me/route-story/preview", headers=riya, json=b)
    trip = {"fromAt": t0, "toAt": t0 + 3600000, "mode": "car"}; year = {**trip, "fromAt": t0 - 300 * 86400000}
    loop = pv(trip).json(); assert "kind" not in loop and len(loop["stops"]) == 3      # as before
    assert pv(year).status_code == 400                                                # the loop map is one trip
    assert pv({**year, "kind": "run"}).status_code == 403                             # not offered until the admin adds it
    assert pv({**year, "kind": "rocket"}).status_code == 400
    def offer(kinds, most=None):      # the way the Admin Panel saves it, so the list is checked like any setting
        r = client.put("/admin/config/base", headers=admin, json={"defaults": {"travel": {"routeKinds": kinds}}, **({"limits": {"routeLineStops": most}} if most else {})}); assert r.status_code == 200, r.text
    assert client.put("/admin/config/base", headers=admin, json={"defaults": {"travel": {"routeKinds": ["loop", "rocket"]}}}).status_code == 400      # only the five kinds there are
    offer(["loop", "run", "year"])
    r = pv({**year, "kind": "run"}).json(); assert r["kind"] == "run" and [s["place"] for s in r["stops"]] == ["Kochi", "Kozhikode", "Mangaluru"] and 330 < r["km"] < 370
    assert pv({**year, "kind": "months"}).status_code == 403 and pv({**year, "kind": "run", "fromAt": t0 - 400 * 86400000}).status_code == 400
    posted = client.post("/me/route-story", headers=riya, json={**year, "kind": "year", "title": "My travel timeline"}).json()
    assert posted["tripStory"]["kind"] == "year" and posted["tripStory"]["title"] == "My travel timeline"
    assert client.post("/me/route-story/video", headers=riya, json={**year, "kind": "run"}).status_code == 400      # the video is the loop map's
    offer(["loop", "run", "year"], 2)
    assert [s["place"] for s in pv({**year, "kind": "run"}).json()["stops"]] == ["Kochi", "Mangaluru"]      # thinned evenly, first and last kept
    offer([]); assert pv(trip).status_code == 200 and pv({**year, "kind": "run"}).status_code == 403          # an empty list leaves the loop map
    # the map under the running map: the admin's one choice for every map, or nothing
    g = client.get("/map/ground", headers=riya).json(); assert g["tiles"] is None and g["mapName"]
    assert client.get("/map/ground").status_code in (401, 403)
    with SessionLocal() as db: db.merge(M.KV(ns="settings", key="mapTiles", value={"on": True, "url": "https://t.example.com/{z}/{x}/{y}.png", "credit": "c"})); db.commit()
    try: assert client.get("/map/ground", headers=riya).json()["tiles"]["url"] == "https://t.example.com/{z}/{x}/{y}.png"
    finally:
        with SessionLocal() as db: db.delete(db.get(M.KV, ("settings", "mapTiles"))); db.commit()
    # RAJI opens the maker with the kind the person named, never one that is not offered
    offer(["loop", "run", "year"])
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya")
        assert Z.trip_story_answer(db, u, "make my travel timeline")["params"] == {"mode": "car", "days": 365, "kind": "run"}
        assert Z.trip_story_answer(db, u, "make my train travel timeline in numbers for 6 months")["params"] == {"mode": "train", "days": 180, "kind": "year"}
        assert Z.trip_story_answer(db, u, "month by month travel timeline")["params"] == {"mode": "car", "days": 3}      # months is not offered: the loop map
        assert Z.trip_story_answer(db, u, "make my bike trip video for 5 days")["params"] == {"mode": "bike", "days": 5}
