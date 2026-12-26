"""Metro, bus and flight for looking only: OFF by default, lines in order from loaded files, live times only from a feed staff typed, never a booking link."""
import json, time
import httpx, pytest
from app import models as M, travel as T, travel_lines as L
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_travel import KOCHI, on  # noqa: F401

P = lambda n, la, g="": {"name": n, "lat": la, "lng": 76.24, **({"gid": g} if g else {})}  # noqa: E731
SET = {"name": "Testpur", "credit": "© OpenStreetMap contributors (ODbL 1.0)", "date": "2026-12-14", "lines": [
    {"id": "1", "mode": "metro", "ref": "M1", "name": "Blue line", "company": "Testpur Metro", "colour": "#1E88E5", "gid": "R1", "stops": [P("North", 9.96, "S1"), P("Middle", 9.97, "S2"), P("South", 9.98, "S3")]},
    {"id": "2", "mode": "bus", "ref": "7", "name": "Stand to Beach", "stops": [P("Stand", 9.965), P("Beach", 9.99)]}]}

@pytest.fixture
def lines(client, admin, on):
    made = client.post("/admin/travel/lines", headers=admin, json=SET); assert made.status_code == 200; L._kept.clear(); yield
    gone = client.delete("/admin/travel/lines/testpur", headers=admin); assert gone.status_code == 200
    with SessionLocal() as db: assert not db.query(M.KV).filter(M.KV.ns == L.FEED).count()

def near(c, h, layer="travelMetro", lat=9.97): return c.get(f"/travel/lines?lat={lat}&lng=76.24&layer={layer}", headers=h)

# ---- a small writer of the feed's format, so the reader is tried on real bytes
def vi(n):
    out = b""
    while True:
        out += bytes([n & 127 | (128 if n > 127 else 0)]); n >>= 7
        if not n: return out
def f(k, v): return vi(k << 3) + vi(v) if isinstance(v, int) else vi(k << 3 | 2) + vi(len(v := v.encode() if isinstance(v, str) else v)) + v
def feed(at, *trips): return f(1, f(1, "2.0") + f(3, at)) + b"".join(f(2, f(1, str(i)) + f(3, f(1, f(1, "t") + f(5, r) + (f(4, 3) if gone else b"")) + b"".join(f(2, f(4, s) + (f(2, f(2, t)) if t else f(2, f(1, 60)))) for s, t in st))) for i, (r, gone, st) in enumerate(trips))

def test_off_by_default(client, riya):
    assert not any(BASE["features"][k] for k in ("travelLines", "travelLive", "travelBookLinks")) and near(client, riya).status_code == 403
    for m, u in (("get", "/admin/travel/lines"), ("delete", "/admin/travel/lines/x"), ("delete", "/admin/travel/lines/x/feed"), ("post", "/admin/travel/lines/x/feed/test")): assert getattr(client, m)(u, headers=riya).status_code == 403

def test_lines_in_order_and_no_live_times(client, riya, admin, lines, monkeypatch):
    monkeypatch.setattr(httpx, "stream", lambda *a, **k: pytest.fail("no outside service may be asked"))
    r = near(client, riya).json(); x = r["lines"][0]; assert len(r["lines"]) == 1 and (x["ref"], x["stops"], x["near"]["name"]) == ("M1", 3, "Middle") and r["live"] is False and "loopvib.com/licences" in r["credit"]
    assert [y["ref"] for y in near(client, riya, "travelBus").json()["lines"]] == ["7"] and near(client, riya, lat=12.9).json()["lines"] == []
    one = client.get("/travel/lines/testpur/1", headers=riya).json(); assert [p["name"] for p in one["stops"]] == ["North", "Middle", "South"] and one["live"] is False and one["says"] == L.NO_LIVE and not any(p["live"] for p in one["stops"])
    assert client.get("/travel/lines/testpur/1/times?stop=S2", headers=riya).json() == {"live": False, "times": [], "says": L.NO_LIVE}
    assert client.get("/travel/lines/testpur/9", headers=riya).status_code == 404
    monkeypatch.setitem(BASE["features"], "travelBus", False); from app.cache import cache; cache.clear()
    assert near(client, riya, "travelBus").status_code == 403 and client.get("/travel/lines/testpur/2", headers=riya).status_code == 403 and near(client, riya).status_code == 200      # each part has its own switch

