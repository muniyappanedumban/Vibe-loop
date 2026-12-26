"""R154 places and travel: OFF by default; the admin's switch first, then the person's own; Glow and Hush apart; a private list; real places only."""
import pytest
from app import models as M
from app import travel as T
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login

KOCHI = {"area": "Testpur", "places": [
    {"id": "n1", "name": "Sunset View", "kind": "viewpoint", "lat": 9.9670, "lng": 76.2400},
    {"id": "n2", "name": "Sea Hotel", "kind": "hotel", "lat": 9.9675, "lng": 76.2410, "phone": "+91 1"},
    {"id": "n3", "name": "Far Hotel", "kind": "hotel", "lat": 10.2, "lng": 76.24},
    {"id": "n4", "name": "Tea Corner", "kind": "cafe", "lat": 9.9660, "lng": 76.2420, "hours": "Mo-Su 08:00-20:00"},
    {"id": "n5", "name": "Old Museum", "kind": "museum", "lat": 9.9680, "lng": 76.2390},
    {"id": "a1", "name": "Testpur", "kind": "area", "lat": 9.967, "lng": 76.24, "about": "An old harbour quarter.", "about_url": "https://en.wikipedia.org/wiki/X"}]}


@pytest.fixture()
def on(monkeypatch, client, admin):
    for k in T.KEYS: monkeypatch.setitem(BASE["features"], k, True)
    monkeypatch.setattr("app.adult.is_known_adult", lambda u: u is not None)
    assert client.post("/admin/travel/places", headers=admin, json=KOCHI).status_code == 200


def _post(author="usr_riya", place="Sunset View, Testpur", audience="public", lat=9.9671, lng=76.2401):
    with SessionLocal() as db:
        p = M.Post(author_id=author, kind="photo", text="x", place=place, lat=lat, lng=lng, audience=audience); db.add(p); db.commit(); return p.id


def test_off_by_default(client, riya):
    assert not any(BASE["features"][k] for k in T.KEYS)
    for path in ("/travel/post/x", "/travel/list"): assert client.get(path, headers=riya).status_code == 403
    assert client.get("/travel/me", headers=riya).json() == {"glow": [], "hush": []}      # no switch is shown at all
    assert client.get("/travel/me").status_code == 401


def test_a_post_shows_its_place(client, riya, on):
    d = client.get(f"/travel/post/{_post()}", headers=riya).json()
    assert d["exact"] and d["place"]["kind"] == "viewpoint" and d["about"] == {"text": "An old harbour quarter.", "url": "https://en.wikipedia.org/wiki/X", "of": "Testpur"}
    got = {p["key"]: [i["name"] for i in p["items"]] for p in d["parts"]}
    assert got == {"travelSights": ["Old Museum"], "travelStays": ["Sea Hotel"], "travelFood": ["Tea Corner"]}        # not the far one, not the place itself
    assert d["source"] == "Map data credits: loopvib.com/licences"


def test_other_people_see_it_only_if_they_may_see_the_post(client, riya, on):
    other = login(client, "u4@demo.vibeloop.app")
    assert client.get(f"/travel/post/{_post()}", headers=other).status_code == 200
    assert client.get(f"/travel/post/{_post(audience='circle')}", headers=other).status_code == 404
    assert client.get(f"/travel/post/{_post(place=None)}", headers=other).status_code == 404
    unknown = client.get(f"/travel/post/{_post(place='My secret corner')}", headers=other).json()
    assert not unknown["exact"] and unknown["place"] == {"name": "My secret corner", "area": ""}      # nothing made up, no position


