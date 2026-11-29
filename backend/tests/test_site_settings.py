"""Mission Control → Website: master switch, section switches, display switches, rollback, and the redesigned post page."""
from tests.test_v6 import u  # noqa: F401


def put(client, admin, **b):
    r = client.put("/admin/site/settings", headers=admin, json=b); assert r.status_code == 200, r.text; return r.json()


def test_site_off_shows_only_maintenance(client, admin, riya):
    p = client.post("/posts", headers=riya, json={"kind": "thought", "text": "public chai"}).json()
    assert client.get(f"/_site/p/{p['id']}").status_code == 200
    put(client, admin, enabled=False, message="Back at 6 pm")
    for path in ("/_site/", "/_site/glow", "/_site/help", f"/_site/p/{p['id']}", "/_site/@riya.makes", "/_site/search?q=riya", "/_site/sitemap.xml", "/_site/robots.txt"):
        r = client.get(path); assert r.status_code == 503, path
        assert "Back at 6 pm" in r.text and "public chai" not in r.text and "Search creators" not in r.text and "/glow" not in r.text, path
        assert r.headers["cache-control"] == "no-store"
    # Play Store deletion page + legal stay while keepLegal is on; app-link files always
    assert client.get("/_site/delete-account").status_code == 200
    assert client.get("/_site/.well-known/assetlinks.json").status_code == 200
    put(client, admin, keepLegal=False)
    assert client.get("/_site/delete-account").status_code == 503
    put(client, admin, enabled=True, keepLegal=True)
    assert client.get(f"/_site/p/{p['id']}").status_code == 200


def test_section_switch_hides_route_and_links(client, admin, riya):
    p = client.post("/posts", headers=riya, json={"kind": "thought", "text": "tagged #chai"}).json()
    put(client, admin, sections={"hush": False, "search": False, "profiles": False})
    assert client.get("/_site/hush").status_code == 404
    assert client.get("/_site/search?q=x").status_code == 404
    assert client.get("/_site/@riya.makes").status_code == 404
    h = client.get(f"/_site/p/{p['id']}").text
    assert '/hush"' not in h and 'role="search"' not in h and "/@riya.makes" not in h and "/glow" in h
    assert "/hush" not in client.get("/_site/sitemap.xml").text
    put(client, admin, sections={"hush": True, "search": True, "profiles": True})
    assert client.get("/_site/hush").status_code == 200


def test_post_page_player_share_report_and_display_switches(client, admin, riya):
    client.post("/posts", headers=riya, json={"kind": "thought", "text": "older drop"})
    p = client.post("/posts", headers=riya, json={"kind": "thought", "text": "new drop"}).json()
    h = client.get(f"/_site/p/{p['id']}").text
    assert "wa.me/?text=" in h and f"/p/{p['id']}" in h and "Report" in h and "reactions" in h and "Up next" in h and "older drop" in h
    put(client, admin, show={"counts": False, "share": False, "related": False, "report": False})
    h = client.get(f"/_site/p/{p['id']}").text
    assert "wa.me" not in h and "reactions" not in h and "Up next" not in h and "support@dendo.store" not in h


def test_validation_perms_audit_and_rollback(client, admin, riya):
    assert client.put("/admin/site/settings", headers=riya, json={"enabled": False}).status_code == 403
    assert client.put("/admin/site/settings", headers=admin, json={"enabled": "no"}).status_code == 400
    assert client.put("/admin/site/settings", headers=admin, json={"sections": {"nope": True}}).status_code == 400
    assert client.put("/admin/site/settings", headers=admin, json={"bogus": 1}).status_code == 400
    put(client, admin, enabled=False)
    v = client.post("/admin/site/rollback", headers=admin).json()
    assert v["enabled"] is True and client.get("/_site/").status_code == 200
    log = client.get("/admin/audit", headers=admin)
    assert log.status_code != 200 or "site.settings" in log.text


