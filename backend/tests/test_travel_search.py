"""VibeMap places by name, places for you, a place in plain words (owner 15 Dec 2026): all OFF; nothing invented, nothing of a person used before their yes."""
import importlib.util, pathlib, sys
import pytest
from app import models as M, travel as T, travel_search as S
from app.cache import cache
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.test_travel import KOCHI, on  # noqa: F401
KEYS = ("travelStreets", "travelForYou", "travelAsk", "travelEverywhere"); AT = "lat=11.017&lng=76.967"
P = lambda i, n, k, la, lo, part="", hours="": {"id": i, "name": n, "kind": k, "lat": la, "lng": lo, "hours": hours, "more": {"part": part}}
CBE = {"area": "Testbatore", "places": [P("s1", "Cross Cut Road", "street", 11.0170, 76.9670, "Gandhipuram"), P("s2", "DB Road", "street", 11.0100, 76.9500, "RS Puram"), P("s3", "Cross Cut Textiles", "mall", 11.0175, 76.9675, "Gandhipuram"),
       P("l1", "Test Library", "library", 11.0105, 76.9505, "RS Puram", "24/7"), P("l2", "Old Library", "library", 11.0110, 76.9510, "RS Puram"), P("b9", "Dark Bar", "bar", 11.0171, 76.9671), P("f1", "Dosa Corner", "restaurant", 11.0172, 76.9672, "Gandhipuram")]}
FAR = {"area": "Testrode", "places": [P("s4", "Cross Cut Road", "street", 11.3410, 77.7170)]}

@pytest.fixture
def map_(client, admin, on):  # noqa: F811
    for f in (CBE, FAR): assert client.post("/admin/travel/places", headers=admin, json=f).status_code == 200
    with SessionLocal() as db: db.query(M.Post).count()
    yield
    for a in ("Testbatore", "Testrode"): client.delete(f"/admin/travel/places?area={a}", headers=admin)

def _sw(client, admin, key, v): assert client.put("/admin/travel/switch", headers=admin, json={"key": key, "on": v}).status_code == 200; cache.clear()

def test_off_by_default(client, riya):
    from app import feature_registry as FR
    from app.feature_center import switch_lines
    for k in KEYS: assert BASE["features"][k] is False and k in FR.META and switch_lines()[k]["line"] and k in T.PARTS
    for url in ("/travel/search?q=cross", "/travel/foryou", "/travel/ask?q=food near me"): assert client.get(url, headers=riya).status_code == 403 and client.get(url).status_code == 401

def test_streets_by_name_with_their_town_nearest_first(client, riya, admin, map_):
    f = client.get(f"/travel/search?q=cross cut&{AT}", headers=riya).json()["found"]
    assert [(x["name"], x["where"]) for x in f] == [("Cross Cut Road", "Gandhipuram, Testbatore"), ("Cross Cut Textiles", "Gandhipuram, Testbatore"), ("Cross Cut Road", "Testrode")] and f[0]["what"] == "Street" and f[0]["km"] < 1 < f[2]["km"]
    assert [x["where"] for x in client.get("/travel/search?q=Cross Cut Road, Testrode", headers=riya).json()["found"]] == ["Testrode"]      # a name and its town
    assert [x["id"] for x in client.get("/travel/search?q=cross cut road gandhi", headers=riya).json()["found"]] == ["s1"]
    assert client.get("/travel/search?q=%25%25", headers=riya).json()["found"] == []
    _sw(client, admin, "travelNight", False); assert client.get("/travel/search?q=dark bar", headers=riya).json()["found"] == []      # a closed group stays closed here too
    _sw(client, admin, "travelStreets", False); assert client.get("/travel/search?q=cross", headers=riya).status_code == 403
    with SessionLocal() as db: assert "Cross Cut Road" not in {x["name"] for x in T.search(db, db.get(M.User, "usr_riya"), "cross cut")}

