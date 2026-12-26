"""C/79: banner, links and search details of each website."""
from app import models as M
from app.site_look import EMPTY

def put(client, h, site="pages", was=EMPTY, **b): return client.put(f"/admin/site-look/{site}", headers=h, json={**EMPTY, **b, "was": was, "reason": "festival week"})

def test_the_pages_show_it_and_go_back(client, admin, riya):
    home = lambda: client.get("/_site/").text; before = home()  # noqa: E731
    assert put(client, riya).status_code == 403 and client.get("/admin/site-look", headers=riya).status_code == 403 and put(client, admin, "nosuch").status_code == 404
    new = {"banner": {"text": "Diwali <b>offers</b>", "link": "/help", "until": None}, "header": [{"text": "Jobs", "link": "https://jobs.example.com/all"}],
           "footer": [{"text": "Press", "link": "/about"}], "note": "Made with care", "title": "LoopVib for India", "description": "Share & talk"}
    r = put(client, admin, **new); assert r.status_code == 200, r.text
    h = home(); assert "Diwali &lt;b&gt;offers" in h and "<b>offers" not in h and 'href="https://jobs.example.com/all">Jobs' in h and '/_site/about">Press' in h
    assert "<title>LoopVib for India</title>" in h and 'content="Share &amp; talk"' in h and "Dharmapuri" in h
    # the Privacy link shows only once staff publish that page (public_site.legal_live; tests/test_c1_fixes.py), so it isn't asked here
    assert "<title>LoopVib for India</title>" not in client.get("/_site/help").text      # the title is the home page's only
    assert put(client, admin, note="late").status_code == 409      # it was changed since
    assert put(client, admin, was=r.json()).status_code == 200 and home() == before

def test_a_banner_ends_and_bad_links_are_refused(client, admin):
    for bad in ("javascript:alert(1)", "http://example.com", "//example.com", "/\\example.com", "https://user@example.com/", "https://example.com:8443/", 'https://example.com/"x'):
        assert put(client, admin, footer=[{"text": "x", "link": bad}]).status_code == 422, bad
    r = put(client, admin, hideFromSearch=True); assert "<loc>" not in client.get("/_site/sitemap.xml").text and put(client, admin, was=r.json()).status_code == 200 and "<loc>" in client.get("/_site/sitemap.xml").text
    assert "hideFromSearch: False → True" in client.get("/admin/audit", headers=admin).text
    r = put(client, admin, banner={"text": "Old news", "link": "", "until": M.now_ms() - 1}); assert r.status_code == 200 and "Old news" not in client.get("/_site/").text
    assert put(client, admin, was=r.json()).status_code == 200

def test_a_website_reads_its_own(client, admin):
    url = "https://www.look-test.in/"
    for b in ({"url": url, "enabled": True, "reason": "look test"},): assert client.put("/admin/web-properties/landing", headers=admin, json=b).status_code == 200
    mine = lambda: next(p for p in client.get("/web-properties").json() if p["key"] == "landing")  # noqa: E731
    assert "look" not in mine(); r = put(client, admin, "landing", hideFromSearch=True); assert mine()["look"]["hideFromSearch"] is True
    assert client.get("/admin/site-look", headers=admin).json()["pages"] == EMPTY      # only its own
    assert put(client, admin, "landing", was=r.json()).status_code == 200; client.put("/admin/web-properties/landing", headers=admin, json={"enabled": False, "reason": "look test"})


def test_landing_pages_can_be_hidden_and_only_there(client, admin):
    """R160: staff hide a page of the landing website; legal, safety and sign-in pages can't be named, and other websites have none."""
    assert put(client, admin, "pages", hidePages=["features"]).status_code == 422
    for bad in (["privacy"], ["login"], ["safety"], ["delete-account"]): assert put(client, admin, "landing", hidePages=bad).status_code == 422, bad
    r = put(client, admin, "landing", hidePages=["features", "products"]); assert r.status_code == 200, r.text
    assert client.get("/admin/site-look", headers=admin).json()["landing"]["hidePages"] == ["features", "products"]
    assert put(client, admin, "landing", was=r.json()).status_code == 200


def test_landing_text_from_admin(client, admin):
    """B30 (hardcoded audit): the landing's own words come from admin; empty = as built; plain text only; landing only."""
    cur = client.get("/admin/site-look", headers=admin).json()
    was = cur["landing"]
    body = {**was, "texts": {"home.heroLead": "  Two sides,\n one app. ", "home.ecoTitle": ""}, "features": {"glow": {"tagline": "Be seen", "summary": ""}, "x-y": {"tagline": "", "summary": ""}},
            "hideFeatures": ["hoods", "hoods"], "stepFeatures": ["lift", "lift"], "was": was, "reason": "landing words test"}
    r = client.put("/admin/site-look/landing", headers=admin, json=body); assert r.status_code == 200, r.text
    got = r.json(); assert got["texts"] == {"home.heroLead": "Two sides, one app."} and got["features"] == {"glow": {"tagline": "Be seen", "summary": ""}} and got["hideFeatures"] == ["hoods"] and got["stepFeatures"] == ["lift"]
    assert client.put("/admin/site-look/landing", headers=admin, json={**body, "was": got, "texts": {"home.nope": "x"}}).status_code == 422      # unknown key
    assert client.put("/admin/site-look/landing", headers=admin, json={**body, "was": got, "texts": {"home.heroLead": "<b>x</b>"}}).status_code == 422      # plain text only
    assert client.put("/admin/site-look/pages", headers=admin, json={**cur["pages"], "texts": {"home.heroLead": "x"}, "was": cur["pages"], "reason": "landing words test"}).status_code == 422
    land = next((p for p in client.get("/web-properties").json() if p["key"] == "landing"), None)      # listed only while the landing property is live
    if land is not None: assert land["look"]["texts"]["home.heroLead"] == "Two sides, one app."


