"""The six main switches (owner 13 Dec): one list, each writing the switch that already exists, and OFF really refuses."""
import pytest
from app import config

WHY = {"reason": "main switch check"}


@pytest.fixture(autouse=True)
def _no_cache(monkeypatch): monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)


def rows(c, admin): return {r["key"]: r for r in c.get("/admin/main-switches", headers=admin).json()}
def put(c, admin, key, on, **more): return c.put(f"/admin/main-switches/{key}", headers=admin, json={"on": on, **WHY, **more})


def test_the_six_and_their_defaults(client, admin, riya):
    r = rows(client, admin)
    assert list(r) == ["adsApp", "adsWeb", "landing", "hush", "glow", "rji"]
    assert r["hush"]["on"] and r["glow"]["on"]                                   # the app itself is on
    assert not r["rji"]["on"] and not r["adsWeb"]["on"] and not r["landing"]["on"]   # new parts start off
    assert r["adsWeb"]["needsAddress"] and r["landing"]["needsAddress"]
    assert client.get("/admin/main-switches", headers=riya).status_code in (401, 403)
    assert client.put("/admin/main-switches/hush", headers=riya, json={"on": False, **WHY}).status_code in (401, 403)


def test_a_change_needs_a_reason_and_a_known_key(client, admin):
    assert client.put("/admin/main-switches/hush", headers=admin, json={"on": False}).status_code == 422
    assert client.put("/admin/main-switches/hush", headers=admin, json={"on": "no", **WHY}).status_code == 422
    assert put(client, admin, "nope", False).status_code == 404


def test_hush_off_refuses_and_on_again_serves(client, admin, riya):
    assert client.get("/conv", headers=riya).status_code == 200
    r = put(client, admin, "hush", False); assert r.status_code == 200 and r.json()["on"] is False
    assert client.get("/conv", headers=riya).status_code == 503
    assert client.get("/feed", headers=riya).status_code == 200                  # Glow is not touched
    assert client.get("/app-config", headers=riya).json()["modules"]["chat"] is False
    assert put(client, admin, "hush", True).json()["on"] is True
    assert client.get("/conv", headers=riya).status_code == 200


def test_glow_off_refuses_and_hush_stays(client, admin, riya):
    assert put(client, admin, "glow", False).json()["on"] is False
    assert client.get("/feed", headers=riya).status_code == 503
    assert client.get("/conv", headers=riya).status_code == 200


def _rji_routes():
    from app.main import app
    import re
    def walk(rs):
        for r in rs:
            p = getattr(r, "path", "")
            if hasattr(r, "endpoint") and p.startswith("/rji/") and p != "/rji/status":
                for m in sorted(set(getattr(r, "methods", ()) or ()) - {"HEAD", "OPTIONS"}): yield m.lower(), re.sub(r"\{[^}]+\}", "x", p)
            elif hasattr(r, "original_router"): yield from walk(r.original_router.routes)
            elif hasattr(r, "routes"): yield from walk(r.routes)
    yield from walk(app.routes)


def test_rji_off_refuses_every_route_and_status_says_off(client, admin, riya):
    routes = list(_rji_routes()); assert len(routes) > 60
    out = lambda m, p: m == "delete" or p.endswith("/leave")                    # ways out stay open with RAJI off: deleting your own rows, leaving a team
    open_ = [(m, p, c) for m, p in routes if not out(m, p) and (c := getattr(client, m)(p, headers=riya).status_code) != 404]
    assert open_ == []                                                           # no RAJI route answers while the main switch is off
    s = client.get("/rji/status", headers=riya); assert s.status_code == 200 and s.json().get("on") is not True
    assert client.get("/app-config", headers=riya).json()["features"].get("rji") is not True
    assert put(client, admin, "rji", True).json()["on"] is True
    assert client.get("/rji/settings", headers=riya).status_code == 200
    assert put(client, admin, "rji", False).json()["on"] is False
    assert client.get("/rji/settings", headers=riya).status_code == 404


