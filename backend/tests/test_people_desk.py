"""People and money desk: off means 404; only staff with analytics.read; counts are real rows; what is not collected is null with its reason; dates are checked."""
import pytest
from app import models as M, routes_people_desk as PD
from app.db import SessionLocal
from tests.conftest import login


@pytest.fixture
def cfg(monkeypatch):
    from app import config
    from app.config_resolver import BASE
    from app.cache import cache
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    def turn(**kw):
        for k, v in kw.items(): monkeypatch.setitem(BASE["features"], k, v)
        cache.clear()
    return turn


def test_switch_is_off_registered_and_has_a_plain_line(client, admin):
    from app.config_resolver import BASE
    from app import feature_registry as FR
    from app.feature_center import switch_lines
    assert BASE["features"]["peopleDesk"] is False and "peopleDesk" in FR.META and switch_lines()["peopleDesk"]["line"]
    assert client.get("/admin/people/overview", headers=admin).status_code == 404


def test_only_staff_and_real_counts(client, cfg, admin):
    cfg(peopleDesk=True)
    riya = login(client, "riya@vibeloop.app")
    assert client.get("/admin/people/overview", headers=riya).status_code in (401, 403)
    r = client.get("/admin/people/overview", headers=admin); assert r.status_code == 200, r.text
    j = r.json()
    with SessionLocal() as db: n = db.query(M.User).count()
    assert j["accounts"]["all"] == n and j["accounts"]["newInRange"] <= n and len(j["series"]) == 30
    assert sum(d["new"] for d in j["series"]) == j["accounts"]["newInRange"]
    assert j["active"]["today"] >= 1 and j["active"]["now"] >= 1      # the admin just signed in
    k = j["kinds"]; assert k["personal"] + k["professional"] + k["organisation"] == n
    assert set(j["notCounted"]) == set(PD.NOT_COUNTED) and "gender" in j["notCounted"]
    assert not any(x in r.text for x in ("@vibeloop.app", "riya"))     # numbers only


def test_dates_and_state(client, cfg, admin):
    cfg(peopleDesk=True); g = lambda q: client.get("/admin/people/overview" + q, headers=admin)
    assert g("?first=2026-13-01").status_code == 400 and g("?first=2026-12-10&last=2026-12-01").status_code == 400 and g("?first=2024-01-01&last=2026-01-01").status_code == 400
    j = g("?state=ZZ").json(); assert j["accounts"]["all"] == 0 and "kinds" not in j and "places" not in j and j["state"] == "ZZ"
    one = g("?first=2026-12-01&last=2026-12-01").json(); assert len(one["series"]) == 1 and one["first"] == one["last"] == "2026-12-01"