def test_v2_discovery_pages_start_off_then_admin_turns_on(client, admin, riya, monkeypatch):
    from app import config_resolver as R
    real = R.resolve
    def with_mood(db, u, **kw):
        r = real(db, u, **kw); return {**r, "features": {**r.get("features", {}), "moodDiscovery": mood_on[0]}}
    mood_on = [True]; monkeypatch.setattr(R, "resolve", with_mood)
    client.put("/me/seo", headers=riya, json={"indexProfile": True})
    client.post("/posts", headers=riya, json={"kind": "thought", "text": "public chai explore"})
    for path in ("/_site/explore", "/_site/local", "/_site/creators"):
        assert client.get(path).status_code == 404, path                           # new features default OFF (V2 §0.3)
    assert "/explore" not in client.get("/_site/").text
    put(client, admin, sections={"explore": True, "local": True, "creators": True, "mood": True})
    h = client.get("/_site/explore").text
    assert "public chai explore" in h and "Choose a mood" in h and "/explore" in client.get("/_site/").text
    assert client.get("/_site/local").status_code == 200
    assert "/@riya.makes" in client.get("/_site/creators").text
    mood_on[0] = False                                                              # feature key is the master (#351)
    assert "Choose a mood" not in client.get("/_site/explore").text
    mood_on[0] = True; put(client, admin, sections={"mood": False})                 # Website section is the web surface
    assert "Choose a mood" not in client.get("/_site/explore").text


def test_profile_and_search_redesign(client, admin, riya):
    client.put("/me/seo", headers=riya, json={"indexProfile": True})
    client.post("/posts", headers=riya, json={"kind": "thought", "text": "masala chai notes"})
    h = client.get("/_site/@riya.makes").text
    assert "masala chai notes" in h and ">Videos<" in h and ">About<" in h and ">Flicks<" not in h and " ✓" not in h   # Shorts tab only when switched on
    assert "masala chai notes" not in client.get("/_site/@riya.makes?tab=videos").text
    assert "masala chai notes" in client.get("/_site/@riya.makes?tab=posts").text
    a = client.get("/_site/@riya.makes?tab=about").text
    assert "Link to this channel" in a and "Report profile" in a and "Joined" in a
    s = client.get("/_site/search?q=chai&tab=drops&sort=latest").text
    assert "masala chai notes" in s and "<h2>Creators</h2>" not in s and 'value="chai"' in s
    assert client.get("/_site/search?q=chai&tab=bogus").status_code == 422
    assert "at least 2 letters" in client.get("/_site/search").text
    put(client, admin, show={"share": False, "report": False})
    h = client.get("/_site/@riya.makes?tab=about").text
    assert "Link to this channel" not in h and "Report profile" not in h


def test_discovery_shelves_only_show_opted_in_creators(client, admin, riya):
    from app.db import SessionLocal
    from app import models as M
    db = SessionLocal(); x = db.get(M.User, "usr_riya"); x.city = "Hosur"; db.commit(); db.close()
    client.post("/posts", headers=riya, json={"kind": "thought", "text": "quiet local drop"})
    put(client, admin, sections={"explore": True, "local": True})
    assert "quiet local drop" not in client.get("/_site/local").text           # not opted in → not on any shelf
    assert "Hosur" not in client.get("/_site/local").text
    assert "quiet local drop" not in client.get("/_site/explore").text
    client.put("/me/seo", headers=riya, json={"indexProfile": True})
    assert "quiet local drop" in client.get("/_site/local").text and "quiet local drop" in client.get("/_site/explore").text


def test_designs_and_help_rules(client, admin):
    v = client.get("/admin/site/settings", headers=admin).json()
    assert v["theme"] == "loop" and len(v["themes"]) >= 12
    h = client.get("/_site/").text
    assert "--b:#5B4CF5" in h and "var(--b)" in h and "#1B2A7A" not in h.split("</style>")[0].split(":root")[1][:60]
    assert client.put("/admin/site/settings", headers=admin, json={"theme": "nope"}).status_code == 400
    put(client, admin, theme="saffron"); assert "--b:#B45309" in client.get("/_site/").text
    assert "do and don't" not in client.get("/_site/help").text                              # starts off
    put(client, admin, show={"helpRules": True})
    h = client.get("/_site/help").text
    assert "Posting on VibeLoop: do and don't" in h and "9:16" in h and "50 MB" in h


