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
    j = g("?state=ZZ").json(); assert j == {"first": j["first"], "last": j["last"], "state": "ZZ", "tooSmall": True, "floor": PD.FLOOR}      # nobody there: no numbers
    with SessionLocal() as db:
        u = db.query(M.User).filter(M.User.email == "riya@vibeloop.app").first(); u.state = "QQ"; db.commit()
    j = g("?state=QQ").json(); assert j.get("tooSmall") is True and "accounts" not in j and "series" not in j      # one person in a state is never shown by itself
    with SessionLocal() as db:
        db.query(M.User).update({M.User.state: "QQ"}); db.commit(); n = db.query(M.User).count()
    j = g("?state=QQ").json(); assert (j.get("tooSmall") is True) == (n < PD.FLOOR) and (n < PD.FLOOR or j["accounts"]["all"] == n)
    one = g("?first=2026-12-01&last=2026-12-01").json(); assert len(one["series"]) == 1 and one["first"] == one["last"] == "2026-12-01"


def test_costs_are_typed_by_finance_and_checked(client, cfg, admin):
    assert client.get("/admin/people/costs", headers=admin).status_code == 404
    cfg(peopleDesk=True); riya = login(client, "riya@vibeloop.app"); put = lambda m, c, h=admin, why="December bills": client.put(f"/admin/people/costs/{m}", json={"costs": c, "reason": why}, headers=h)
    assert put("2026-11", {"servers": 100}, riya).status_code in (401, 403)
    assert put("2026-13", {"servers": 1}).status_code == 400 and put("2999-01", {"servers": 1}).status_code == 400 and put("2026-11", {"rent": 1}).status_code == 400
    assert put("2026-11", {"servers": -1}).status_code == 400 and put("2026-11", {"servers": 1}, why="x").status_code == 422
    r = put("2026-11", {"servers": 250000, "salaries": 0, "other": 500}); assert r.status_code == 200 and r.json()["costs"] == {"servers": 250000, "other": 500}
    assert put("2026-10", {"marketing": 700}).status_code == 200
    j = client.get("/admin/people/costs", headers=admin).json(); assert j["months"] == {"2026-11": {"servers": 250000, "other": 500}, "2026-10": {"marketing": 700}} and "salaries" in j["kinds"]
    assert put("2026-11", {"salaries": 9}).json()["costs"] == {"salaries": 9}      # the whole month is replaced
    with SessionLocal() as db: assert db.query(M.Audit).filter(M.Audit.action == "people.costs").count() == 3


def test_site_visits_count_page_opens_only_while_on_and_keep_nothing_personal(client, cfg, admin):
    from app import routes_site_visits as SV
    assert SV.page_key("/Features/RAJI?ref=abc#x") == "/features/raji" and SV.page_key("/") == "/" and SV.page_key("/u/98765") == "other" and SV.page_key("/a@b.c") == "other" and SV.page_key("/a/b/c/d") == "/a/b/c"
    hit = lambda site, page: client.post("/public/site/visit", json={"site": site, "page": page})
    assert hit("landing", "/").status_code == 204 and client.get("/admin/site/visits", headers=admin).status_code == 404      # off: answered, not counted
    cfg(siteVisits=True)
    for s, p in (("landing", "/"), ("landing", "/"), ("landing", "/help?x=1"), ("ads", "/"), ("other", "/"), ("landing", "/user/12345")): assert hit(s, p).status_code == 204
    assert client.post("/public/site/visit", json={"site": "landing", "page": "/", "who": "x"}).status_code == 422
    j = client.get("/admin/site/visits", headers=admin).json()
    assert j["total"] == {"landing": 4, "ads": 1} and j["days"][-1]["landing"] == 4 and len(j["days"]) == 30
    assert {(p["site"], p["page"]): p["opens"] for p in j["pages"]} == {("landing", "/"): 2, ("landing", "/help"): 1, ("landing", "other"): 1, ("ads", "/"): 1}
    assert "12345" not in str(j)
    assert client.get("/admin/site/visits", headers=login(client, "riya@vibeloop.app")).status_code in (401, 403)


def test_zones_districts_and_parts(client, cfg, admin):
    cfg(peopleDesk=True); g = lambda q: client.get(q, headers=admin)
    j = g("/admin/people/overview").json(); assert isinstance(j["zones"], list) and all(set(z) == {"zone", "name", "accounts"} for z in j["zones"]) and "districts" not in j
    with SessionLocal() as db:
        db.query(M.User).update({M.User.state: "TN"}); db.commit(); n = db.query(M.User).count()
    j = g("/admin/people/overview?state=TN").json()
    if n >= PD.FLOOR: assert "districts" in j and j["districtUnknown"] <= n and "zones" not in j
    else: assert j["tooSmall"] is True
    assert g("/admin/people/parts?first=2026-10-01&last=2026-12-01").status_code == 400      # more than 31 days
    p = g("/admin/people/parts?first=2026-12-08&last=2026-12-14").json()
    assert p["beforeFirst"] == "2026-12-01" and p["beforeLast"] == "2026-12-07" and {r["key"] for r in p["rows"]} >= {"posts", "messages", "calls"} and all(r["now"] >= 0 and r["before"] >= 0 for r in p["rows"])
    assert g("/admin/people/parts?state=ZZ").json().get("tooSmall") is True
    assert client.get("/admin/people/parts", headers=login(client, "riya@vibeloop.app")).status_code in (401, 403)
