"""Glow or Hush switched off by the admin: every part of that side is refused, the other side and the ways out keep working."""
import pytest
from app import config
from app.middleware import MODULE_MORE, module_more


@pytest.fixture(autouse=True)
def _no_cache(monkeypatch): monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0)


def put(c, admin, key, on): assert c.put(f"/admin/main-switches/{key}", headers=admin, json={"on": on, "reason": "main switch check"}).status_code == 200


HUSH, GLOW = ("/conv", "/friends", "/status", "/towns", "/calls", "/channels", "/sealed-sender/key"), ("/feed", "/premieres", "/trends", "/blinks/suggested", "/discovery/options")


@pytest.mark.parametrize("key, closed, open_", [("hush", HUSH, GLOW), ("glow", GLOW, HUSH)])
def test_one_side_off(client, admin, riya, key, closed, open_):
    get = lambda p: client.get(p, headers=riya).status_code
    before = {p: get(p) for p in (*closed, *open_)}
    put(client, admin, key, False)
    assert {p: get(p) for p in closed} == {p: 503 for p in closed}
    assert {p: get(p) for p in open_} == {p: before[p] for p in open_}      # the other side answers exactly as before
    for p in ("/me", "/me/export", "/notices", "/me/privacy/dashboard", "/status/public"): assert get(p) == 200, p
    put(client, admin, key, True)
    assert {p: get(p) for p in before} == before


def test_ways_out_and_every_listed_path_is_real():
    for m, p in (("POST", "/loop-sessions/x/leave"), ("POST", "/live/x/end"), ("POST", "/hush-business/x/consent"), ("DELETE", "/status/x"), ("DELETE", "/channels/x/subscribe"), ("POST", "/channels/x/mute")): assert module_more(p, m) is None, p
    assert module_more("/calls/links", "POST") == "chat" and module_more("/loops", "POST") == "social" and module_more("/statuses", "GET") is None
    from app.main import app
    def walk(rs):
        for r in rs:
            if hasattr(r, "endpoint"): yield r.path
            elif hasattr(r, "original_router"): yield from walk(r.original_router.routes)
            elif hasattr(r, "routes"): yield from walk(r.routes)
    paths = set(walk(app.routes))
    for pre in (x for v in MODULE_MORE.values() for x in v): assert any(p == pre or p.startswith(pre + "/") for p in paths), pre


def test_search_and_extras_follow_their_side(client, admin, riya):
    word = "zebrafish"; assert client.post("/posts", headers=riya, json={"kind": "thought", "text": f"{word} morning #zebrafish"}).status_code == 200
    asks = (f"/search?q={word}", f"/search/v2?q={word}", f"/search/v3?q={word}", "/search/suggest?q=zebra")
    def seen():
        client.delete("/me/search-history", headers=riya)
        return [word in client.get(a, headers=riya).text.replace(f'"q":"{word}"', "").replace(f'"normalized":"{word}"', "") for a in asks]
    extras = lambda side: client.get("/app-config", headers=riya).json()["addons"][side]      # noqa: E731
    assert any(seen()); put(client, admin, "glow", False); assert not any(seen()); assert not any(v is True for v in extras("glow").values()); assert any(v is True for v in extras("hush").values())
    assert client.get("/search/v2?q=aanya&type=people", headers=riya).status_code == 200      # people are always found
    put(client, admin, "glow", True); assert any(seen())
    put(client, admin, "hush", False); assert {k for k, v in extras("hush").items() if v is True} <= {"safeArrival", "checkInCircle", "emergencyCard", "silentCheck"}; put(client, admin, "hush", True)


def test_hush_off_also_stops_live_frames(client, admin, riya):
    from app import realtime as RT
    uid = client.get("/me", headers=riya).json()["id"]; put(client, admin, "hush", False)
    assert RT.handle(uid, {"type": "typing", "convId": "c", "on": True})["message"] == RT.handle(uid, {"type": "call.invite"})["message"] == "Hush is switched off right now"
    assert "switched off" not in str(RT.handle(uid, {"type": "call.end", "callId": "x"}))      # a running call can always be ended
    put(client, admin, "hush", True)


def test_what_a_person_put_in_glow_closes_the_person_stays():
    assert module_more("/users/u1/posts", "GET") == "social" and module_more("/users/u1", "GET") is None and module_more("/safe-circle", "GET") is None
    assert [module_more(p, m) for p, m in (("/me/blocked", "GET"), ("/me/earnings", "GET"), ("/speakup", "POST"), ("/keys", "POST"), ("/me/highlights/h1", "DELETE"))] == [None] * 5


def test_public_website_follows_its_side(client, admin, riya):
    """Profiles, posts, search, embeds and the sitemap of the public website close with Glow; the Hush page closes with Hush."""
    from app.cache import cache
    from app.site_settings import CACHE_KEY
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "public page check"}).json()["id"]
    h = client.get("/me", headers=riya).json()["handle"].lstrip("@"); cache.delete(CACHE_KEY)
    glow, hush = ("/glow", f"/@{h}", f"/p/{pid}", "/search?q=public"), ("/hush",)
    got = lambda ps: {p: client.get("/_site" + p).status_code for p in ps}; smap = lambda: client.get("/_site/sitemap.xml").text
    was = got((*glow, *hush)); assert was["/glow"] == was["/hush"] == was["/search?q=public"] == 200 and "/glow<" in smap()
    put(client, admin, "glow", False)
    assert set(got(glow).values()) <= {404, 503} and got(hush) == {"/hush": 200}
    m = smap(); assert "/glow<" not in m and "/@" not in m and "/p/" not in m and "/hush<" in m
    assert '/glow"' not in client.get("/_site/").text and client.get("/_site/legal/privacy").status_code in (200, 404)
    put(client, admin, "glow", True); put(client, admin, "hush", False)
    assert got(hush) == {"/hush": 404} and "/hush<" not in smap() and got(("/glow",)) == {"/glow": 200}
    put(client, admin, "hush", True); assert got((*glow, *hush)) == was
