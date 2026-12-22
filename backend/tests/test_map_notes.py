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
