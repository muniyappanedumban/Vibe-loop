"""Local guide, road reports and trip sheet (owner 14 Dec 2026): OFF by default, only checked lines, nobody named."""
import pytest
from app import models as M, trip_local as L
from app.config_resolver import BASE
from app.db import SessionLocal
from app.geo_india import GeoDistrict, GeoPin, GeoState
from tests.conftest import login
from tests.test_travel import on  # noqa: F401

@pytest.fixture()
def arjun(client): return login(client, "u4@demo.vibeloop.app")

F = {"group": "rule", "title": "Forest road at night", "text": "Shut for most vehicles.", "url": "https://aranya.gov.in/", "source": "Forest Department", "gate": True, "opens": "06:00", "closes": "21:00", "low": 20, "high": 40}
AT = {"lat": 11.41, "lng": 76.70}

@pytest.fixture()
def india():
    with SessionLocal() as db:
        if db.get(GeoState, "TN") is None: db.add(GeoState(code="TN", name="Tamil Nadu", kind="state", gst_code="33")); db.flush()
        db.merge(GeoDistrict(id="TN:nil", state_code="TN", name="The Nilgiris", demo=False)); db.flush(); db.merge(GeoPin(pin="643001", state_code="TN", district_id="TN:nil", office="Ooty", demo=False, **AT)); db.commit()
    yield
    with SessionLocal() as db:
        db.query(M.KV).filter(M.KV.ns == L.NS).delete(); db.query(GeoPin).filter(GeoPin.pin == "643001").delete(); db.query(GeoDistrict).filter(GeoDistrict.id == "TN:nil").delete(); db.commit()

def test_off(client, riya, admin, india):
    assert all(BASE["features"][k] is False for k in ("travelLocal", "travelRoadNotes", "travelSheet", "travelRetiring"))
    assert client.get("/travel/local", headers=riya).status_code == 403 and client.get("/travel/road?lat=11&lng=76", headers=riya).status_code == 403 and client.put("/admin/travel/local", headers=riya, json={"state": "TN", "fact": F}).status_code in (401, 403)

def test_drafts_source_and_age(client, riya, admin, on, india):
    put = lambda live, **x: client.put("/admin/travel/local", headers=admin, json={"district": "TN:nil", "live": live, "fact": {**F, **x}})
    see = lambda **p: client.get("/travel/local", headers=riya, params=p).json()
    assert put(False).status_code == 200 and see(district="TN:nil")["items"] == []
    for bad in ({"url": "http://x.in"}, {"url": ""}, {"opens": None}, {"high": 5}, {"months": [13]}, {"source": ""}): assert put(True, **bad).status_code == 422, bad
    fid = client.get("/admin/travel/local/area?district=TN:nil", headers=admin).json()["items"][0]["id"]; do = lambda w: client.post("/admin/travel/local/do", headers=admin, json={"district": "TN:nil", "id": fid, "do": w})
    assert do("checked").status_code == 200; d = see(**AT); f = d["items"][0]      # by the person's own place
    assert d["district"]["name"] == "The Nilgiris" and (f["low"], f["gate"], f["closes"]) == (20, True, "21:00") and f["checked"] and "by" not in f and "live" not in f
    with SessionLocal() as db:
        r = db.get(M.KV, (L.NS, "TN:nil")); r.value = {"items": [{**r.value["items"][0], "checked": M.now_ms() - 91 * L.DAY}]}; db.commit()
    f = see(district="TN:nil")["items"][0]; assert f["old"] and f["low"] is None and f["closes"] is None and f["gate"] is False      # old: the numbers are not shown
    assert client.get("/admin/travel/local", headers=admin).json()["areas"][0]["old"] == 1
    tn = next(s for s in see()["states"] if s["code"] == "TN"); assert tn["lines"] == 1 and do("hide").status_code == 200 and see(district="TN:nil")["items"] == [] and do("remove").json()["items"] == []
    assert client.get("/travel/local?state=ZZ", headers=riya).status_code == 404 and client.get("/travel/local?lat=36.9&lng=97.9", headers=riya).status_code == 404