def test_admin_first_then_the_person(client, riya, admin, on):
    pid = _post(); keys = lambda: [p["key"] for p in client.get(f"/travel/post/{pid}", headers=riya).json()["parts"]]
    assert "travelStays" in keys()
    r = client.put("/travel/me", headers=riya, json={"side": "glow", "key": "travelStays", "on": False}).json()
    assert "travelStays" not in keys() and next(x for x in r["glow"] if x["key"] == "travelStays")["on"] is False
    assert next(x for x in r["hush"] if x["key"] == "travelStays")["on"] is True                        # Glow and Hush apart
    client.put("/travel/me", headers=riya, json={"side": "glow", "key": "travelStays", "on": True}); assert "travelStays" in keys()
    assert client.put("/admin/travel/switch", headers=admin, json={"key": "travelStays", "side": "glow", "on": False}).status_code == 200
    try:
        assert "travelStays" not in keys()
        assert "travelStays" not in [x["key"] for x in client.get("/travel/me", headers=riya).json()["glow"]]   # closed by the admin: no switch for people
        assert client.put("/travel/me", headers=riya, json={"side": "glow", "key": "travelStays", "on": True}).status_code == 403
    finally: client.put("/admin/travel/switch", headers=admin, json={"key": "travelStays", "side": "glow", "on": True})
    assert "travelStays" in keys()


def test_360_stands_alone_and_street_view_needs_a_known_place(client, riya, on, monkeypatch):
    assert client.get(f"/travel/post/{_post()}", headers=riya).json()["street"] is True
    assert client.get(f"/travel/post/{_post(place='My secret corner')}", headers=riya).json()["street"] is False      # never from a person's own position
    from app.cache import cache
    monkeypatch.setitem(BASE["features"], "travel", False); cache.clear()
    assert [x["key"] for x in client.get("/travel/me", headers=riya).json()["glow"]] == ["view360", "travelEmergency"]      # the help numbers stay too (owner 14 Dec)


def test_one_account_closed_and_open_again(client, riya, admin, on):
    other = login(client, "u4@demo.vibeloop.app"); pid = _post()
    assert client.put("/admin/travel/account", headers=admin, json={"userId": "usr_riya", "closed": True}).status_code == 200
    assert client.get(f"/travel/post/{pid}", headers=riya).status_code == 403 and client.get(f"/travel/post/{pid}", headers=other).status_code == 200
    client.put("/admin/travel/account", headers=admin, json={"userId": "usr_riya", "closed": False})
    assert client.get(f"/travel/post/{pid}", headers=riya).status_code == 200


def test_hush_spot_keeps_nothing(client, riya, on):
    d = client.post("/travel/spot", headers=riya, json={"name": "Sunset View", "lat": 9.96701, "lng": 76.24001}).json()
    assert d["exact"] and [p["key"] for p in d["parts"]]
    client.put("/travel/me", headers=riya, json={"side": "hush", "key": "travel", "on": False})
    assert client.post("/travel/spot", headers=riya, json={"name": "x", "lat": 9.9, "lng": 76.2}).status_code == 403
    assert client.get(f"/travel/post/{_post()}", headers=riya).status_code == 200
    client.put("/travel/me", headers=riya, json={"side": "hush", "key": "travel", "on": True})


def test_the_travel_list_is_private(client, riya, on):
    other = login(client, "u4@demo.vibeloop.app"); H = {"headers": riya}
    s = client.post("/travel/list", json={"place": "Munnar", "area": "Kerala"}, **H).json()
    assert client.post("/travel/list", json={"place": " Munnar ", "area": "Kerala"}, **H).json()["id"] == s["id"]      # once
    e = client.patch(f"/travel/list/{s['id']}", json={"budget": 12000, "month": "2027-01", "visited": True, "note": "Tea"}, **H).json()
    assert (e["budget"], e["month"], e["visited"], e["note"]) == (12000, "2027-01", True, "Tea")
    assert client.patch(f"/travel/list/{s['id']}", json={"month": "soon"}, **H).status_code == 422
    assert client.post("/travel/list", json={"place": "12.9716, 77.5946"}, **H).status_code == 400                       # a name, never a position
    assert client.get("/travel/list", headers=other).json()["items"] == []
    assert client.patch(f"/travel/list/{s['id']}", json={"note": "x"}, headers=other).status_code == 404 == client.delete(f"/travel/list/{s['id']}", headers=other).status_code
    assert client.delete(f"/travel/list/{s['id']}", **H).json() == {"ok": True}


