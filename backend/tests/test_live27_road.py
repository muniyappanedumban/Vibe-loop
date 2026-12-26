"""The live engines of the chat, the trip and the ride (live27/road.py): the small server parts they needed. Each one only while its switch is on."""
import pytest
from app import group_plan as G, lift as F, models as M, realtime as RT
from app.db import SessionLocal
from app.feature_registry import META
from tests.conftest import login
from app.config_resolver import BASE
from tests.test_lift import A, B, MID, lift, ok, people, trip      # noqa: F401

KEYS = {"nightOut", "touchSync", "chatPlan", "rji"}


@pytest.fixture(autouse=True)
def one_secret(monkeypatch):
    """The circles around a start, an end or a door are moved by the server's secret, which is another one in every run: with one secret the counts of the simulations below are the same every time."""
    from app import config
    monkeypatch.setattr(config, "AI_HASH_KEY", "the-road-tests")


@pytest.fixture()
def on(monkeypatch):
    from app import feature_center as FC, rji_ai
    keys, old, may = set(KEYS), RT.feature, FC.may
    monkeypatch.setattr(RT, "feature", lambda db, u, k, side=None: k in keys if k in KEYS else old(db, u, k))
    monkeypatch.setattr(FC, "may", lambda db, u, k, *a, **kw: k in keys if k in KEYS else may(db, u, k, *a, **kw))
    monkeypatch.setattr(rji_ai, "on_for", lambda db, u: True); return keys


def test_free_hours(client, on):
    who = {i: login(client, f"{i}@demo.vibeloop.app") for i in ("u1", "u2", "u3")}
    with SessionLocal() as db: c = M.Conv(id="cv_road", group=True, title="Six pm", members=["u1", "u2"], created_by="u1"); db.merge(c); db.commit()
    p = client.post("/conv/cv_road/plan", headers=who["u1"], json={"text": "@RAJI plan film on Saturday"}).json()["plan"]; assert p["free"] == []
    put = lambda i, **b: client.put("/conv/cv_road/plan/free", headers=who[i], json=b)
    assert put("u3", start=1080, end=1400).status_code == 404 and put("u1", start=1080, end=1090).status_code == 422 and put("u1", start=1080).status_code == 422 and put("u1", start=100, end=1400).status_code == 422
    put("u1", start=1080, end=1400); p = put("u2", start=1140, end=1500).json()["plan"]
    assert [(f["who"]["id"], f["start"], f["end"], f["me"]) for f in p["free"]] == [("u1", 1080, 1400, False), ("u2", 1140, 1500, True)] and p["v"] == 1 and len(p["yes"]) == 1      # nobody is asked again
    assert len(put("u2").json()["plan"]["free"]) == 1
    on.discard("nightOut"); assert put("u1", start=1080, end=1400).status_code == 404 and "free" not in client.get("/conv/cv_road/plan", headers=who["u1"]).json()["plan"]; on.add("nightOut")
    with SessionLocal() as db: G.forget(db, "u2"); G.forget(db, "u3"); db.commit()
    assert len(client.get("/conv/cv_road/plan", headers=who["u1"]).json()["plan"]["free"]) == 1
    p = client.put("/conv/cv_road/plan", headers=who["u1"], json={"v": 1, "when": "2027-01-09"}).json()["plan"]; assert p["free"] == []      # another day, other hours
    client.delete("/conv/cv_road/plan", headers=who["u1"])


