"""Public website: SEO/GEO markup, staging noindex, privacy gates for profiles/posts, sitemap, robots, llms.txt."""
import json, re
from urllib.parse import urlparse
from app.db import SessionLocal
from app import models as M
from tests.test_v6 import u  # noqa: F401


def ld(html):
    return [json.loads(x) for x in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)]


def test_home_has_seo_geo_markup_and_staging_noindex(client):
    r = client.get("/_site/")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    h = r.text
    assert '<link rel="canonical"' in h and 'property="og:image"' in h and 'name="twitter:card"' in h and 'lang="en-IN"' in h
    types = {x["@type"] for x in ld(h)}
    assert {"Organization", "WebSite", "MobileApplication", "FAQPage"} <= types
    assert "Dharmapuri" in h and "noindex" in h and r.headers.get("x-robots-tag", "").startswith("noindex")      # SITE_INDEX unset = staging
    assert client.get("/_site/robots.txt").text.strip().endswith("Disallow: /")
    for p in ("/_site/glow", "/_site/hush", "/_site/features", "/_site/safety", "/_site/about", "/_site/help", "/_site/llms.txt", "/_site/manifest.webmanifest", "/_site/og.png"):
        assert client.get(p).status_code == 200, p


def test_words_of_people_cannot_open_a_script_in_the_data_block():
    from app.public_site import _ld
    said = "<!--<script> </script> hi"; block = _ld({"a": said})
    assert ld(block) == [{"a": said}] and "<" not in block.split(">", 1)[1].rsplit("</script>", 1)[0]      # "<!--<script>" left the rest of the page blank


def test_indexable_production_robots_sitemap(client, riya, monkeypatch):
    monkeypatch.setenv("SITE_INDEX", "1"); monkeypatch.setenv("SITE_URL", "https://vibeloop.example")
    rb = client.get("/_site/robots.txt").text
    assert "User-agent: OAI-SearchBot\nAllow: /" in rb and "User-agent: GPTBot\nDisallow: /" in rb and "Sitemap: https://vibeloop.example/sitemap.xml" in rb
    monkeypatch.setenv("AI_TRAINING", "allow"); assert "User-agent: GPTBot\nAllow: /" in client.get("/_site/robots.txt").text
    sm = client.get("/_site/sitemap.xml").text
    assert "https://vibeloop.example/features" in sm and "/@riya.makes" not in sm                               # not opted in yet
    assert client.put("/me/seo", headers=riya, json={"indexProfile": True}).json()["indexProfile"] is True
    p = client.post("/posts", headers=riya, json={"kind": "thought", "text": "public chai thoughts #tea"}).json()
    sm = client.get("/_site/sitemap.xml").text
    assert "/@riya.makes" in sm and f"/p/{p['id']}" in sm
    h = client.get("/_site/@riya.makes").text
    assert "index,follow" in h and any(x["@type"] == "ProfilePage" for x in ld(h))
    h = client.get(f"/_site/p/{p['id']}").text
    assert any(x["@type"] == "SocialMediaPosting" for x in ld(h)) and "public chai thoughts" in h


def test_privacy_gates(client, riya, monkeypatch):
    monkeypatch.setenv("SITE_INDEX", "1")
    q = client.post("/posts", headers=riya, json={"kind": "thought", "text": "only my circle", "audience": "quiet"}).json()
    assert client.get(f"/_site/p/{q['id']}").status_code == 404                                                # non-public post
    h = client.get("/_site/@riya.makes").text; assert "noindex" in h and "only my circle" not in h             # public but not opted in
    db = SessionLocal(); x = db.get(M.User, "usr_riya"); x.profile = {**(x.profile or {}), "teen": True}; db.commit(); db.close()
    assert client.get("/_site/@riya.makes").status_code == 404
    assert client.put("/me/seo", headers=riya, json={"indexProfile": True}).status_code == 403
    db = SessionLocal(); x = db.get(M.User, "usr_riya"); x.profile = {**(x.profile or {}), "teen": False, "social_private": True}; db.commit(); db.close()
    assert client.get("/_site/@riya.makes").status_code == 404
    assert client.get("/_site/@nobody.here").status_code == 404


def test_search_and_escaping(client, riya, monkeypatch):
    monkeypatch.setenv("SITE_INDEX", "1")
    client.put("/me/seo", headers=riya, json={"indexProfile": True})
    client.post("/posts", headers=riya, json={"kind": "thought", "text": "<script>alert(1)</script> chai"})
    h = client.get("/_site/search?q=riya").text
    assert "/@riya.makes" in h and "noindex" in h
    h = client.get("/_site/search?q=chai").text
    assert "<script>alert(1)</script>" not in h and "&lt;script&gt;" in h
    assert "# LoopVib" in client.get("/_site/llms.txt").text


