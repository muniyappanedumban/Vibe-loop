from app.db import SessionLocal
from app import models as M
from app import routes_places as P


class R:
    def __init__(self, status=200, data=None, content=b"", ctype="application/json"):
        self.status_code, self._d, self.content, self.headers = status, data, content, {"content-type": ctype}
    def json(self): return self._d


def _set_key(client, admin):
    r = client.put("/admin/integrations", headers=admin, json={"maps": {"provider": "google", "mode": "test", "key": "test-key-123"}})
    assert r.status_code == 200, r.text
    assert client.put("/admin/connect/plugs/maps", headers=admin, json={"dailyCallQuota": 1000, "callCostPaise": 100, "monthlySpendCapPaise": 200_000, "reason": "test"}).status_code == 200
    on = lambda k: client.put("/admin/vibemap/switch", headers=admin, json={"key": k, "on": True})
    r = on("mapGoogle"); assert r.status_code in (200, 202), r.text
    if r.status_code == 202:      # a second person says yes to exactly these limits (vibemap.open)
        from app import makerchecker as MC
        with SessionLocal() as db:
            db.merge(M.User(id="usr_plfin", handle="plfin", name="Fin", email="plfin@x.test", role="owner", password_hash="x")); db.commit()
            MC.decide(db, r.json()["request"]["id"], db.get(M.User, "usr_plfin"), True, "")
    assert on("mapGoogleSearch").status_code == 200


def test_search_without_key_uses_known_places(client, riya):
    r = client.post("/posts", headers=riya, json={"kind": "thought", "text": "chai at the lake", "place": "Ulsoor Lake", "lat": 12.98123, "lng": 77.62123})
    assert r.status_code == 200, r.text
    d = client.get("/places/search?q=ulsoor", headers=riya).json()
    assert d["provider"] == "vibeloop" and d["items"][0]["name"] == "Ulsoor Lake"
    assert d["items"][0]["lat"] == 12.98                                   # coarse only
    assert client.get("/places/preview?lat=12.9&lng=77.6", headers=riya).status_code == 404   # no key → no map image


def test_search_with_google(client, riya, admin, monkeypatch):
    _set_key(client, admin)
    seen = {}
    def fake_get(url, params=None, timeout=None):
        seen.update(params or {})
        return R(data={"status": "OK", "results": [{"name": "Cubbon Park", "formatted_address": "Bengaluru", "place_id": "g1",
                                                     "geometry": {"location": {"lat": 12.9763, "lng": 77.5929}}}]})
    monkeypatch.setattr(P.httpx, "get", fake_get)
    d = client.get("/places/search?names=1&q=cubbon&lat=12.97123&lng=77.59456", headers=riya).json()
    assert d["provider"] == "google" and d["items"][0]["placeId"] == "g1" and d["credit"] == "Google Maps"
    assert d["items"][0]["lat"] is None                                     # never drawn on our own map, never kept with a post
    assert seen["location"] == "12.97,77.59"                               # the user's own position is rounded before it leaves us
    assert "key" not in str(d)


def test_google_failure_degrades(client, riya, admin, monkeypatch):
    _set_key(client, admin)
    monkeypatch.setattr(P.httpx, "get", lambda *a, **k: R(data={"status": "REQUEST_DENIED"}))
    d = client.get("/places/search?names=1&q=anything", headers=riya).json()
    assert d["provider"] == "vibeloop" and d.get("degraded") is True


def test_reverse_is_approximate(client, riya, monkeypatch):
    monkeypatch.setattr(P.httpx, "get", lambda *a, **k: R(data={"results": []}))
    d = client.get("/places/reverse?lat=12.971599&lng=77.594566", headers=riya).json()
    assert d["approximate"] is True and d["lat"] == 12.97 and d["lng"] == 77.59 and d["name"] == ""   # nothing found, or no Maps key: no name, never the numbers


def test_nearby_public_posts_only_with_rounded_distance(client, riya, admin):
    assert client.put("/admin/config/base", headers=admin, json={"features": {"nearby": True}}).status_code == 200   # R6: Nearby is off by default
    u1 = client.post("/auth/login", json={"email": "riya@vibeloop.app", "password": __import__("app.seed", fromlist=["x"]).DEMO_PASSWORD})
    near = client.post("/posts", headers=riya, json={"kind": "thought", "text": "near post", "place": "MG Road", "lat": 12.975, "lng": 77.606}).json()
    far = client.post("/posts", headers=riya, json={"kind": "thought", "text": "far post", "place": "Mysuru", "lat": 12.30, "lng": 76.64}).json()
    quiet = client.post("/posts", headers=riya, json={"kind": "thought", "text": "quiet post", "place": "MG Road", "lat": 12.975, "lng": 77.606, "audience": "quiet"}).json()
    d = client.get("/places/nearby?lat=12.97&lng=77.60&radiusKm=5", headers=riya).json()
    ids = [x["id"] for x in d["items"]]
    assert near["id"] in ids and far["id"] not in ids and quiet["id"] not in ids
    item = next(x for x in d["items"] if x["id"] == near["id"])
    assert item["distanceKm"] >= 1 and "lat" not in item and "lng" not in item


def test_switch_off(client, riya, admin):
    client.put("/admin/config/base", headers=admin, json={"features": {"places": False}})
    assert client.get("/places/search?q=abc", headers=riya).status_code == 403


def test_an_area_is_found_by_its_post_office_or_pin(client, riya):
    """Where no map is loaded or Travel is off, a lift still has its "to"."""
    from app.db import SessionLocal
    from app.geo_india import GeoDistrict, GeoPin
    with SessionLocal() as db:
        if not db.get(GeoDistrict, "TN:walk"): db.add(GeoDistrict(id="TN:walk", state_code="TN", name="Walk")); db.flush()
        db.merge(GeoPin(pin="699991", state_code="TN", district_id="TN:walk", office="Zedpatti", lat=11.67, lng=78.13)); db.merge(GeoPin(pin="699992", state_code="TN", district_id="TN:walk", office="Zedpur")); db.commit()
    for q in ("zedp", "699991"):
        r = client.get("/places/search", params={"q": q}, headers=riya).json()["items"]; assert [(x["name"], x["address"], x["source"]) for x in r] == [("Zedpatti", "Walk, 699991", "post_office")] and r[0]["lat"] == 11.67      # one without a point is not offered
    with SessionLocal() as db: [db.delete(db.get(GeoPin, p)) for p in ("699991", "699992")]; db.delete(db.get(GeoDistrict, "TN:walk")); db.commit()