def test_streets_are_not_counted_as_places(client, riya, admin, map_): assert not any(c["area"] == "Testrode" for c in client.get("/travel/map", headers=riya).json()["cities"])

def test_for_you_asks_first_then_says_why_then_clears(client, riya, admin, map_):
    with SessionLocal() as db:
        p = M.Post(author_id="u4", kind="photo", text="x", interest="Books", audience="public"); db.add(p); db.flush(); pid = p.id; db.add(M.Edge(user_id="usr_riya", kind="save", target=pid)); db.commit()
    g = lambda: client.get(f"/travel/foryou?{AT}", headers=riya).json()
    try:
        a = g(); assert a["ask"] and not a["on"] and {x["why"] for x in a["places"]} == {"Near this area"}      # nothing of theirs before the yes
        client.post("/travel/foryou/looked", headers=riya, json={"id": "s1"}); assert g()["recent"] == []
        assert client.put("/travel/foryou", headers=riya, json={"on": True}).json()["on"]
        b = g(); row = next(x for x in b["places"] if x["id"] == "l1"); assert not b["ask"] and row["why"] == "Because you saved a post about Books"
        client.post("/travel/foryou/looked", headers=riya, json={"id": "s1"}); assert [x["name"] for x in g()["recent"]] == ["Cross Cut Road"]
        client.put("/travel/me", headers=riya, json={"side": "glow", "key": "travelFood", "on": False}); assert g()["on"]      # the other switches don't wipe the answer
        client.put("/travel/me", headers=riya, json={"side": "glow", "key": "travelFood", "on": True})
        client.delete("/travel/foryou", headers=riya); c = g(); assert c["recent"] == [] and not any("Books" in x["why"] for x in c["places"])
        client.put("/travel/foryou", headers=riya, json={"on": False}); assert {x["why"] for x in g()["places"]} <= {"Near this area"}
        _sw(client, admin, "travelForYou", False); gone = client.delete("/travel/foryou", headers=riya); assert client.get("/travel/foryou", headers=riya).status_code == 403 and gone.status_code == 200
    finally:
        with SessionLocal() as db:
            db.query(M.Edge).filter(M.Edge.target == pid).delete(); db.query(M.Post).filter(M.Post.id == pid).delete(); u = db.get(M.User, "usr_riya"); u.settings = {k: v for k, v in (u.settings or {}).items() if k != "placesForYou"}; db.commit()

def test_plain_words_never_guess(client, riya, admin, map_):
    ask = lambda q, at="": client.get("/travel/ask", params={"q": q, **at} if at else {"q": q}, headers=riya).json()
    r = ask("A quiet place to study near DB Road, open now"); assert [x["name"] for x in r["places"]] == ["Test Library"] and "does not say if a place is quiet" in r["say"] and "opening hours are not known" in r["say"]
    assert ask("library near RS Puram")["say"].startswith("I could not find")      # no such street or area in the file: it says so
    assert ask("food near me")["say"] == "Near which street or area?" and [x["name"] for x in ask("food near me", {"lat": 11.017, "lng": 76.967})["places"]] == ["Dosa Corner"]
    assert ask("who is the prime minister")["places"] == []
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya"); assert S.find_places(db, u, "tell me a joke") is None
    _sw(client, admin, "travelAsk", False); assert client.get("/travel/ask?q=food near me", headers=riya).status_code == 403