def test_touch(client, on, monkeypatch):
    out = []; monkeypatch.setattr(RT.hub, "publish", lambda uids, e: out.append((uids, e)))
    with SessionLocal() as db:
        db.merge(M.Conv(id="cv_two", group=False, title="", members=["u1", "u2"], created_by="u1")); db.merge(M.Conv(id="cv_many", group=True, title="g", members=["u1", "u2", "u3"], created_by="u1")); db.commit()
    f = lambda uid="u1", **k: RT.handle(uid, {"type": "touch", "convId": "cv_two", "x": 0.5, "y": 0.25, "on": True, **k})
    assert f() is None and out == [(["u2"], {"type": "touch", "convId": "cv_two", "userId": "u1", "x": 0.5, "y": 0.25, "on": True})] and RT.ephemeral(out[0][1]); out.clear()
    for bad in ({"uid": "u3"}, {"convId": "cv_many"}, {"convId": "no"}, {"x": 2}, {"y": "a"}, {"x": True}, {"x": float("nan")}): assert f(**bad)["type"] == "error", bad
    with SessionLocal() as db: u = db.get(M.User, "u1"); was = dict(u.settings or {}); u.settings = {**was, "hush": {**(was.get("hush") or {}), "typingVisible": False}}; db.commit()
    assert f() is None and not out      # who hides typing hides this
    with SessionLocal() as db: db.get(M.User, "u1").settings = was; db.commit()
    on.discard("touchSync"); assert f()["type"] == "error" and not out


def test_ways_and_busy_hours(lift, on, monkeypatch):      # noqa: F811
    from app import lift_rides as LR; monkeypatch.setattr(F, "open_at", lambda db, part, s, d: True)
    for k in ("wayTogether", "fareWave"): KEYS.add(k); on.add(k)
    try:
        t = trip(lift, seats=3); find = lambda: ok(lift.c.post("/lift/search", headers=lift.u, json={"from": MID, "to": B, "service": "way", "laterAt": t["leaveAt"]}))["people"][0]
        assert "way" not in find()      # a straight way has only its two ends: nothing may be shown
        with SessionLocal() as db: r = db.get(F.T, t["id"]); (y, x), (y2, x2) = r.line[0], r.line[-1]; r.line = [[y + (y2 - y) * i / 60, x + (x2 - x) * i / 60] for i in range(61)]; far = F.metres(y, x, y2, x2); db.commit()
        w = find().get("way")
        assert far > 14_000 and 1 < len(w["line"]) <= 24 and 0 <= w["a"] < w["b"] <= len(w["line"]) - 1 and all(F.metres(*p, *e) >= 2000 for p in w["line"] for e in ((y, x), (y2, x2)))
        from app import feature_center as FC
        now = FC.may; monkeypatch.setattr(FC, "may", lambda db, u, k, *a, **kw: False if k == "wayTogether" and u.id == lift.did else now(db, u, k, *a, **kw)); assert "way" not in find(); monkeypatch.setattr(FC, "may", now)      # the driver has it off: nobody sees their way
        on.discard("wayTogether"); assert "way" not in find()
        monkeypatch.setattr(LR, "busy_pct", lambda db, now=None: 20 if ((now or M.now_ms()) - M.now_ms()) < 90 * 60_000 else 0); monkeypatch.setitem(BASE["features"], "liftSurge", True)
        look = lambda: ok(lift.c.get("/lift/busy", headers=lift.u, params={"lat": A["lat"], "lng": A["lng"]}))
        r = look(); assert r["pct"] == 20 and r["next"] == [20, 20] + [0] * 11
        on.discard("fareWave"); assert look() == {"pct": 20}
    finally: KEYS.difference_update({"wayTogether", "fareWave"})


def _drive(home, away, driver="d1", n=119):
    import types
    line = [[home[0] + (away[0] - home[0]) * i / n, home[1] + (away[1] - home[1]) * i / n] for i in range(n + 1)]; return types.SimpleNamespace(driver_id=driver, line=line)
def _ask(a, b): return F.SearchIn(**{"from": {"lat": a[0], "lng": a[1]}, "to": {"lat": b[0], "lng": b[1]}})


