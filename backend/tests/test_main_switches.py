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
    assert list(r) == ["adsApp", "adsWeb", "landing", "webApp", "hush", "glow", "rji"]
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
    assert client.get("/business/campaigns", headers=riya).status_code != 403                     # the Ads Manager website has its own switch
    old = {**riya, "X-App-Version": "1.0.0"}      # the app's older Ads pages send no mark: refused as well; bills and the account stay open
    assert client.get("/business/campaigns", headers=old).status_code == client.post("/business/campaigns", headers=old, json={}).status_code == 403
    assert all(client.get(x, headers=old).json() != r.json() for x in ("/business/account", "/business/invoices", "/business/billing"))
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


HUSH_PATHS = ["/calls", "/call-plans/x", "/rtc/ice", "/channels", "/groups/discover", "/sealed-sender/key", "/biz-inbox", "/conv", "/status", "/towns", "/friends"]
GLOW_PATHS = ["/live", "/loops/x", "/loops-open", "/discover/by-language", "/blinks/suggested", "/glow/most", "/premieres", "/topics/x", "/spotlight", "/asks", "/trails",
              "/feed", "/posts/x", "/trends", "/_site/@riya", "/_site/p/x", "/_site/watch"]
SHARED = ["/me", "/notices", "/app-config"]


def test_each_side_closes_all_of_itself_and_nothing_of_the_other(client, admin, riya):
    code = lambda p: client.get(p, headers=riya).status_code
    for key, mine, other in (("hush", HUSH_PATHS, GLOW_PATHS), ("glow", GLOW_PATHS, HUSH_PATHS)):
        before = {p: code(p) for p in other + SHARED}
        assert put(client, admin, key, False).json()["on"] is False
        assert [p for p in mine if code(p) != 503] == []
        assert [(p, before[p], c) for p in other + SHARED if (c := code(p)) != before[p]] == []
        assert put(client, admin, key, True).json()["on"] is True
        assert [p for p in mine if code(p) == 503] == []


def test_calls_start_over_the_socket_so_their_switch_goes_off_with_hush(client, admin, riya):
    f = lambda: client.get("/app-config", headers=riya).json()["features"]
    assert f()["calls"] is True
    put(client, admin, "hush", False); g = f(); assert not any(g.get(k) for k in ("calls", "groupCalls", "snaps")) and g["push"] is True and g["liveCamera"] is True
    put(client, admin, "hush", True); assert f()["calls"] is True


def test_deleting_my_own_story_stays_open_with_hush_off(client, admin, riya):
    put(client, admin, "hush", False)
    gone = client.delete("/status/none", headers=riya)
    assert client.get("/status/public").status_code == 200 and gone.status_code in (204, 404)


def test_a_module_with_both_sides_keeps_the_side_that_is_on():
    from app.middleware import module_more
    assert module_more("/loop-posts", "GET") is None and module_more("/loop-sessions", "POST") is None      # feature_registry closes one side of these
    assert module_more("/loop-chat/x/tasks", "GET") == "chat" and module_more("/_site/@riya", "GET") == "social" and module_more("/loops/x/leave", "POST") is None


def test_a_side_that_is_off_sends_nothing_to_a_phone(client, admin, riya):
    from app.db import SessionLocal
    from app import models as M, push
    uid = client.get("/me", headers=riya).json()["id"]
    def why(kind, module):
        with SessionLocal() as db: return push._gate(db, db.get(M.User, uid), uid, kind, "t", "b", {}, module, None, [])[0]
    put(client, admin, "hush", False); assert why("message", "chat") == why("call", None) == "module_off" and why("safety", "chat") != "module_off" and why("payment", "chat") != "module_off" and why("comment", "social") != "module_off"
    put(client, admin, "hush", True); put(client, admin, "glow", False); assert why("comment", "social") == "module_off" and why("message", "chat") != "module_off" and why("payment", "social") != "module_off"


def test_search_finds_people_but_nothing_of_a_side_that_is_off(client, admin, riya):
    me = client.get("/me", headers=riya).json()
    r = client.post("/posts", headers=riya, json={"text": "zebracrossing #zebracrossing", "kind": "thought"}); assert r.status_code in (200, 201), r.text
    posts = lambda: (client.get("/search?q=zebracrossing", headers=riya).json()["posts"], client.get("/search/v2?q=zebracrossing", headers=riya).json().get("posts") or [],
                     [x for x in client.get("/search/v3?q=zebracrossing", headers=riya).json()["results"] if x.get("type", x.get("kind")) in ("posts", "post", "tags", "tag")],
                     client.get("/search/suggest?q=zebra", headers=riya).json())
    assert any(posts()), "the post is found while Glow is on"
    put(client, admin, "glow", False)
    assert [len(x) for x in posts()] == [0, 0, 0, 0]
    assert client.get("/search/v2?q=a&type=people", headers=riya).status_code == 200 and me["id"]
    put(client, admin, "glow", True); assert any(posts())