def test_the_map_file_joins_the_pieces_of_a_street(tmp_path):
    f = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "osm_places.py"; sp = importlib.util.spec_from_file_location("osm_places", f); O = importlib.util.module_from_spec(sp); sys.modules["osm_places"] = O; sp.loader.exec_module(O)
    n = lambda i, la, lo, **t: f'<node id="{i}" lat="{la}" lon="{lo}">' + "".join(f'<tag k="{k}" v="{v}"/>' for k, v in t.items()) + "</node>"
    w = lambda i, a, b, name: f'<way id="{i}"><nd ref="{a}"/><nd ref="{b}"/><tag k="highway" v="residential"/>' + (f'<tag k="name" v="{name}"/>' if name else "") + "</way>"
    (tmp_path / "x.osm").write_text("<osm>" + n(1, 11.0, 76.95, place="city", name="Testbatore") + n(2, 11.017, 76.967, place="suburb", name="Gandhipuram") + n(3, 11.016, 76.966) + n(4, 11.018, 76.968) + n(5, 11.020, 76.970) + w(1, 3, 4, "Cross Cut Road") + w(2, 4, 5, "Cross Cut Road") + w(3, 3, 5, "") + "</osm>")
    O.make(str(tmp_path / "x.osm"), str(tmp_path / "o"), "x"); import json
    got = [p for q in (tmp_path / "o").rglob("*.json") if q.name != "manifest.json" for p in json.loads(q.read_text())["places"]]
    assert [(p["name"], p["kind"], p["more"]) for p in got] == [("Cross Cut Road", "street", {"part": "Gandhipuram"})]      # one street, its part of town; a way without a name is left out

def test_a_place_is_said_in_words(client, riya, admin, map_):
    w = client.get("/travel/words?id=s3", headers=riya).json()
    assert w["line"] == "Gandhipuram, Testbatore" and w["close"] == ["Close to Cross Cut Road"] and not any(c.isdigit() for c in w["line"])
    extra = {"area": "Testpuram", "places": [{**P("g1", "Top Cafe", "cafe", 9.5, 76.5, "Fort"), "more": {"part": "Fort", "road": "Beach Road", "floor": "2"}}, P("g2", "Town Library", "library", 9.501, 76.5)]}
    assert client.post("/admin/travel/places", headers=admin, json=extra).status_code == 200
    try: assert client.get("/travel/words?id=g1", headers=riya).json() == {"id": "g1", "line": "Floor 2, Beach Road, Fort, Testpuram", "close": ["Near Town Library"]}
    finally: client.delete("/admin/travel/places?area=Testpuram", headers=admin)
    assert client.get("/travel/words?id=b9", headers={}).status_code == 401
    _sw(client, admin, "travelStreets", False); assert client.get("/travel/words?id=s3", headers=riya).status_code == 403

def test_every_place_picker_gets_streets_and_a_point_gets_a_name(client, riya, admin, map_):
    i = client.get("/places/search?q=cross cut", headers=riya).json()["items"]; assert ("Cross Cut Road", "Street, Gandhipuram, Testbatore") in {(x["name"], x["address"]) for x in i}
    assert client.get("/travel/at?lat=11.0171&lng=76.9671", headers=riya).json() == {"name": "Cross Cut Road, Gandhipuram, Testbatore"} and client.get("/travel/at?lat=11.0171&lng=76.9671").status_code == 401
    _sw(client, admin, "travelStreets", False); assert client.get("/travel/at?lat=11.0171&lng=76.9671", headers=riya).status_code == 403
    assert "Cross Cut Road" not in {x["name"] for x in client.get("/places/search?q=cross cut", headers=riya).json()["items"]}

def test_a_written_place_is_found_or_only_its_area_and_never_guessed(client, riya, admin, map_):
    get = lambda t: client.get("/travel/written", params={"text": t}, headers=riya).json(); who = lambda t: (get(t)["place"] or {}).get("id")
    assert who("12/4 Cross Cut Road, Gandhipuram, Testbatore 641012") == "s1" and get("12 Cross Cut Road, Gandhipuram")["areaOnly"] is False
    assert who("Cross Cut Road, Testrode") == "s4" and who("Cross Cut Road") is None      # two towns have one: not guessed
    assert who("Dosa Corner") == "f1" and who("My house") is None and who("%%%") is None
    _sw(client, admin, "travelEverywhere", False); assert client.get("/travel/written?text=Dosa Corner", headers=riya).status_code == 403
