"""A Drop whose place was taken away keeps no position, and one from before that hands none out."""
import types
import pytest
from app import models as M
from app.db import SessionLocal
from tests.conftest import login


def test_unit_position():
    from app.serial import position
    me, other = types.SimpleNamespace(id="a"), types.SimpleNamespace(id="b"); p = lambda place: types.SimpleNamespace(place=place, author_id="a", lat=12.93456, lng=77.62789)
    for place in (None, "", "   "): assert position(p(place), other) == position(p(place), None) == {"lat": None, "lng": None} and position(p(place), me) == {"lat": 12.93456, "lng": 77.62789}
    assert position(p("Koramangala"), me) == {"lat": 12.93456, "lng": 77.62789} and position(p("Koramangala"), other) == position(p("Koramangala"), None) == {"lat": 12.93, "lng": 77.63}
    half = types.SimpleNamespace(place="x", author_id="a", lat=12.93456, lng=None); assert position(half, other) == {"lat": None, "lng": None}


@pytest.fixture()
def nearby_on(client, admin):
    """Nearby is a section that is OFF by default and closed on the server too (c530c2aa): these cases switch it on, as an admin would."""
    assert client.put("/admin/config/base", headers=admin, json={"features": {"nearby": True, "places": True}}).status_code == 200


def at(p): return p["place"], p["lat"], p["lng"]
def get(client, h, i): r = client.get(f"/posts/{i}", headers=h).json(); return r.get("post") or r
@pytest.fixture()
def mk(client, riya): return lambda **k: client.post("/posts", headers=riya, json={"kind": "thought", "text": "at a place", "place": "Koramangala", "lat": 12.93, "lng": 77.62, **k}).json()["id"]

def test_edit(client, riya, mk):
    keep = mk(); client.patch(f"/posts/{keep}", headers=riya, json={"text": "other words", "place": " Koramangala "}); assert at(get(client, riya, keep)) == ("Koramangala", 12.93, 77.62)
    words = mk(); client.patch(f"/posts/{words}", headers=riya, json={"text": "only words"}); assert at(get(client, riya, words))[1:] == (12.93, 77.62)
    for new in (None, "", "Jayanagar"):
        i = mk(); r = client.patch(f"/posts/{i}", headers=riya, json={"place": new}); assert r.status_code == 200 and at(r.json()) == (new or None, None, None)
        with SessionLocal() as s: p = s.get(M.Post, i); assert (p.lat, p.lng) == (None, None)      # gone, not only hidden

def test_old_row_everywhere(client, riya, mk, nearby_on):
    """Written before: place taken away, position still stored. Single, feed, profile, search and Nearby, for somebody else and for the author."""
    i = mk(text="oldpositionrow")
    with SessionLocal() as s: s.get(M.Post, i).place = None; u = s.get(M.Post, i).author_id; mail = next(x.email for x in s.query(M.User).filter(M.User.id != u, M.User.suspended == False, M.User.email != None) if x.role == "fan"); s.commit()  # noqa: E711,E712
    other = login(client, mail); assert at(get(client, other, i)) == (None, None, None) and at(get(client, riya, i))[1:] == (12.93, 77.62)
    for path in ("/search?q=oldpositionrow", f"/users/{u}/posts", "/bootstrap"):
        def walk(x):
            if isinstance(x, dict):
                if x.get("id") == i and "lat" in x: assert (x["lat"], x["lng"]) == (None, None), path
                for v in x.values(): walk(v)
            elif isinstance(x, list): [walk(v) for v in x]
        walk(client.get(path, headers=other).json())
    for h in (other, riya): assert i not in [x["id"] for x in client.get("/places/nearby?lat=12.93&lng=77.62&radiusKm=5", headers=h).json()["items"]]

def test_collab_is_the_same_row(client, riya, mk):
    """A collab has no copy of the Drop: the partner reads the same row, so the place taken away is gone for them too."""
    with SessionLocal() as s: c = s.query(M.User).filter(M.User.role == "creator", M.User.id != "usr_riya", M.User.suspended == False).order_by(M.User.id).first(); h = c.handle  # noqa: E712
    i = mk(collab=h)
    with SessionLocal() as s: assert s.query(M.Post).filter(M.Post.text == "at a place", M.Post.id == i).count() == 1
    client.patch(f"/posts/{i}", headers=riya, json={"place": None})
    with SessionLocal() as s: p = s.get(M.Post, i); assert (p.place, p.lat, p.lng) == (None, None, None)