def test_the_same_file_again_takes_its_place(client, admin, lines):
    r = client.post("/admin/travel/lines", headers=admin, json={**SET, "lines": SET["lines"][:1]}).json(); s = next(x for x in r["sets"] if x["id"] == "testpur"); assert s["count"] == {"metro": 1} and s["stops"] == 3
    assert client.post("/admin/travel/lines", headers=admin, json={**SET, "name": "TESTPUR!"}).status_code == 409 and client.post("/admin/travel/lines", headers=admin, json={**SET, "credit": ""}).status_code == 422
    assert client.post("/admin/travel/lines", headers=admin, json={**SET, "lines": [SET["lines"][0]] * 2}).status_code == 422

def test_live_times_only_from_the_feed(client, riya, admin, lines, monkeypatch):
    monkeypatch.setattr("app.safe_links.outbound_problem", lambda u, *a: None); seen = []; now = int(time.time()); body = [b""]; code = [200]
    class R:
        def __enter__(self): self.status_code = code[0]; return self
        def __exit__(self, *a): return False
        def iter_bytes(self): yield body[0]
    monkeypatch.setattr(httpx, "stream", lambda m, u, **k: (seen.append((u, k)), R())[1])
    put = lambda **v: client.put("/admin/travel/lines/testpur/feed", headers=admin, json={"url": "https://feed.example.in/rt", "key": "sample-feed-key", "modes": ["metro"], "credit": "Testpur Metro open data", "allowed": True, **v})  # noqa: E731
    ask = lambda: (L._kept.clear(), client.get("/travel/lines/testpur/1/times?stop=S2", headers=riya).json())[1]  # noqa: E731
    assert put(allowed=False).status_code == 422 and put(url="http://feed.example.in/rt").status_code == 422
    r = put(); assert r.status_code == 200 and "sample-feed-key" not in r.text and next(x for x in r.json()["sets"] if x["id"] == "testpur")["feed"]["keySet"] is True
    with SessionLocal() as db: assert "sample-feed-key" not in json.dumps(db.get(M.KV, (L.FEED, "testpur")).value)
    body[0] = feed(now, ("R1", False, [("S2", now + 300), ("S3", now + 500)]), ("R1", False, [("S2", None)]), ("R9", False, [("S2", now + 60)]), ("R1", True, [("S2", now + 120)]), ("R1", False, [("S2", now + 900)]))
    t = ask(); assert t["live"] is True and [round(x) in (4, 5, 14, 15) for x in t["times"]] == [True, True] and t["credit"] == "Testpur Metro open data"      # a delay alone, another line and a cancelled one are left out
    assert seen[0][1]["headers"] == {"x-api-key": "sample-feed-key"} and "params" not in seen[0][1] and seen[0][0] == "https://feed.example.in/rt"
    n = len(seen); client.get("/travel/lines/testpur/1/times?stop=S2", headers=riya); assert len(seen) == n      # asked once for everybody
    assert client.post("/admin/travel/lines/testpur/feed/test", headers=admin).json() == {"ok": True, "says": "The feed answers. 2 of our stops are named in it now"}
    for bad in (feed(now - 900, ("R1", False, [("S2", now + 300)])), b"<html>", body[0][:40], b""): body[0] = bad; assert ask() == {"live": False, "times": [], "says": L.NO_LIVE}
    body[0] = feed(now); code[0] = 500; assert ask()["live"] is False
    assert put(key=None, url="https://other.example.in/rt").status_code == 422 and put(key=None).status_code == 200      # a key never goes to another address by itself
    assert put(on=False).status_code == 200 and client.get("/travel/lines/testpur/1", headers=riya).json()["live"] is False
    put(); from app.cache import cache; monkeypatch.setitem(BASE["features"], "travelLive", False); cache.clear(); n = len(seen); assert ask()["live"] is False and len(seen) == n
    client.post("/admin/travel/lines", headers=admin, json={**SET, "lines": SET["lines"][1:]}); assert put().status_code == 409      # no stop numbers: nothing to match

def test_a_feed_inside_our_own_network_is_refused(client, admin, lines):
    r = client.put("/admin/travel/lines/testpur/feed", headers=admin, json={"url": "https://127.0.0.1/rt", "modes": ["metro"], "credit": "Testpur Metro", "allowed": True}); assert r.status_code == 422 and "inside" in r.text