def test_a_drivers_home_is_not_in_the_way():
    """Somebody who asks many times, for every drive of one driver, and looks for the start."""
    import math, random, statistics
    R = random.Random(27); off = []
    for k in range(40):
        home = (R.uniform(9, 27), R.uniform(74, 85)); ways = []
        for q in range(6):      # six drives from one home, in all directions; the last ones come back to it
            turn = R.random() * math.tau; away = (home[0] + .4 * math.sin(turn), home[1] + .4 * math.cos(turn)); t = _drive(home, away, f"d{k}"); t.line = t.line if q < 4 else t.line[::-1]
            w = F._rough_way(t, _ask(t.line[20], t.line[-20]))["way"]; assert all(F.metres(*p, *e) >= 2000 for p in w["line"] for e in (t.line[0], t.line[-1])); ways.append(w["line"] if q < 4 else w["line"][::-1])
        # the best guess: the place from which the first shown points are all equally far
        first = [w[0] for w in ways]; c = min(((home[0] + i * .002, home[1] + j * .002) for i in range(-20, 21) for j in range(-20, 21)), key=lambda c: statistics.pvariance([F.metres(*c, *p) for p in first])); off.append(F.metres(*c, *home))
    assert statistics.median(off) > 500 and sum(o < 100 for o in off) <= 4, sorted(off)


def test_asking_again_says_nothing_more():
    """a and b come from the shown line alone: another hidden door in the same square kilometre gives the same answers to every question."""
    import random
    R = random.Random(3); home, other, away = (12.1212, 78.1561), (12.1178, 78.1634), (12.6, 78.5); one = _drive(home, away); two = _drive(home, away); two.line = [list(other)] + two.line[1:]      # only the door is another one
    for _ in range(300):
        q = _ask((R.uniform(12.0, 12.6), R.uniform(78.0, 78.5)), (R.uniform(12.0, 12.6), R.uniform(78.0, 78.5))); assert F._rough_way(one, q) == F._rough_way(two, q)
    q = _ask(home, away); w = F._rough_way(one, q)["way"]; assert w["a"] == 0 and w["b"] == len(w["line"]) - 1      # a pick up in the hidden part is put at the first shown point


def _road(home, away, n=119):
    """A way with bends, as the road server gives it."""
    import math
    return [[home[0] + (away[0] - home[0]) * i / n + .01 * math.sin(i / 9) * (i / n), home[1] + (away[1] - home[1]) * i / n + .012 * math.sin(i / 13) * (i / n)] for i in range(n + 1)]
def _put(tid, line):
    with SessionLocal() as db: t = db.get(F.T, tid); la, ln = [q[0] for q in line], [q[1] for q in line]; t.line, t.lat0, t.lat1, t.lng0, t.lng1, t.km = line, min(la), max(la), min(ln), max(ln), max(1, round(sum(F.metres(*p, *q) for p, q in zip(line, line[1:])) * 1.3 / 1000)); db.commit()


