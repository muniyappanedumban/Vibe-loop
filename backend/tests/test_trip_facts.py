"""21 Dec (vibeloop8): trip story facts typed by staff (tripFacts OFF). Empty tables say so; near stops only; nothing faked."""
import time
from app.config_resolver import BASE


def _post(client, h, text, lat, lng, place):
    r = client.post("/posts", headers=h, json={"kind": "thought", "text": text, "place": place, "lat": lat, "lng": lng}); assert r.status_code < 300, r.text


def test_trip_facts(client, riya, admin, monkeypatch):
    t0 = int(time.time() * 1000) - 1000
    _post(client, riya, "Start", 9.93, 76.26, "Kochi"); _post(client, riya, "Top", 10.08, 77.06, "Munnar"); _post(client, riya, "Down", 9.95, 76.30, "Kochi")
    body = {"fromAt": t0, "toAt": t0 + 3600000, "mode": "bike", "cards": ["summit", "tolls", "states", "steps", "bends", "board"], "steps": 8000}
    monkeypatch.setitem(BASE["features"], "routeStory", True)
    r = client.post("/me/route-story/preview", headers=riya, json=body).json(); assert "facts" not in r and r["cards"] == ["board"]   # tripFacts OFF
    monkeypatch.setitem(BASE["features"], "tripFacts", True)
    f = client.post("/me/route-story/preview", headers=riya, json=body).json()["facts"]
    assert f["summit"] == {"empty": True} and f["states"] == {"empty": True} and f["steps"] == {"count": 8000} and f["bends"]["at"] == [1]
    assert client.put("/admin/trip-facts/summits", headers=riya, json={"rows": []}).status_code == 403
    assert client.put("/admin/trip-facts/summits", headers=admin, json={"rows": [{"place": "Top Station", "lat": 10.1, "lng": 77.05, "height_m": 1880}, {"place": "Far hill", "lat": 12.0, "lng": 78.0, "height_m": 2000}]}).status_code == 200
    assert client.put("/admin/trip-facts/summits", headers=admin, json={"rows": [{"place": "x"}]}).status_code == 422
    assert client.put("/admin/trip-facts/states", headers=admin, json={"rows": [{"state": "Kerala", "south": 8.2, "north": 12.8, "west": 74.8, "east": 77.4}]}).status_code == 200
    assert client.put("/admin/trip-facts/roads", headers=admin, json={"rows": [{"road": "NH 85", "frm": "Kochi", "to": "Munnar", "toll": True, "fee_paise": {"car": 9000}}]}).status_code == 200
    f = client.post("/me/route-story/preview", headers=riya, json=body).json()["facts"]
    assert [x["place"] for x in f["summit"]["rows"]] == ["Top Station"] and f["states"]["count"] == 1 and f["tolls"]["rows"][0]["road"] == "NH 85"
    assert client.get("/admin/trip-facts/nope", headers=admin).status_code == 404
