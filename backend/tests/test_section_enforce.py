"""R6 (owner 30 Nov, vibeloop1's order): a section switched off in admin is off on the server too, not only hidden in the app.
Off refuses NEW actions; ending, leaving, stopping a share and reading your own results stay open."""
import pytest
from app.flags_enforce import flags_for


def _set(client, admin, **f):
    r = client.put("/admin/config/base", headers=admin, json={"features": f}); assert r.status_code == 200, r.text


@pytest.mark.parametrize("method,path,flag", [
    ("GET", "/places/nearby", "nearby"), ("POST", "/orbit/shares", "nearby"), ("PUT", "/orbit/me/location", "nearby"),
    ("POST", "/studio/fx", "studioFx"),
])
def test_rule_names_the_section(method, path, flag):
    assert flag in flags_for(method, path)


@pytest.mark.parametrize("method,path", [
    ("DELETE", "/orbit/shares"), ("GET", "/orbit/status"),
    ("GET", "/studio/fx/j1"), ("GET", "/me/recently-viewed"), ("GET", "/admin/live"),
])
def test_ways_out_and_own_results_stay_open(method, path):
    assert not ({"live", "nearby", "studioFx", "recall"} & set(flags_for(method, path)))


def test_a_path_under_two_switches_checks_both():
    assert flags_for("GET", "/places/nearby") == ["places", "nearby"]


def test_live_off_stops_starting_a_stream_but_not_ending_one(client, riya, admin):
    from app.middleware import config_area
    assert config_area("/live") == ("screen", ("Live", "live")) and config_area("/live/lv1/join") == ("screen", ("Live", "live"))
    assert config_area("/live/lv1/end") is None
    _set(client, admin, live=False)
    assert client.post("/live", headers=riya, json={"title": "hello all"}).status_code == 403
    assert client.post("/live/lv_none/join", headers=riya).status_code == 403
    assert client.post("/live/lv_none/end", headers=riya).status_code == 404   # ending is never blocked: it reaches the route (no such live)


def test_nearby_off_stops_location_queries(client, riya, admin):
    _set(client, admin, nearby=False, orbit=True, places=True)
    r = client.get("/places/nearby?lat=12.97&lng=77.60&radiusKm=5", headers=riya)
    assert r.status_code == 403 and r.json()["feature"] == "nearby"
    assert client.put("/orbit/me/location", headers=riya, json={"lat": 12.9, "lng": 77.6}).json().get("feature") == "nearby"
    assert client.post("/orbit/shares", headers=riya, json={"viewerIds": ["u1"], "ttlMin": 15}).json().get("feature") == "nearby"
    assert client.delete("/orbit/shares", headers=riya).status_code == 200      # stopping is never blocked
    assert client.get("/orbit/status", headers=riya).status_code == 200
    _set(client, admin, nearby=True)
    assert client.get("/places/nearby?lat=12.97&lng=77.60&radiusKm=5", headers=riya).status_code == 200


def test_studio_fx_off_stops_new_jobs(client, riya, admin):
    _set(client, admin, studioFx=False)
    r = client.post("/studio/fx", headers=riya, json={})
    assert r.status_code == 403 and r.json()["feature"] == "studioFx"


def test_recall_read_stays_open(client, riya, admin):
    _set(client, admin, recall=False)
    assert client.get("/me/recently-viewed", headers=riya).status_code == 200