BOOK = ("book", "ticket", "irctc", "pay", "http")
def test_no_booking_button_or_link_with_everything_else_on(client, riya, admin, lines, monkeypatch):
    """Owner, 16 Dec: people see metro, bus and flight, and there is nothing to book, pay or open."""
    from app.cache import cache
    stops = [{"id": f"nb{i}", "name": f"Testpur {k}", "kind": k, "lat": 9.967, "lng": 76.24, "site": "https://www.irctc.co.in"} for i, k in enumerate(T.TRANSIT)]
    assert client.post("/admin/travel/places", headers=admin, json={**KOCHI, "places": KOCHI["places"] + stops}).status_code == 200
    put = lambda by: client.put("/admin/travel/go", headers=admin, json={"by": by, "sites": [{"name": "Official", "url": "https://www.irctc.co.in"}]})  # noqa: E731
    for by in ("bus", "train", "flight"): assert put(by).status_code == 200
    go = "/travel/go?flat=9.967&flng=76.24&tlat=13.08&tlng=80.27"
    try:
        assert any(w["sites"] for w in client.get(go, headers=riya).json()["ways"]) and "irctc" in client.get("/travel/map/places?lat=9.967&lng=76.24&layer=travelFlights", headers=riya).text      # kept under its own switch
        monkeypatch.setitem(BASE["features"], "travelBookLinks", False); cache.clear()
        ways = {w["by"]: w for w in client.get(go, headers=riya).json()["ways"]}; assert all(ways[k]["sites"] == [] for k in ("bus", "train", "flight")) and ways["train"]["start"]["name"]
        texts = [client.get(f"/travel/map/places?lat=9.967&lng=76.24&layer={y}", headers=riya).text for y in ("travelMetro", "travelBus", "travelFlights")] + [near(client, riya).text, near(client, riya, "travelBus").text, client.get("/travel/lines/testpur/1", headers=riya).text, json.dumps([ways[k] for k in ("bus", "train", "flight")])]
        with SessionLocal() as db:
            from app.travel_search import find_places, lookup
            u = db.get(M.User, "usr_riya"); texts += [json.dumps(lookup(db, u, "Testpur", (9.967, 76.24), "glow")), json.dumps(find_places(db, u, "railway station near me", 9.967, 76.24), default=str)]      # search, and what RAJI answers from
        for t in texts: assert "Testpur" in t or "lines" in t or "stops" in t or "by" in t; assert not any(b in t.lower() for b in BOOK), t[:300]
    finally:
        with SessionLocal() as db:
            if r := db.get(M.KV, ("settings", "travelGo")): db.delete(r); db.commit()

def test_the_script_writes_what_the_loader_reads(tmp_path):
    import importlib.util, pathlib, zipfile
    sp = importlib.util.spec_from_file_location("transit_lines", pathlib.Path(__file__).parents[2] / "scripts" / "transit_lines.py"); X = importlib.util.module_from_spec(sp); sp.loader.exec_module(X)
    with zipfile.ZipFile(tmp_path / "g.zip", "w") as z:
        z.writestr("stops.txt", "stop_id,stop_name,stop_lat,stop_lon\nS1,North,9.96,76.24\nS2,South,9.97,76.24\nS9,Abroad,51,0\n"); z.writestr("routes.txt", "route_id,route_short_name,route_long_name,route_type,route_color\nR1,M1,Blue line,1,1e88e5\n")
        z.writestr("trips.txt", "route_id,service_id,trip_id\nR1,d,T1\n"); z.writestr("stop_times.txt", "trip_id,stop_sequence,stop_id,arrival_time,departure_time\nT1,2,S2,06:05:00,06:05:00\nT1,1,S1,06:00:00,06:00:00\n")
    assert X.from_gtfs(str(tmp_path / "g.zip"), str(tmp_path / "o"), "Testpur Metro", "Contains data of Testpur Metro", "2026-12-16")[0]["metro"] == 1
    s = L.SetIn(**json.loads((tmp_path / "o" / "testpur-metro.json").read_text())); assert [p.gid for p in s.lines[0].stops] == ["S1", "S2"] and s.lines[0].gid == "R1" and s.lines[0].colour == "#1E88E5"
    a = {"mode": "bus", "ref": "7", "name": "A to B", "stops": [{"name": "A"}, {"name": "B"}]}; b = {**a, "name": "B to A", "stops": [{"name": "B"}, {"name": "C"}, {"name": "A"}]}; assert X.one_way([a, b]) == [b] and len(X.tidy([{"name": "A"}, {"name": "a"}, {"name": "B"}])) == 2