def test_staff_only_and_a_file_can_be_loaded_again(client, riya, admin, on):
    assert client.get("/admin/travel", headers=riya).status_code == 403 == client.post("/admin/travel/places", headers=riya, json=KOCHI).status_code
    n = lambda d: next(a["places"] for a in d["areas"] if a["area"] == "Testpur")
    assert n(client.post("/admin/travel/places", headers=admin, json=KOCHI).json()) == 5
    assert client.post("/admin/travel/places", headers=admin, json={**KOCHI, "places": [{**KOCHI["places"][0], "kind": "castle"}]}).status_code == 422
    assert client.post("/admin/travel/places", headers=admin, json={**KOCHI, "places": [{**KOCHI["places"][0], "site": "javascript:alert(1)"}]}).status_code == 422
    a = client.post("/admin/travel/starter", headers=admin).json()["areas"]
    assert next(x["places"] for x in a if x["area"] == "Fort Kochi") > 300
    assert "Testpur" not in [x["area"] for x in client.delete("/admin/travel/places?area=Testpur", headers=admin).json()["areas"]]


def test_partner_keys_are_stored_hidden_and_not_called(client, admin):
    """The admin pastes a partner's key, switches it, and never sees it again."""
    r = client.put("/admin/integrations", headers=admin, json={"trains": {"partner": "Acme", "apiKey": "train-secret-99", "enabled": True}})
    assert r.status_code == 200 and r.json()["trains"]["configured"] and r.json()["trains"]["enabled"] and "train-secret-99" not in r.text
    t = client.post("/admin/integrations/trains/test", headers=admin).json(); assert "doesn't call Trains yet" in t["message"]
    assert any(i["id"] == "trains" and i["section"] == "travel" for i in client.get("/admin/keys", headers=admin).json()["items"])
    client.put("/admin/integrations", headers=admin, json={"livekit": {"url": "wss://x", "apiKey": "k", "apiSecret": "s"}})
    assert client.post("/admin/integrations/livekit/test", headers=admin).status_code == 200   # was a crash


def test_the_place_picker_finds_imported_places_only_when_on(client, riya, admin, on):
    find = lambda: [x["name"] for x in client.get("/places/search?q=sunset v", headers=riya).json()["items"]]
    assert find() == ["Sunset View"]
    client.put("/travel/me", headers=riya, json={"side": "glow", "key": "travel", "on": False}); assert "Sunset View" not in find()


def test_what_was_saved_can_be_seen_and_removed_with_everything_off(client, riya, admin, on):
    sid = client.post("/travel/list", headers=riya, json={"place": "Goa"}).json()["id"]
    assert client.put("/admin/travel/switch", headers=admin, json={"key": "travelList", "on": False}).status_code == 200
    r = client.get("/travel/list", headers=riya).json(); assert [x["place"] for x in r["items"]] == ["Goa"] and r["open"] is False
    assert client.post("/travel/list", headers=riya, json={"place": "Ooty"}).status_code == 403
    assert client.delete(f"/travel/list/{sid}", headers=riya).status_code == 200 and client.get("/travel/list", headers=riya).status_code == 403


def test_the_admin_switches_really_save_and_one_account_closes_and_opens(client, riya, admin, on):
    for side in (None, "hush"):
        b = {"key": "travelFood", "on": False, **({"side": side} if side else {})}
        r = client.put("/admin/travel/switch", headers=admin, json=b); assert r.status_code == 200, r.text
    row = next(x for x in r.json()["switches"] if x["key"] == "travelFood"); assert row["on"] is False and row["hush"] is False
    for closed in (True, False):
        r = client.put("/admin/travel/account", headers=admin, json={"userId": "usr_riya", "closed": closed}); assert r.status_code == 200, r.text
        assert bool(client.get("/travel/me", headers=riya).json()["glow"][0]["key"] == "travel") is not closed