def test_marketing_pages_redirect_to_landing_when_configured(client, monkeypatch):
    monkeypatch.setenv("MARKETING_URL", "https://www.vibeloop.example")
    r = client.get("/_site/glow", follow_redirects=False)
    assert r.status_code == 301 and r.headers["location"] == "https://www.vibeloop.example/features"
    assert client.get("/_site/", follow_redirects=False).headers["location"] == "https://www.vibeloop.example/"
    assert client.get("/_site/help").status_code == 200                       # member/CMS pages stay here
    monkeypatch.setenv("SITE_INDEX", "1")
    assert "Sitemap: https://www.vibeloop.example/sitemap.xml" in client.get("/_site/robots.txt").text


def test_public_account_deletion_page(client, monkeypatch):
    """Play policy: a public web page explains how to delete the account, what goes and what is kept."""
    monkeypatch.setenv("APP_WEB_URL", "https://app.example.test")
    r = client.get("/_site/delete-account")
    assert r.status_code == 200
    h = r.text
    assert "Delete your LoopVib account" in h and "Delete account" in h and h.count("https://app.example.test/") >= 1
    assert re.search(r"<b>\d+ days</b>", h) and "What is kept" in h and "GST" in h
    assert "/delete-account" in client.get("/_site/sitemap.xml").text


def test_row1797_a_public_video_shows_its_first_frame(client, riya, monkeypatch):
    monkeypatch.setenv("SITE_INDEX", "1")
    pid = client.post("/posts", headers=riya, json={"kind": "thought", "text": "a video drop"}).json()["id"]
    db = SessionLocal(); p = db.get(M.Post, pid)
    p.media_url, p.media_kind, p.media = "/media/vid1.mp4", "video", [{"url": "/media/vid1.mp4", "kind": "video", "poster": "/media/vid1_poster.jpg"}]; db.commit(); db.close()
    h = client.get(f"/_site/p/{pid}").text
    assert 'poster="/media/vid1_poster.jpg"' in h and '"image": "/media/vid1_poster.jpg"' in h


def test_ios_universal_links_file_is_empty_until_configured(client, monkeypatch):
    monkeypatch.delenv("IOS_APP_IDS", raising=False)
    assert client.get("/_site/.well-known/apple-app-site-association").json() == {"applinks": {"details": []}}
    monkeypatch.setenv("ANDROID_SHA256", "AA:BB"); pk = lambda: [x["target"]["package_name"] for x in client.get("/_site/.well-known/assetlinks.json").json()]  # noqa: E731
    both = ["app.loopvib.mobile", "app.vibeloop.mobile"]; monkeypatch.setenv("ENV", "dev"); assert pk() == both + [f"{p}.staging" for p in both]
    monkeypatch.setenv("ENV", "prod"); assert pk() == both; monkeypatch.setenv("ENV", "dev")
    monkeypatch.setenv("IOS_APP_IDS", "ABCDE12345.app.loopvib.mobile")
    assert client.get("/_site/.well-known/apple-app-site-association").json()["applinks"]["details"][0]["appIDs"] == ["ABCDE12345.app.loopvib.mobile"]


def test_store_links_and_other_apps_come_from_app_family_admin(client):
    """Owner 15 Dec: LoopVib's own Play / App Store links set in admin show on the site; sister apps only with the section ON;
    an invite opened on Android tries the installed app first and falls back to Google Play."""
    from app.cache import cache
    from app.routes_app_family import NS
    play, ios = "https://play.google.com/store/apps/details?id=app.vibeloop.mobile", "https://apps.apple.com/in/app/loopvib/id1"
    apps = {"vibeloop": {"name": "LoopVib", "selfApp": True, "enabled": True, "android": {"url": play}, "ios": {"url": ios}},
            "ads": {"name": "Sample Ads", "tagline": "Sample tagline", "enabled": True, "web": {"url": "https://ads.example.in"}}}
    def put(on):
        with SessionLocal() as db:
            r = db.get(M.KV, (NS, "live"))
            if r: r.value = {"section": {"enabled": on}, "apps": apps}
            else: db.add(M.KV(ns=NS, key="live", value={"section": {"enabled": on}, "apps": apps}))
            db.commit()
        cache.delete("site_family")
    put(False)
    h = client.get("/_site/").text
    assert play in h and ios in h and "More from us" not in h
    put(True)
    h = client.get("/_site/").text
    assert "More from us" in h and any(urlparse(u).hostname == "ads.example.in" for u in re.findall(r'href="([^"]+)"', h))
    j = client.get("/_site/apps.json").json()
    assert j["play"] == play and j["ios"] == ios and [a["name"] for a in j["apps"]] == ["Sample Ads"]
    r = client.get("/_site/qr/abcdefghijkl", headers={"user-agent": "Mozilla/5.0 (Linux; Android 14)"})
    assert "intent://qr/abcdefghijkl#Intent;scheme=loopvib;package=app.vibeloop.mobile;S.browser_fallback_url=" in r.text and ios in r.text
    assert "loopvib://qr/abcdefghijkl" in client.get("/_site/qr/abcdefghijkl", headers={"user-agent": "iPhone"}).text
    with SessionLocal() as db: db.delete(db.get(M.KV, (NS, "live"))); db.commit()
    cache.delete("site_family")