def test_a_drivers_home_is_not_found_by_searching(lift):      # noqa: F811
    """Somebody who searches again and again and uses everything that comes back: listed or not, the km and the price."""
    import math, random, statistics
    from app import lift as Li
    t = trip(lift, seats=3); R = random.Random(9); place = ("TN", "TN:salem"); off, byprice = [], []
    with SessionLocal() as db: u = db.get(M.User, lift.uid); at = t["leaveAt"]; db.expunge(u)
    def look(db, a, b):
        rows = [x for x in Li.on_the_way(db, u, F.Pt(lat=a[0], lng=a[1]), F.Pt(lat=b[0], lng=b[1]), "way", 1, at, False, place) if x[0].id == t["id"]]; return rows[0][2] if rows else None
    for k in range(10):
        home = (R.uniform(10, 13), R.uniform(76.5, 79)); turn = R.random() * math.tau; away = (home[0] + .4 * math.sin(turn), home[1] + .4 * math.cos(turn)); _put(t["id"], _road(home, away) if k % 2 else [list(home), list(away)])
        with SessionLocal() as db:
            assert look(db, home, away); edge, jump = [], []
            for q in range(24):      # the edge of what is found, on every side away from the way
                w = turn + math.pi / 2 + math.pi * (q + .5) / 24; step = lambda m: (home[0] + m * math.sin(w) / 110_540, home[1] + m * math.cos(w) / (111_320 * math.cos(math.radians(home[0]))))
                lo, hi = 0, 12_000
                for _ in range(8): mid = (lo + hi) / 2; lo, hi = (mid, hi) if look(db, step(mid), away) else (lo, mid)
                edge.append(step(lo))
            km = [look(db, (home[0] + (away[0] - home[0]) * i / 400, home[1] + (away[1] - home[1]) * i / 400), away) for i in range(0, 200)]; jump = [i for i in range(1, 200) if km[i] != km[i - 1]]
        assert all(x is None or x % 5 == 0 for x in km)
        assert km[0] == km[4] == km[8] and jump, km[:40]      # the first two kilometres are all one price
        grid = [(home[0] + i * .001, home[1] + j * .001) for i in range(-45, 46, 3) for j in range(-45, 46, 3)]; c = min(grid, key=lambda c: statistics.pvariance([F.metres(*c, *e) for e in edge])); off.append(F.metres(*c, *home))
    assert statistics.median(off) > 500 and sum(o < 150 for o in off) <= 1, sorted(off)


def test_searching_says_the_same_for_every_door(lift):      # noqa: F811
    """Two doors in one square kilometre, everything else alike: found or not, km, price and minutes are the same for every question."""
    import random
    t = trip(lift, seats=3); R = random.Random(5); home, other, away = (12.1212, 78.1561), (12.1178, 78.1634), (12.4, 78.4)
    for straight in (True, False):
        line = [list(home), list(away)] if straight else _road(home, away); qs = [((R.uniform(12.05, 12.45), R.uniform(78.08, 78.45)), (R.uniform(12.05, 12.45), R.uniform(78.08, 78.45))) for _ in range(150)] + [((R.uniform(12.08, 12.16), R.uniform(78.11, 78.2)), away) for _ in range(150)]; said = []
        for door in (home, other):
            _put(t["id"], [list(door), *line[1:]])
            with SessionLocal() as db:
                u = db.get(M.User, lift.uid); r = db.get(F.T, t["id"]); p = {"state": "TN", "district": "TN:salem"}
                said.append([[(x[2], F._after(r, F.Pt(lat=a[0], lng=a[1]), F.Pt(lat=b[0], lng=b[1]), p, db)) for x in F.on_the_way(db, u, F.Pt(lat=a[0], lng=a[1]), F.Pt(lat=b[0], lng=b[1]), "way", 1, t["leaveAt"], False, ("TN", "TN:salem"))] for a, b in qs])
        assert said[0] == said[1] and 30 < sum(bool(x) for x in said[0]) < 300      # both answers happen often enough to say something