def test_starter_is_only_drafts_and_never_twice(client, riya, admin, on, india):
    a = client.post("/admin/travel/local/starter", headers=admin).json(); assert a["added"] >= 7 and all(x["live"] == 0 for x in a["areas"]) and client.post("/admin/travel/local/starter", headers=admin).json()["added"] == 0
    assert client.get("/travel/local?district=TN:nil", headers=riya).json()["items"] == []

def test_road_report_needs_a_second_person(client, riya, arjun, admin, on):
    tell = lambda who, kind="slide", lat=11.41: client.post("/travel/road", headers=who, json={"kind": kind, "lat": lat, "lng": 76.7}); see = lambda who: client.get("/travel/road?lat=11.41&lng=76.7", headers=who).json()["items"]
    assert tell(riya).json()["items"][0]["sure"] is False and see(arjun) == [] and tell(riya).status_code == 200 and see(arjun) == []      # one person twice is still one
    assert tell(arjun, lat=11.413).status_code == 200; r = see(riya); assert len(r) == 1 and r[0]["sure"] and not any("usr_" in str(v) or "riya" in str(v) for v in r[0].values())
    desk = client.get("/admin/travel/road", headers=admin).json()["items"]; assert len(desk) == 2 and all(x["what"] != "road" for x in client.get("/admin/travel/suggestions", headers=admin).json()["items"])
    assert client.put(f"/admin/travel/road/{desk[0]['id']}", headers=admin, json={"do": "remove"}).json()["items"] == [] and see(riya) == []
    assert tell(riya, "jam").status_code == 200; i = client.get("/admin/travel/road", headers=admin).json()["items"][0]["id"]; client.put(f"/admin/travel/road/{i}", headers=admin, json={"do": "confirm"}); assert see(arjun)[0]["staff"]
    with SessionLocal() as db:
        from app.travel import TravelSuggestion as S
        db.query(S).filter(S.id == i).update({"at": M.now_ms() - 3 * 3_600_000}); db.commit()
    assert see(arjun) == []      # a jam goes after two hours
    assert 429 in [tell(riya, "work", 11 + n / 10).status_code for n in range(12)]
    with SessionLocal() as db: db.query(S).filter(S.what == "road").delete(); db.commit()

def test_trip_sheet(client, riya, arjun, admin, on, india):
    t = client.post("/travel/trips", headers=riya, json={"title": "ऊटी trip", "days": 2, "starts": "2026-12-25"}); assert t.status_code in (200, 201), t.text; tid = t.json()["id"]
    r = client.get(f"/travel/trips/{tid}/sheet.pdf", headers=riya); assert r.status_code == 200 and r.content[:4] == b"%PDF" and "no-store" in r.headers["cache-control"]
    assert client.get(f"/travel/trips/{tid}/sheet.pdf", headers=arjun).status_code == 404


def test_retiring_rooms_are_a_place_and_nothing_more(client, riya, admin, on, india, monkeypatch):
    R = {"group": "rail", "title": "Retiring rooms", "text": "First floor, platform 1.", "town": "Udagamandalam", "url": "https://indianrailways.gov.in/", "source": "Indian Railways"}
    put = lambda **x: client.put("/admin/travel/local", headers=admin, json={"district": "TN:nil", "live": True, "fact": {**R, **x}})
    assert put(low=500).status_code == put(opens="06:00", closes="21:00").status_code == put(town="").status_code == 422 and put().status_code == 200
    get = lambda: [f for f in client.get("/travel/local?district=TN:nil", headers=riya).json()["items"] if f["group"] == "rail"]
    f = get()[0]; assert f["note"].startswith("Please confirm with the station") and f["source"] == "Indian Railways" and f["checked"] and f["low"] is None
    monkeypatch.setitem(BASE["features"], "travelRetiring", False); assert get() == []
