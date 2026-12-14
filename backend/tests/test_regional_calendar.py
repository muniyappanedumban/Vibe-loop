"""L304: regional calendar (features.regionalCalendar, OFF): the admin's festival themes coming up in the picked state's zone."""
import time
import pytest
from app.config_resolver import BASE
from app import config_resolver as R
from app.db import SessionLocal
from app.glow_lists import upcoming_festivals

DAY = 86_400_000


def put(items):
    from app import models as M
    with SessionLocal() as db:
        db.merge(M.KV(ns="appcfg", key="themeCampaigns", value={"items": [{"theme": {}, **c} for c in items]})); db.commit()


@pytest.fixture(autouse=True)
def _clean():
    yield
    from app import models as M
    with SessionLocal() as db:
        db.query(M.KV).filter(M.KV.ns == "appcfg", M.KV.key == "themeCampaigns").delete(); db.commit()


def test_off_by_default(client, riya):
    assert BASE["features"]["regionalCalendar"] is False
    assert client.get("/glow/calendar?state=TN", headers=riya).status_code == 404


def test_upcoming_in_order_and_zone(client, riya, monkeypatch):
    from app import config
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    monkeypatch.setitem(BASE["features"], "regionalCalendar", True); monkeypatch.setitem(BASE["features"], "festivalFlow", True)   # needs Festival Flow
    now = int(time.time() * 1000)
    with SessionLocal() as db: zone = R.zone_for("IN", R.zones(db), "TN"); other = "nowhere_zone"
    put([{"key": "late", "name": "Late", "startAt": now + 40 * DAY, "endAt": now + 41 * DAY},
         {"key": "pongal", "name": "Pongal", "startAt": now + 5 * DAY, "endAt": now + 8 * DAY, "zones": [zone]},
         {"key": "elsewhere", "startAt": now + 2 * DAY, "endAt": now + 3 * DAY, "zones": [other]},
         {"key": "past", "startAt": now - 9 * DAY, "endAt": now - 8 * DAY},
         {"key": "far", "startAt": now + 200 * DAY, "endAt": now + 201 * DAY},
         {"key": "off", "startAt": now + DAY, "endAt": now + 2 * DAY, "enabled": False},
         {"key": "live", "startAt": now - DAY, "endAt": now + DAY}])
    r = client.get("/glow/calendar?state=TN", headers=riya)
    assert r.status_code == 200, r.text
    items = r.json()["items"]
    assert [x["key"] for x in items] == ["live", "pongal", "late"]
    assert items[0]["now"] is True and items[1]["now"] is False
    assert client.get("/glow/calendar", headers=riya).json()["items"] == []
    assert client.get("/glow/calendar?state=ZZ", headers=riya).status_code == 400