def test_who_finds_the_drive(lift):      # noqa: F811
    """In the middle of the way it is found as before, near the ends a little further out; the wrong way round, and the first steps alone, not."""
    import random
    R = random.Random(1); x = lift; x.m.fee = {"amount": 0, "gst": 0}; home, away = (12.0, 78.0), (12.4, 78.3); t = trip(x, seats=3, **{"from": {"lat": home[0], "lng": home[1], "name": "12/4 Lake Road, Fairlands, Salem 636016"}, "to": {"lat": away[0], "lng": away[1], "name": "Erode"}}); line = _road(home, away); _put(t["id"], line)
    find = lambda a, b: next((p for p in ok(x.c.post("/lift/search", headers=x.u, json={"from": {"lat": a[0], "lng": a[1]}, "to": {"lat": b[0], "lng": b[1]}, "service": "way", "laterAt": t["leaveAt"]}))["people"]), None)
    for _ in range(12):
        i, j = sorted(R.sample(range(15, 105), 2)); by = lambda q: (q[0] + R.uniform(-.004, .004), q[1] + R.uniform(-.004, .004))
        if j - i > 5: p = find(by(line[i]), by(line[j])); assert p and abs(p["km"] - F.metres(*line[i], *line[j]) * 1.25 / 1000) <= 8, (i, j, p)
    whole = find(home, away); assert whole["from"] == "Salem" and whole["to"] == "Erode" and whole["km"] % 5 == 0 and find((home[0] - .012, home[1]), away)["price"] == whole["price"]
    assert find(away, home) is None and find(line[80], line[30]) is None and find(home, (12.01, 78.0)) is None and find((12.0, 78.3), away) is None and find(line[2], line[110])["km"] >= find(line[60], line[110])["km"]
    a, b = {"lat": line[50][0], "lng": line[50][1], "name": "Gate", "text": "Blue door"}, {"lat": line[90][0], "lng": line[90][1], "name": "Market", "text": ""}; from tests.test_lift import pick, see, want, yes
    seen = find(line[50], line[90]); o = want(x, service="way", tripId=t["id"], **{"from": a, "to": b}); assert o["km"] == seen["km"]; yes(x, o); pick(x, o); d = see(x, o, x.d); assert d["from"]["lat"] == a["lat"] and d["from"]["lng"] == a["lng"] and d["from"]["text"] == "Blue door"      # after both said yes: the exact place, as always
    assert see(x, o)["driver"]["vehicle"]["plate"] and ok(x.c.get("/lift/trips", headers=x.d))["items"][0]["from"]["name"].startswith("12/4")      # their own words stay theirs


def test_a_short_drive_is_still_found(lift):      # noqa: F811
    t = trip(lift, **{"to": {"lat": 12.03, "lng": 78.03, "name": "Near"}}); find = lambda a, b: [p["km"] for p in ok(lift.c.post("/lift/search", headers=lift.u, json={"from": a, "to": b, "service": "way", "laterAt": t["leaveAt"]}))["people"]]
    assert find(A, {"lat": 12.03, "lng": 78.03}) in ([5], [10]) and find({"lat": 12.03, "lng": 78.03}, A) == []


def test_strangers_see_the_area_not_the_building(lift):      # noqa: F811
    from sqlalchemy import delete
    from app.geo_india import GeoDistrict, GeoPin
    x = lift; t = trip(x, seats=3, **{"from": {**A, "name": "Sri Lakshmi Apartments"}, "to": {**B, "name": "Green Villa, Lake Road, Erode, Tamil Nadu, India"}})
    see = lambda: (lambda p: (p["from"], p["to"]))(ok(x.c.post("/lift/search", headers=x.u, json={"from": A, "to": B, "service": "way", "laterAt": t["leaveAt"]}))["people"][0])
    assert see()[1] == "Erode"      # nothing is known there: the last part that is a place
    try:
        with SessionLocal() as db: db.merge(GeoDistrict(id="TN:roadtest", state_code="TN", name="Roadtest")); db.flush(); db.add_all([GeoPin(pin=f"99990{i}", state_code="TN", district_id="TN:roadtest", office=o, lat=la, lng=78.01) for i, (o, la) in enumerate((("Hasthampatti S.O", 12.01), ("Far Office S.O", 12.06), ("Solar B.O", 12.19)))]); db.commit()
        assert see() == ("Hasthampatti, Roadtest", "Solar, Roadtest"); mine = ok(x.c.get("/lift/trips", headers=x.d))["items"][0]; assert mine["from"]["name"] == "Sri Lakshmi Apartments"
        with SessionLocal() as db: db.execute(delete(GeoPin).where(GeoPin.pin.like("99990%"))); db.get(F.T, t["id"]).district = "TN:roadtest"; db.commit()
        assert see() == ("Roadtest", "Erode")      # no post office with a place: the district of the start
    finally:
        with SessionLocal() as db: db.execute(delete(GeoPin).where(GeoPin.pin.like("99990%"))); db.execute(delete(GeoDistrict).where(GeoDistrict.id == "TN:roadtest")); db.commit()
    assert [F._place_name(n) for n in ("Salem", "12 Lake Road, 636016", "Flat 3, Fairlands, Salem 636016", "Blue House, Goa", "9")] == ["Salem", "A place on the map", "Salem", "Goa", "A place on the map"]