def test_add_ons_go_off_with_their_side_and_the_safety_ones_stay(client, admin, riya):
    ad = lambda: client.get("/app-config", headers=riya).json()["addons"]
    before = ad(); put(client, admin, "hush", False); off = ad()
    assert {k for k, v in off["hush"].items() if v is True} <= {"emergencyCard", "safeArrival", "silentCheck", "checkInCircle"} and off["hush"].get("emergencyCard") == before["hush"].get("emergencyCard")
    assert off["glow"] == before["glow"]
    put(client, admin, "hush", True); assert ad() == before


def test_notices_of_a_side_that_is_off_wait_and_account_notices_stay(client, admin, riya):
    from app import models as M
    from app.db import SessionLocal
    uid = client.get("/me", headers=riya).json()["id"]; db = SessionLocal()
    db.add_all([M.Notice(user_id=uid, kind=k, module=m, title=f"sides {k}") for k, m in (("message", "chat"), ("like", "social"), ("mention", "social"), ("security", "social"))]); db.commit(); db.close()
    seen = lambda: {n["title"] for n in client.get("/notices?limit=100", headers=riya).json()["items"] if n["title"].startswith("sides ")}
    assert seen() == {"sides message", "sides like", "sides mention", "sides security"}
    put(client, admin, "hush", False); assert seen() == {"sides like", "sides mention", "sides security"}
    put(client, admin, "hush", True); put(client, admin, "glow", False); assert seen() == {"sides message", "sides security"}
    put(client, admin, "glow", True); assert len(seen()) == 4


def test_the_public_website_is_told_which_products_are_off(client, admin, monkeypatch):
    """Owner 14 Dec: what is off is not shown. GET /web-properties names the products that are off; the website leaves out their pages, cards and links."""
    from app.config_resolver import BASE
    monkeypatch.setitem(BASE["features"], "adsManager", True)
    assert client.put("/admin/web-properties/landing", headers=admin, json={"url": "https://www.loopvib.example/", "enabled": True, **WHY}).status_code == 200
    off = lambda: next(p for p in client.get("/web-properties").json() if p["key"] == "landing").get("modulesOff", [])
    for k in ("adsApp", "rji"): put(client, admin, k, False)
    own = {"search", "compare", "press", "status", "accessibility", "stories", "partners", "enterprise"}      # pages with a switch of their own, all OFF: their addresses answer "not found"
    assert set(off()) == {"raji", "myDay", "ads", "adsApp", "adsWeb", "statePages"} | own              # Glow and Hush are on; next phase 57 is OFF
    monkeypatch.setitem(BASE["features"], "statePages", True); assert "statePages" not in off()
    assert put(client, admin, "rji", True).json()["on"] and "raji" not in off()
    assert put(client, admin, "adsApp", True).json()["on"]; assert "adsApp" not in off() and "ads" not in off() and "adsWeb" in off()
    for key, name in (("hush", "hush"), ("glow", "glow")):
        put(client, admin, key, False); assert name in off()
        put(client, admin, key, True); assert name not in off()
    assert client.put("/admin/web-properties/landing", headers=admin, json={"enabled": False, **WHY}).status_code == 200
    assert all(p["key"] != "landing" for p in client.get("/web-properties").json())


def test_only_the_website_left_on(client, admin, riya):
    """Owner 16 Dec: everything else may be off and the public website stays, without naming what is off."""
    assert client.put("/admin/web-properties/landing", headers=admin, json={"url": "https://only-site.example", "enabled": False, **WHY}).status_code == 200
    keys = ["adsApp", "adsWeb", "webApp", "hush", "glow", "rji"]; before = rows(client, admin)
    try:
        assert put(client, admin, "landing", True).json()["on"] is True
        for k in keys: assert put(client, admin, k, False).json()["on"] is False, k
        assert [k for k, r in rows(client, admin).items() if r["on"]] == ["landing"]
        seen = client.get("/web-properties").json(); assert [p["key"] for p in seen] == ["landing"]
        assert {"glow", "hush", "raji", "ads"} <= set(seen[0].get("modulesOff") or [])
        assert client.get("/feed", headers=riya).status_code == client.get("/conv", headers=riya).status_code == 503
        assert client.get("/rji/settings", headers=riya).status_code == 404
        assert client.get("/me", headers=riya).status_code == client.get("/me/export", headers=riya).status_code == 200      # a person's own data stays in reach
    finally:
        for k in ("hush", "glow", "adsApp"): put(client, admin, k, before[k]["on"])
        put(client, admin, "landing", False)