def test_store_links_only_official_and_only_on_landing(client, admin):
    """Owner 13 Dec: the landing website links to the app stores only once staff saved the official address."""
    assert client.get("/admin/site-look", headers=admin).json()["landing"]["stores"] == {"play": "", "appStore": ""}
    for bad in ("http://play.google.com/store/apps/details?id=x", "https://play.google.com.evil.in/x", "https://evil.in/", "javascript:alert(1)"):
        assert put(client, admin, "landing", stores={"play": bad, "appStore": ""}).status_code == 422, bad
    assert put(client, admin, "landing", stores={"play": "", "appStore": "https://play.google.com/store/apps/details?id=x"}).status_code == 422
    ok = {"play": "https://play.google.com/store/apps/details?id=in.vibeloop.app", "appStore": "https://apps.apple.com/in/app/vibeloop/id1"}
    assert put(client, admin, "pages", stores=ok).status_code == 422
    r = put(client, admin, "landing", stores=ok); assert r.status_code == 200, r.text
    assert client.get("/admin/site-look", headers=admin).json()["landing"]["stores"] == ok


def test_reviewed_language_words(client, admin, monkeypatch):
    """UX gap 35 (landingLanguages / webLanguages, OFF): staff type a native speaker's words; the websites get them only while the switch is on."""
    from app.config_resolver import BASE
    from app.cache import cache
    cur = client.get("/admin/site-look", headers=admin).json()
    land = {"texts": {"languages.reviewed": "ta", "ta:home.heroTitle": "ஒரு ஆப், இரண்டு பக்கம்", "home.heroTitle": "Two sides"}}
    r = put(client, admin, "landing", was=cur["landing"], **land); assert r.status_code == 200, r.text
    for bad in ({"languages.reviewed": "ta,xx"}, {"fr:home.heroTitle": "x"}, {"ta:home.nope": "x"}, {"ta:web.signOut": "x"}):
        assert put(client, admin, "landing", was=r.json(), texts=bad).status_code == 422, bad      # only listed codes and keys; web words belong to the Ads Manager
    ads = put(client, admin, "adsPortal", was=cur["adsPortal"], texts={"languages.reviewed": "hi", "hi:web.nav.campaigns": "कैंपेन", "hi:brand.maker": "LoopVib का"}); assert ads.status_code == 200, ads.text
    assert put(client, admin, "adsPortal", was=ads.json(), texts={"web.signOut": "Leave"}).status_code == 422      # English stays as built
    assert put(client, admin, "adsPortal", was=ads.json(), texts={"hi:home.heroTitle": "x"}).status_code == 422      # landing words stay on the landing
    from app.site_look import shown
    from app.db import SessionLocal
    with SessionLocal() as db:
        cache.clear(); assert shown(db, "landing")["texts"] == {"home.heroTitle": "Two sides"} and shown(db, "adsPortal") is None      # OFF: English only, as today
        monkeypatch.setitem(BASE["features"], "landingLanguages", True); monkeypatch.setitem(BASE["features"], "webLanguages", True); cache.clear()
        assert shown(db, "landing")["texts"]["ta:home.heroTitle"] == "ஒரு ஆப், இரண்டு பக்கம்" and shown(db, "adsPortal")["texts"]["hi:web.nav.campaigns"] == "कैंपेन"
    cache.clear(); assert put(client, admin, "landing", was=r.json()).status_code == 200 and put(client, admin, "adsPortal", was=ads.json()).status_code == 200


def test_creator_stories_keep_their_lines_and_show_only_with_their_switch(client, admin, monkeypatch):
    """landingStories (OFF): one story on a line. They could not be saved before (26 Dec)."""
    from app import web_properties as W
    from app.cache import cache
    from app.config_resolver import BASE
    monkeypatch.setattr(W, "state", lambda db: {"landing": {"key": "landing", "label": "Website", "url": "https://vibeloop.example", "enabled": True}})
    typed = "Riya |  I post my drawings  here.\n\n | \nArjun | My shop | since 2019"; clean = "Riya | I post my drawings here.\nArjun | My shop / since 2019"
    r = put(client, admin, "landing", texts={"stories": typed}); assert r.status_code == 200, r.text; assert r.json()["texts"] == {"stories": clean}
    site = lambda: next(p for p in client.get("/web-properties").json() if p["key"] == "landing")      # noqa: E731
    cache.clear(); assert not ((site().get("look") or {}).get("texts") or {}).get("stories") and "stories" in site()["modulesOff"]      # typed in, but nobody sees them yet
    monkeypatch.setitem(BASE["features"], "landingStories", True); cache.clear(); assert site()["look"]["texts"]["stories"] == clean and "stories" not in (site().get("modulesOff") or [])
    for bad in ("Only words", "Riya | ", "Riya | <b>x</b>", "Riya | " + "x" * 800, "\n".join(f"P{i} | hello" for i in range(31))): assert put(client, admin, "landing", was=r.json(), texts={"stories": bad}).status_code == 422, bad[:20]
    assert put(client, admin, "pages", texts={"stories": clean}).status_code == 422; assert put(client, admin, "landing", was=r.json()).status_code == 200
