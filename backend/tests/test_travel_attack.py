"""Second reader (vibeloop6, 14 Dec): emergency page, age limit, and switched-off groups in every place list."""
import pytest
from sqlalchemy import func, select
from app import travel as T
from app.cache import cache
from app.config_resolver import BASE
from app.db import Base, SessionLocal
from tests.test_travel import on  # noqa: F401
from tests.test_travel_map import _load_more, _sw

AT = "lat=9.967&lng=76.24"
BAR = "Attack Night Bar"


def _bar(client, admin):
    _load_more(client, admin)
    with SessionLocal() as db:
        area = db.scalar(select(T.TravelPlace.area).where(T.TravelPlace.name == "Testpur Hospital"))
        y, x = T._cell(9.967, 76.24)
        db.merge(T.TravelPlace(id="attackbar1", area=area, name=BAR, kind="bar", cell=f"{y}:{x}", lat=9.967, lng=76.24)); db.commit()
    T._AREAS["at"] = 0
    return area


@pytest.fixture
def clean():
    yield
    with SessionLocal() as db:
        if p := db.get(T.TravelPlace, "attackbar1"): db.delete(p); db.commit()


def test_under_18_gets_the_emergency_page_and_nothing_else(client, riya, admin, on, monkeypatch, clean):
    _bar(client, admin)
    for k in T.KEYS: _sw(client, admin, k)
    monkeypatch.setattr("app.adult.is_known_adult", lambda u: False); cache.clear()
    r = client.get(f"/travel/emergency?{AT}", headers=riya); assert r.status_code == 200, r.text
    e = r.json(); assert e["sendPlace"] is False and e["hospitals"] and set(e) == {"numbers", "state", "hospitals", "police", "sendPlace"}
    for u in ("/travel/map", f"/travel/map/places?{AT}&layer=near:night", f"/travel/map/places?{AT}&layer=near:public", "/travel/home", "/travel/browse", f"/travel/map/picks?{AT}", "/travel/map/find?q=tes", "/travel/map/offline?area=Testpur"):
        assert client.get(u, headers=riya).status_code == 403, u


def test_emergency_needs_sign_in_and_refuses_bad_points(client, riya, admin, on):
    _sw(client, admin, "travelEmergency")
    assert client.get(f"/travel/emergency?{AT}").status_code == 401
    assert client.get("/travel/emergency?lat=999&lng=76", headers=riya).status_code == 422
    assert client.get("/travel/emergency?lat=nan&lng=nan", headers=riya).status_code < 500


def test_emergency_writes_nothing(client, riya, admin, on):
    _load_more(client, admin); _sw(client, admin, "travelEmergency"); client.get("/travel/emergency", headers=riya)
    def counts():
        with SessionLocal() as db: return {t.name: db.scalar(select(func.count()).select_from(t)) for t in Base.metadata.sorted_tables}
    a = counts(); assert client.get(f"/travel/emergency?{AT}", headers=riya).status_code == 200; b = counts()
    assert {k: (a[k], b[k]) for k in a if a[k] != b[k]} == {}


@pytest.mark.parametrize("where", ["offline", "search", "layer"])
def test_night_off_hides_bars_everywhere(client, riya, admin, on, clean, where):
    area = _bar(client, admin); _sw(client, admin, "travelNight", False)
    if where == "offline":
        from app import models as M
        with SessionLocal() as db:
            db.merge(M.KV(ns="settings", key="mapTiles", value={"on": True, "url": "https://t.example.com/{z}/{x}/{y}.png", "credit": "c"})); db.commit()
        _sw(client, admin, "travelOfflineMap"); r = client.get(f"/travel/map/offline?area={area}", headers=riya)
        with SessionLocal() as db: db.delete(db.get(M.KV, ("settings", "mapTiles"))); db.commit()
        assert r.status_code == 200, r.text; names = {p["name"] for p in r.json()["places"]}
        assert names
    elif where == "search":
        from app import models as M
        with SessionLocal() as db: names = {p["name"] for p in T.search(db, db.get(M.User, "usr_riya"), "attack")}
    else: names = {p["name"] for p in client.get(f"/travel/map/places?{AT}", headers=riya).json()["places"]}
    assert BAR not in names