def test_web_views_join_the_app_counter_once_per_visitor_per_day(client, admin, riya):
    p = client.post("/posts", headers=riya, json={"kind": "thought", "text": "counted on the web"}).json()
    ua = {"User-Agent": "Mozilla/5.0 (Linux; Android 14) Chrome/130 Mobile"}
    client.get(f"/_site/p/{p['id']}", headers=ua)
    w = client.get(f"/posts/{p['id']}/web-views", headers=riya).json()
    assert w["webViews"] == 0 and w["enabled"] is False                                         # switch starts OFF
    put(client, admin, show={"webViews": True})
    for _ in range(3): client.get(f"/_site/p/{p['id']}", headers=ua)                               # same visitor → once
    client.get(f"/_site/p/{p['id']}", headers={"User-Agent": "Googlebot/2.1"})                    # bots never count
    client.get(f"/_site/p/{p['id']}", headers={"User-Agent": "WhatsApp/2.23"})                    # link previews never count
    v = client.get(f"/posts/{p['id']}/web-views", headers=riya).json()
    assert v["webViews"] == 1 and v["views"] >= 1 and v["enabled"] is True
    assert client.get(f"/posts/{p['id']}/web-views", headers=admin).status_code == 404            # only the creator
    assert "1 view" in client.get(f"/_site/p/{p['id']}", headers=ua).text


def test_media_links_point_at_the_api_when_site_has_its_own_host(client, riya, monkeypatch):
    import app.config as C
    monkeypatch.setattr(C, "PUBLIC_API_URL", "https://api-staging.example")
    monkeypatch.setenv("SITE_URL", "https://site-staging.example")
    from app.db import SessionLocal
    from app import models as M
    p = client.post("/posts", headers=riya, json={"kind": "thought", "text": "with photo"}).json()
    db = SessionLocal(); x = db.get(M.Post, p["id"]); x.media_url = "/media/abc.jpg"; x.media_kind = "image"; db.commit(); db.close()
    h = client.get(f"/_site/p/{p['id']}").text
    assert 'src="https://api-staging.example/media/abc.jpg"' in h and 'href="https://site-staging.example/@riya.makes"' in h
    assert "noindex" in h                                                                          # staging stays noindex


def test_shorts_split_by_measured_length(client, admin, riya):
    from app.db import SessionLocal
    from app import models as M
    client.put("/me/seo", headers=riya, json={"indexProfile": True})
    ids = []
    for text, sec in (("quick short clip", 20), ("long cooking video", 600)):
        p = client.post("/posts", headers=riya, json={"kind": "thought", "text": text}).json(); ids.append(p["id"])
        db = SessionLocal(); mid = "m" + p["id"][-10:]
        db.add(M.MediaFile(id=mid, owner_id="usr_riya", mime="video/mp4", size=1, kind="video", duration_sec=sec))
        x = db.get(M.Post, p["id"]); x.media_url = f"/media/{mid}.mp4"; x.media_kind = "video"; db.commit(); db.close()
    put(client, admin, sections={"explore": True})
    h = client.get("/_site/").text
    assert "10:00" in h and "aria-label='Flicks'" not in h                                       # Shorts shelf starts OFF
    put(client, admin, sections={"shorts": True})
    h = client.get("/_site/").text
    assert "aria-label='Flicks'" in h and "quick short clip" in h
    s = client.get("/_site/@riya.makes?tab=shorts").text; v = client.get("/_site/@riya.makes?tab=videos").text
    assert "quick short clip" in s and "long cooking video" not in s and "long cooking video" in v and "quick short clip" not in v