def test_glow_videos_is_the_watch_page(client, riya):
    """/videos is not a second list: it goes to /watch. The creator page shows a video's picture."""
    r = client.get("/_site/videos", follow_redirects=False); assert r.status_code == 301 and r.headers["location"].endswith("/watch")


def test_glow_host_links_stay_on_its_own_address(client, monkeypatch):
    """GLOW_HOST: the Glow pages link to that address; every other host keeps SITE_URL. Caddy sends that host's "/" to /_site/videos."""
    import pathlib
    monkeypatch.setenv("GLOW_HOST", "glow.example.in"); monkeypatch.setenv("SITE_URL", "https://www.example.in")
    assert 'href="https://glow.example.in/' in client.get("/_site/about", headers={"host": "glow.example.in"}).text
    assert "glow.example.in" not in client.get("/_site/about").text
    for f in ("production", "staging"):
        c = (pathlib.Path(__file__).resolve().parents[2] / "deploy" / f / "Caddyfile").read_text()
        assert "{$GLOW_HOST}" in c and "rewrite @ghome /_site/watch" in c and c.count("{") == c.count("}")


def test_glow_topics_and_more_like_this(client, riya, monkeypatch):
    from app.config_resolver import BASE
    from app.cache import cache
    from app import config
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "glowWeb", True); cache.clear()
    from tests.conftest import login
    other = login(client, "u3@demo.vibeloop.app")
    ids = [client.post("/posts", headers=h, json={"kind": "thought", "text": w}).json()["id"] for h, w in ((riya, "cricket one"), (other, "cricket two"), (other, "cooking"))]
    db = SessionLocal()
    for pid, tags in zip(ids, (["cricket"], ["cricket"], ["food"])):
        p = db.get(M.Post, pid); p.media_url, p.media_kind, p.tags = f"/media/{pid}.jpg", "image", tags
        u = db.get(M.User, p.author_id); u.social = {**(u.social or {}), "privacy": {**((u.social or {}).get("privacy") or {}), "searchEngines": True}}
    db.commit(); db.close()
    w = client.get(f"/_site/p/{ids[0]}").text; assert "More like this" in w and f"/p/{ids[1]}" in w and f"/p/{ids[2]}" not in w


def test_open_in_app_switch(client, riya, monkeypatch):
    """UX gap 36 (openInApp, OFF): the shared post and profile get one button through /open/..., never cached; Android goes to the app or Google Play."""
    from app.config_resolver import BASE
    from app.cache import cache
    monkeypatch.setenv("SITE_URL", "https://vibeloop.example")
    p = client.post("/posts", headers=riya, json={"kind": "thought", "text": "open me in the app"}).json()
    assert "/open/p/" not in client.get(f"/_site/p/{p['id']}").text and client.get(f"/_site/open/p/{p['id']}").status_code == 404      # OFF: as before
    monkeypatch.setitem(BASE["features"], "openInApp", True); cache.clear()
    assert f'href="https://vibeloop.example/open/p/{p["id"]}"' in client.get(f"/_site/p/{p['id']}").text
    assert 'href="https://vibeloop.example/open/u/riya.makes"' in client.get("/_site/@riya.makes").text
    r = client.get(f"/_site/open/p/{p['id']}", headers={"user-agent": "Mozilla/5.0 (Linux; Android 14)"}, follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"].startswith(f"intent://p/{p['id']}#Intent;scheme=loopvib;package=app.vibeloop.mobile;S.browser_fallback_url=")
    assert "https%3A%2F%2Fvibeloop.example%2Fp%2F" in r.headers["location"] and r.headers["cache-control"] == "no-store"      # no store link set: back to the page
    h = client.get("/_site/open/u/riya.makes", headers={"user-agent": "Mozilla/5.0 (iPhone)"})
    assert h.status_code == 200 and 'href="loopvib://@riya.makes"' in h.text and h.headers["cache-control"] == "no-store"
    assert client.get("/_site/open/x/abc").status_code == 404 and client.get("/_site/open/p/a%20b").status_code == 404
    phone = {"user-agent": "Mozilla/5.0 (Linux; Android 14)"}      # nobody and nothing there: no way into the app for words somebody typed in a link
    assert [client.get(f"/_site/open/{x}", headers=phone, follow_redirects=False).status_code for x in ("p/no_such_post", "u/nobody.here")] == [404, 404]
    client.delete(f"/posts/{p['id']}", headers=riya); assert client.get(f"/_site/open/p/{p['id']}", headers=phone, follow_redirects=False).status_code == 404