def test_ads_in_the_app_switch_writes_the_existing_key(client, admin, riya, monkeypatch):
    from app.config_resolver import BASE
    monkeypatch.setitem(BASE["features"], "adsManager", False)      # this file calls /business/, so conftest turned it on: start from the real default
    r = put(client, admin, "adsApp", True).json(); assert r["on"] is False and r["heldOff"] is True      # Ads Manager itself is off: said plainly, not shown as on
    monkeypatch.setitem(BASE["features"], "adsManager", True)
    assert rows(client, admin)["adsApp"]["on"] is True
    ads = {**riya, "X-Module": "ads"}
    assert client.get("/business/campaigns", headers=ads).status_code != 403                      # on: the section's calls go through
    assert put(client, admin, "adsApp", False).json()["on"] is False
    r = client.get("/business/campaigns", headers=ads); assert r.status_code == 403 and r.json()["feature"] == "adsManagerApp"
    assert client.get("/business/campaigns", headers=riya).status_code != 403                     # the other Business screens are not touched
    assert put(client, admin, "adsApp", True).json()["on"] is True
    assert client.get("/app-config", headers=riya).json()["features"]["adsManagerApp"] is True
    assert put(client, admin, "adsApp", False).json()["on"] is False
    assert client.get("/app-config", headers=riya).json()["features"].get("adsManagerApp") is not True


def test_websites_need_an_address_and_off_is_refused_at_the_gate(client, admin):
    gate = lambda p, h: client.get(f"/web-properties/gate?prop={p}", headers={"X-Forwarded-Host": h}).status_code
    assert put(client, admin, "adsWeb", True).status_code == 409                 # no address yet: nothing is invented
    assert client.put("/admin/web-properties/adsPortal", headers=admin, json={"url": "https://admin-staging.vibeloop.dendoadd.in/ads/", **WHY}).status_code == 200
    assert put(client, admin, "adsWeb", True).json()["on"] is True and gate("adsPortal", "admin-staging.vibeloop.dendoadd.in") == 204
    assert put(client, admin, "adsWeb", False).json()["on"] is False and gate("adsPortal", "admin-staging.vibeloop.dendoadd.in") == 404
    assert gate("landing", "www-staging.vibeloop.dendoadd.in") == 404            # the other website is its own switch


def test_each_change_is_in_the_audit_log(client, admin):
    put(client, admin, "glow", False); put(client, admin, "glow", True)
    log = client.get("/admin/audit?limit=20", headers=admin).json()
    assert sum(1 for a in log if a.get("action") == "main.switch" and "glow" in (a.get("detail") or "")) == 2


def test_the_public_website_is_told_which_products_are_off(client, admin, monkeypatch):
    """Owner 14 Dec: what is off is not shown. GET /web-properties names the products that are off; the website leaves out their pages, cards and links."""
    from app.config_resolver import BASE
    monkeypatch.setitem(BASE["features"], "adsManager", True)
    assert client.put("/admin/web-properties/landing", headers=admin, json={"url": "https://www.loopvib.example/", "enabled": True, **WHY}).status_code == 200
    off = lambda: next(p for p in client.get("/web-properties").json() if p["key"] == "landing").get("modulesOff", [])
    for k in ("adsApp", "rji"): put(client, admin, k, False)
    assert set(off()) == {"raji", "myDay", "ads", "adsApp", "adsWeb"}              # Glow and Hush are on
    assert put(client, admin, "rji", True).json()["on"] and "raji" not in off()
    assert put(client, admin, "adsApp", True).json()["on"]; assert "adsApp" not in off() and "ads" not in off() and "adsWeb" in off()
    for key, name in (("hush", "hush"), ("glow", "glow")):
        put(client, admin, key, False); assert name in off()
        put(client, admin, key, True); assert name not in off()
    assert client.put("/admin/web-properties/landing", headers=admin, json={"enabled": False, **WHY}).status_code == 200
    assert all(p["key"] != "landing" for p in client.get("/web-properties").json())