@pytest.fixture()
def jobs(lift, monkeypatch):      # noqa: F811
    """A driver's own trip that takes parcels, and one shop delivery: say(store, door, line) is what the driver is shown."""
    from sqlalchemy import delete
    from app import next_shop as NS
    from app.models_shop_drivers import ShopJob
    monkeypatch.setattr(NS.B, "on", lambda *a, **k: True); monkeypatch.setattr(NS, "SA_open", lambda db, t: True); t = trip(lift, seats=3)
    with SessionLocal() as db: db.execute(delete(ShopJob)); db.get(F.T, t["id"]).parcels = True; j = ShopJob(order_ref="road_1", work="stores", from_name="Selvi Foods", from_addr="1 Bazaar", to_area="Salem 636007", buyer_id=lift.uid, from_lat=12.0, from_lng=78.0, to_lat=12.1, to_lng=78.0); db.add(j); db.commit(); jid = j.id
    def say(db, store, door, line):
        j, r = db.get(ShopJob, jid), db.get(F.T, t["id"]); (j.from_lat, j.from_lng), (j.to_lat, j.to_lng) = store, door; la, ln = [q[0] for q in line], [q[1] for q in line]; r.line, r.lat0, r.lat1, r.lng0, r.lng1 = [list(q) for q in line], min(la), max(la), min(ln), max(ln); db.flush()
        return NS.trip_jobs(t["id"], db.get(M.User, lift.did), db)["items"]
    yield say
    with SessionLocal() as db: db.execute(delete(ShopJob)); db.commit()


def test_a_customers_door_is_not_found_by_laying_trips(jobs):
    """A driver lays one straight trip after another past the same store and looks when the delivery comes and goes. The same search against the exact door (as it was) finds it: that shows the search is a good one."""
    import math, random, statistics
    R = random.Random(12); near = 1000; plain, now = [], []
    def hunt(seen, store, wide):
        """Where the line stops showing it, for many directions: each edge says how far the place lies to that side."""
        rows = []; east = 111_320 * math.cos(math.radians(store[0]))
        for q in range(16):
            w = math.tau * q / 16; n = (math.cos(w), math.sin(w)); put = lambda side, on: (store[0] + (n[0] * side - n[1] * on) / 110_540, store[1] + (n[1] * side + n[0] * on) / east)
            def look(side): a, b = put(side, -20_000), put(side, 20_000); return seen([a, b]) or seen([b, a])
            lo, hi = -900.0, 900.0
            if look(lo) or not look(hi): continue
            for _ in range(8): mid = (lo + hi) / 2; lo, hi = (lo, mid) if look(mid) else (mid, hi)
            rows.append((*n, hi + wide))
        if len(rows) < 2: return None
        aa, ab, bb, ac, bc = (sum(f(r) for r in rows) for f in (lambda r: r[0] ** 2, lambda r: r[0] * r[1], lambda r: r[1] ** 2, lambda r: r[0] * r[2], lambda r: r[1] * r[2])); det = aa * bb - ab * ab
        return (store[0] + (ac * bb - bc * ab) / det / 110_540, store[1] + (bc * aa - ac * ab) / det / east) if abs(det) > 1e-6 else None
    def old(store, door, line): a, z = F.along(line, *store, near), F.along(line, *door, near); return a is not None and z is not None and a <= z
    for _ in range(8):
        store = (R.uniform(10, 13), R.uniform(76.5, 79)); w = R.random() * math.tau; door = (store[0] + 3000 * math.sin(w) / 110_540, store[1] + 3000 * math.cos(w) / (111_320 * math.cos(math.radians(store[0]))))
        plain.append(F.metres(*hunt(lambda line: old(store, door, line), store, near), *door))
        with SessionLocal() as db: got = hunt(lambda line: bool(jobs(db, store, door, line)), store, near + 2000); db.rollback()
        now.append(F.metres(*got, *door) if got else 9999)
    assert statistics.median(plain) < 60, plain
    assert statistics.median(now) > 400 and sum(o < 150 for o in now) <= 1, now


