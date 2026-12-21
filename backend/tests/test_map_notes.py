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
