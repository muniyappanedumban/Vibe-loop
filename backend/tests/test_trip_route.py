"""Directions by vehicle and trip cost (owner 14 Dec 2026): OFF by default, our own road server only, nothing guessed, nothing kept."""
import httpx, pytest
from app import trip_route as R
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from app import models as M
from tests.test_travel import on  # noqa: F401

A, B = {"lat": 11.4086, "lng": 76.6956}, {"lat": 11.4130, "lng": 76.7042}
TRIP = {"trip": {"summary": {"length": 1.634, "time": 251.2, "has_toll": False, "has_ferry": False, "has_highway": True},
                 "legs": [{"shape": "abc", "maneuvers": [{"type": 1, "instruction": "Drive east.", "length": 0.14, "time": 20, "begin_shape_index": 0},
                                                         {"type": 15, "instruction": "Turn left onto Commercial Road.", "length": 1.49, "time": 231, "begin_shape_index": 4}, {"type": 4, "instruction": "You have arrived.", "length": 0, "time": 0, "begin_shape_index": 90}]}]}}

@pytest.fixture()
def road(monkeypatch):
    sent = []; answer = {"status": 200, "json": TRIP}
    def post(url, json=None, timeout=None, follow_redirects=None):
        sent.append((url, json, follow_redirects))
        if isinstance(answer["json"], Exception): raise answer["json"]
        return httpx.Response(answer["status"], json=answer["json"], request=httpx.Request("POST", url))
    monkeypatch.setenv("TRAVEL_ROUTER_URL", "http://road.internal:8002/"); monkeypatch.setattr(httpx, "post", post)
    return sent, answer

def ask(client, who, **x): return client.post("/travel/route", headers=who, json={"start": A, "to": B, **x})

def test_off_by_default(client, riya, admin, road):
    assert BASE["features"]["travelRoute"] is False and BASE["features"]["travelCost"] is False
    assert ask(client, riya).status_code == 403 and client.get("/travel/cost", headers=riya).status_code == 403 and not road[0]
    assert client.post("/travel/route", json={"start": A, "to": B}).status_code == 401

def test_each_vehicle_asks_its_own_way(client, riya, on, road):
    for by, costing in R.COSTING.items():
        r = ask(client, riya, by=by); assert r.status_code == 200 and road[0][-1][1]["costing"] == costing
    url, body, follow = road[0][-1]
    assert url == "http://road.internal:8002/route" and follow is False and "riya" not in str(body)
    w = r.json()["ways"][0]
    assert (w["km"], w["min"], w["toll"], w["line"]) == (1.63, 4, False, "abc") and [s["turn"] for s in w["steps"]] == ["start", "left", "end"] and w["steps"][1]["m"] == 1490 and r.json()["live"] is False

def test_stops_on_the_way(client, riya, on, road, monkeypatch):
    via = [{"lat": 11.41, "lng": 76.70}]; assert ask(client, riya, via=via).status_code == 403 and not road[0]      # its own switch
    assert client.get("/travel/map", headers=riya).json()["stops"] is False
    monkeypatch.setitem(BASE["features"], "routeStops", True); cache.clear()
    one, two = [(11_408600, 76_695600), (11_410000, 76_700000)], [(11_410000, 76_700000), (11_411000, 76_699000), (11_413000, 76_704200)]
    leg = lambda pts, km, sec: {"shape": _raw(pts), "summary": {"length": km, "time": sec}, "maneuvers": [{"type": 1, "instruction": "Go.", "length": km, "time": sec, "begin_shape_index": 0}, {"type": 4, "instruction": "There.", "length": 0, "time": 0, "begin_shape_index": len(pts) - 1}]}
    road[1]["json"] = {"trip": {"summary": {"length": 3, "time": 600}, "legs": [leg(one, 1, 120), leg(two, 2, 480)]}}
    r = ask(client, riya, via=via); assert r.status_code == 200, r.text
    body, w = road[0][-1][1], r.json()["ways"][0]; assert [x["lat"] for x in body["locations"]] == [A["lat"], 11.41, B["lat"]] and "alternates" not in body
    n = R._nums(w["line"]); y = x = 0; pts = []
    for i in range(0, len(n), 2): y += n[i]; x += n[i + 1]; pts.append((y, x))
    assert pts == one + two and [s["at"] for s in w["steps"]] == [0, 1, 2, 4] and w["stops"] == [{"km": 1.0, "min": 2}, {"km": 2.0, "min": 8}]
    assert ask(client, riya, via=via * 9).status_code == 422 and ask(client, riya, by="walk", via=[{"lat": 28.6, "lng": 77.2}]).status_code == 422      # nine; and a walk by way of Delhi

def _raw(pts):
    """The road server's own way of writing a line, written here once more so the test does not lean on the code it checks."""
    out, la, ln = "", 0, 0
    for y, x in pts:
        for v in (y - la, x - ln):
            v = ~(v << 1) if v < 0 else v << 1
            while v >= 32: out += chr((32 | (v & 31)) + 63); v >>= 5
            out += chr(v + 63)
        la, ln = y, x
    return out