def test_who_is_only_asked_reads_the_area(lift):      # noqa: F811
    from tests.test_lift import pick, see, want, yes
    x = lift; x.m.fee = {"amount": 500, "gst": 76}; a, b = {**A, "name": "Sri Lakshmi Apartments, Fairlands, Salem", "text": "Blue door"}, {**B, "name": "Green Villa, Erode"}; o = want(x, **{"from": a, "to": b})
    w = next(q for q in ok(x.c.get("/lift/work", headers=x.d))["asked"] if q["id"] == o["id"]); assert (w["from"], w["to"]) == ("Salem", "Erode")
    with SessionLocal() as db: n = [q.body for q in db.query(M.Notice).filter(M.Notice.user_id == x.did) if (q.params or {}).get("id") == o["id"]]; assert n and not any("Lakshmi" in q or "Villa" in q for q in n)
    yes(x, o); assert pick(x, o)["state"] == "paying"; d = see(x, o, x.d); assert d["from"]["name"] == "Salem" and "Lakshmi" not in str(d) and "Villa" not in str(d); assert see(x, o)["from"]["name"] == a["name"]
    from tests.test_lift import pay
    pay(o); d = see(x, o, x.d); assert (d["from"]["name"], d["to"]["name"], d["from"]["text"]) == (a["name"], b["name"], "Blue door")


def test_a_block_hides_the_delivery(lift, jobs):      # noqa: F811
    line = _road((12.0, 78.0), (12.4, 78.3))
    for who, whom in ((lift.uid, lift.did), (lift.did, lift.uid)):
        with SessionLocal() as db:
            assert len(jobs(db, line[20], line[60], line)) == 1; db.add(M.Edge(user_id=who, target=whom, kind="block")); db.flush(); assert jobs(db, line[20], line[60], line) == []; db.rollback()


def test_deliveries_on_the_way_are_still_shown(jobs):
    import random
    R = random.Random(8); line = _road((12.0, 78.0), (12.4, 78.3))
    with SessionLocal() as db:
        for _ in range(60):      # everything that was shown before is still shown
            i, j = sorted(R.sample(range(5, 115), 2)); by = lambda q: (q[0] + R.uniform(-.006, .006), q[1] + R.uniform(-.006, .006)); one = jobs(db, by(line[i]), by(line[j]), line)
            assert len(one) == 1 and set(one[0]) == {"id", "from", "to", "packets", "pay"} and one[0]["to"] == "Salem 636007"
        assert jobs(db, line[80], line[20], line) == [] and jobs(db, line[20], (line[60][0] + .08, line[60][1] - .08), line) == [] and jobs(db, (line[20][0] + .03, line[20][1] - .03), line[60], line) == []      # behind, far beside, a store that isn't on the way
        for _ in range(40):      # two doors in one square kilometre look the same from every trip
            a, b = (R.uniform(11.98, 12.05), R.uniform(77.98, 78.05)), (R.uniform(12.1, 12.2), R.uniform(78.05, 78.2)); assert bool(jobs(db, a, (12.1212, 78.1261), [a, b])) == bool(jobs(db, a, (12.1178, 78.1334), [a, b]))
        db.rollback()


def test_all_off(): assert all(META[k]["default"] is False if "default" in META[k] else True for k in ("chatCinema", "nightOut", "touchSync", "wayTogether", "fareWave", "findEachOther", "riderHud"))