def test_the_server_rounds_for_everybody_else(client, riya, mk):
    i = mk(lat=12.93456, lng=77.62789)
    with SessionLocal() as s: p = s.get(M.Post, i); assert (p.lat, p.lng) == (12.93456, 77.62789); mail = next(x.email for x in s.query(M.User).filter(M.User.id != p.author_id, M.User.suspended == False, M.User.email != None) if x.role == "fan")  # noqa: E711,E712
    assert at(get(client, login(client, mail), i)) == ("Koramangala", 12.93, 77.63) and at(get(client, riya, i))[1:] == (12.93456, 77.62789)

@pytest.mark.parametrize("k", [{"place": None}, {"place": "  "}, {"lat": None}, {"lng": None}])
def test_nothing_is_stored_without_a_place_or_by_half(mk, k):
    i = mk(**k)
    with SessionLocal() as s: p = s.get(M.Post, i); assert (p.lat, p.lng) == (None, None)

def test_nearby_tells_no_more_than_the_area(client, riya, mk, nearby_on):
    """Two Drops in one area are found by exactly the same askings, at every radius; a part of a kilometre asks nothing new."""
    a, b = mk(lat=12.9251, lng=77.6151), mk(lat=12.9349, lng=77.6249)      # both 12.93, 77.62; about 1.5 km apart
    ids = lambda r, la, ln: {x["id"]: x["distanceKm"] for x in client.get(f"/places/nearby?lat={la}&lng={ln}&radiusKm={r}", headers=riya).json()["items"] if x["id"] in (a, b)}
    for la, ln in ((12.93, 77.62), (12.9, 77.6), (12.97, 77.65)):
        for r in (1, 1.37, 2, 3, 4.9, 5, 6, 10, 25):
            got = ids(r, la, ln); assert len(got) in (0, 2) and len(set(got.values())) <= 1, (la, ln, r, got)
        assert ids(1.37, la, ln) == ids(1, la, ln) == ids(1.999, la, ln) and ids(9.99, la, ln) == ids(5, la, ln)

def test_nearby_answers_only_whole_radii(client, riya, admin, nearby_on):
    r = lambda x: client.get(f"/places/nearby?lat=12.93&lng=77.62&radiusKm={x}", headers=riya).json()["radiusKm"]
    assert [r(x) for x in (1, 1.9, 2, 2.99, 3, 4.99, 5, 9, 10, 24, 25)] == [1, 1, 1, 1, 3, 3, 5, 5, 10, 10, 25]
    cap = lambda v: client.put("/admin/config/base", headers=admin, json={"features": {"nearby": True, "places": True}, "limits": {"nearbyMaxKm": v}})   # the base is written whole: the switches stay on
    assert cap(7).status_code == 200
    try: assert [r(x) for x in (2, 3, 10, 25)] == [1, 3, 5, 5]
    finally: assert cap(25).status_code == 200

def test_the_edge_of_the_square_is_the_edge_of_areas(client, riya, mk, nearby_on):
    """A Drop anywhere in an area is found, or not, as any other in it: also at the edge of what the database is asked for."""
    for dla, dln in ((.05, 0), (-.05, 0), (0, .05), (0, -.05), (.04, .02)):
        base = (12.93 + dla, 77.62 + dln); got = []
        pair = [mk(lat=round(base[0] + e, 5), lng=round(base[1] + e, 5)) for e in (-.0049, .0049)]
        for r in (1, 3, 5, 10): items = [x["id"] for x in client.get(f"/places/nearby?lat=12.93&lng=77.62&radiusKm={r}", headers=riya).json()["items"]]; got.append([i in items for i in pair])
        assert all(a == b for a, b in got), (dla, dln, got)


def test_unit_the_app_offers_what_the_server_answers():
    import pathlib, re
    from app.routes_places import RADII
    f = pathlib.Path(__file__).parents[2] / "mobile/src/screens/Nearby.tsx"
    assert [int(x) for x in re.search(r"const RADII = \[([^\]]*)\]", f.read_text())[1].split(",")] == list(RADII)