def test_avoid_tolls_and_limits(client, riya, on, road):
    assert ask(client, riya, avoidTolls=True).status_code == 200 and road[0][-1][1]["costing_options"] == {"auto": {"use_tolls": 0.0}}
    n = len(road[0])
    assert ask(client, riya, by="walk", to={"lat": 28.6, "lng": 77.2}).status_code == 422 and ask(client, riya, to={"lat": 51.5, "lng": 0.1}).status_code == 422 and ask(client, riya, by="plane").status_code == 422 and len(road[0]) == n
    assert ask(client, riya, to={"lat": 28.6, "lng": 77.2}).status_code == 200      # the whole of India by car

def test_road_server_faults_are_said_plainly(client, riya, on, road, monkeypatch):
    for status, js, want in ((400, {"error": "No path could be found"}, 404), (500, {}, 503), (200, {"odd": 1}, 503), (200, httpx.ConnectError("x"), 503), (200, httpx.ReadTimeout("x"), 503)):
        road[1].update(status=status, json=js); r = ask(client, riya); assert r.status_code == want and "road.internal" not in r.text
    monkeypatch.delenv("TRAVEL_ROUTER_URL"); assert ask(client, riya).status_code == 503 and client.get("/travel/map", headers=riya).json()["route"] is False

def test_a_limit_for_one_person(client, riya, on, road, monkeypatch):
    monkeypatch.setattr(R, "PER_HOUR", 2); from app.ratelimit import limiter
    codes = [ask(client, riya).status_code for _ in range(130)]; assert 429 in codes

def test_the_points_are_not_kept(client, riya, on, road):
    assert ask(client, riya).status_code == 200
    with SessionLocal() as db: assert not [x for x in db.query(M.Audit).all() if "11.40" in str(x.__dict__)]

def test_prices_come_from_staff_only(client, riya, admin, on):
    d = client.get("/travel/cost?state=TN", headers=riya).json()
    assert d["price"] is None and d["priceFor"] is None and len(d["vehicles"]) == len(R.VEHICLES) and len(d["states"]) >= 36
    put = lambda st, **p: client.put("/admin/travel/cost/price", headers=admin, json={"state": st, "price": p})
    assert put("IN", petrol=103.5).status_code == 200 and put("tn", petrol=101.2, ev=18).status_code == 200
    tn, kl = client.get("/travel/cost?state=TN", headers=riya).json(), client.get("/travel/cost?state=KL", headers=riya).json()
    assert tn["price"]["petrol"] == 101.2 and tn["priceFor"] == "TN" and tn["price"]["at"] and "diesel" not in tn["price"] and kl["price"]["petrol"] == 103.5 and kl["priceFor"] == "IN"
    assert put("ZZ", petrol=1).status_code == 422 and put("TN", petrol=-1).status_code == 422 and client.put("/admin/travel/cost/price", headers=riya, json={"state": "TN", "price": {}}).status_code in (401, 403)
    assert put("TN").json()["prices"].keys() == {"IN"}

def test_vehicle_list(client, riya, admin, on):
    v = {"id": "my-bus", "kind": "bus", "name": "College bus", "fuel": "diesel", "per": 4, "tank": 160}
    put = lambda l: client.put("/admin/travel/cost/vehicles", headers=admin, json={"vehicles": l})
    assert put([v, v]).status_code == 422 and put([{**v, "per": 0}]).status_code == 422 and put([v]).status_code == 200
    assert [x["id"] for x in client.get("/travel/cost", headers=riya).json()["vehicles"]] == ["my-bus"]
    assert put([]).json()["ownVehicles"] is False and len(client.get("/travel/cost", headers=riya).json()["vehicles"]) == len(R.VEHICLES)

def test_staff_can_test_the_road_server(client, riya, admin, road, monkeypatch):
    assert client.post("/admin/travel/route/test", headers=admin).json()["ok"] is True and client.post("/admin/travel/route/test", headers=riya).status_code in (401, 403)
    monkeypatch.delenv("TRAVEL_ROUTER_URL"); r = client.post("/admin/travel/route/test", headers=admin).json(); assert r["ok"] is False and "TRAVEL_ROUTER_URL" in r["says"]

def test_the_road_server_box_in_the_admin_is_optional(client, riya, admin, on, road, monkeypatch):
    put = lambda u, h=admin: client.put("/admin/travel/route/server", headers=h, json={"url": u})  # noqa: E731
    assert put("https://road.example.in").status_code == 409      # the server's own setting comes first
    monkeypatch.delenv("TRAVEL_ROUTER_URL"); assert client.get("/travel/map", headers=riya).json()["route"] is False and put("https://road.example.in", riya).status_code == 403
    for bad in ("http://road.example.in", "https://a@b.in", "https://127.0.0.1:8002", "https://169.254.169.254"): assert put(bad).status_code == 422, bad
    monkeypatch.setattr("app.safe_links.outbound_problem", lambda u, *a: None)
    try:
        assert put("https://road.example.in/").json()["roadServerUrl"] == "https://road.example.in" and client.get("/travel/map", headers=riya).json()["route"] is True and ask(client, riya).status_code == 200
        monkeypatch.setattr("app.safe_links.outbound_problem", lambda u, *a: "inside"); assert ask(client, riya).status_code == 503      # looked at again before each question
    finally: assert put("").json()["roadServer"] is False
    assert client.get("/travel/map", headers=riya).json()["route"] is False
