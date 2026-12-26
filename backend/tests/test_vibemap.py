"""The VibeMap control centre: one page over the switches that are there, and Google asked only when everything says yes."""
import pytest
from app import connect as K, models as M, routes_places as P, vibemap as V
from app.db import SessionLocal


class R:
    status_code, headers, content = 200, {"content-type": "application/json"}, b""
    def json(self): return {"status": "OK", "results": [{"name": "Far Fort", "formatted_address": "Somewhere", "place_id": "g9", "geometry": {"location": {"lat": 12.9, "lng": 77.5}}}]}


@pytest.fixture(autouse=True)
def _clean():
    K._local.clear(); yield; K._local.clear()

def _sw(client, admin, key, on, **k): return client.put("/admin/vibemap/switch", headers=admin, json={"key": key, "on": on, **k})


def test_the_page_and_who_may_open_it(client, admin, riya):
    assert client.get("/admin/vibemap", headers=riya).status_code == 403 and _sw(client, riya, "travel", True).status_code == 403
    d = client.get("/admin/vibemap", headers=admin).json()
    assert {s["id"] for s in d["services"]} == set(V.SERVICES) and d["google"]["master"]["on"] is False and d["google"]["perDay"] == 0
    assert not [x["key"] for s in d["services"] for x in s["switches"] if x["name"] == x["key"]], "a switch without a plain name"
    assert _sw(client, admin, "shop", True).status_code == 422      # only the map's own switches


def test_google_is_asked_only_when_everything_says_yes(client, admin, riya, monkeypatch):
    asked = []; monkeypatch.setattr(P.httpx, "get", lambda url, **k: asked.append(url) or R())
    find = lambda: client.get("/places/search?names=1&q=farfortzz", headers=riya).json()["provider"]
    assert find() == "vibeloop" and _sw(client, admin, "mapGoogle", True).status_code == 409      # no key
    client.put("/admin/integrations", headers=admin, json={"maps": {"provider": "google", "key": "k-123"}})
    assert find() == "vibeloop" and _sw(client, admin, "mapGoogle", True).status_code == 409      # a key alone never spends money
    quota = lambda n: client.put("/admin/connect/plugs/maps", headers=admin, json={"dailyCallQuota": n, "reason": "test"})
    quota(2); assert _sw(client, admin, "mapGoogle", True).status_code == 200 and find() == "vibeloop"      # the part is still off
    assert _sw(client, admin, "mapGoogleSearch", True).status_code == 200 and asked == []
    assert client.get("/places/search?q=farfortzz", headers=riya).json()["provider"] == "vibeloop" and asked == []      # a page that needs a position
    assert find() == "google" and find() == "google" and find() == "vibeloop" and len(asked) == 2      # two a day, not three
    d = client.get("/admin/vibemap", headers=admin).json(); assert d["google"]["today"] == 2 and any("daily quota" in x["say"] for x in d["problems"])
    assert "k-123" not in str(d) and any(c["what"] == "vibemap.switch" for c in d["changes"])
    quota(0); K._local.clear(); assert find() == "vibeloop"      # none typed is none, not "no limit"
    quota(50); assert _sw(client, admin, "mapGoogle", False).status_code == 200 and find() == "vibeloop" and len(asked) == 2


def test_what_is_under_way_is_asked_about_first(client, admin):
    with SessionLocal() as db: db.merge(M.KV(ns="liveloc", key="x:vm", value={"conv": "c", "from": "x", "until": M.now_ms() + 600_000})); db.commit()
    try:
        r = _sw(client, admin, "liveLocation", False); assert r.status_code == 409 and r.json()["detail"]["n"] == 1
        assert _sw(client, admin, "mapZones", False).status_code == 200      # another part is not held up
        assert _sw(client, admin, "liveLocation", False, sure=True).status_code == 200
    finally:
        with SessionLocal() as db: db.delete(db.get(M.KV, ("liveloc", "x:vm"))); db.commit()


def test_problems_come_from_counted_answers():
    with SessionLocal() as db:
        f = dict.fromkeys(V.KEYS, False); assert V.problems(db, f, {}) == []
        for i in range(8): V.counted("road", i > 5, 10)
        assert "6 of 8" in V.problems(db, f, {})[0]["say"]
        assert "no road server" in V.problems(db, {**f, "travelRoute": True}, {"road": (False, "No road server is set")})[0]["say"]
