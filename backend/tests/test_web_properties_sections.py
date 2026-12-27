"""Landing parts on the Switch Desk (features.landing*: released, ON): GET /web-properties names those switched off as "off" on the landing entry."""
from app import config
from app.cache import cache
from app.config_resolver import BASE
from app import web_properties as W

KEYS = ("landingContact", "landingLogin", "landingSignup", "landingTour", "landingFaq", "landingOtherApps")


def test_released_parts_start_on_and_are_registered():
    from app import feature_registry as FR
    assert all(BASE["features"][k] is True for k in KEYS) and all(FR.META[k][0] == "core" for k in KEYS)
    assert set(W.LANDING_PARTS.values()) == set(KEYS)


def test_switched_off_parts_are_named(client, monkeypatch):
    from app.db import SessionLocal
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    with SessionLocal() as db: assert W.landing_off(db) == []
    for k in ("landingContact", "landingSignup"): monkeypatch.setitem(BASE["features"], k, False)
    cache.clear()
    with SessionLocal() as db: assert W.landing_off(db) == ["contact", "signup"]
    monkeypatch.setattr(W, "state", lambda db: {"landing": {"key": "landing", "label": "Website", "url": "https://vibeloop.example", "enabled": True},
                                               "web": {"key": "web", "label": "Web app", "url": "https://app.vibeloop.example", "enabled": True}})
    got = {p["key"]: p for p in client.get("/web-properties").json()}
    assert got["landing"]["off"] == ["contact", "signup"] and "off" not in got["web"]
    cache.clear()


def test_the_new_look_is_off_by_default_and_only_on_the_website(client, monkeypatch):
    """landingRing (owner 26 Dec): the website's server learns it here, and the page from /app-config; no other site wears it."""
    assert BASE["features"]["landingRing"] is True      # owner 27 Dec: ON; the admin can still switch it off
    monkeypatch.setitem(BASE["features"], "landingRing", False); cache.clear()
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    monkeypatch.setattr(W, "state", lambda db: {k: {"key": k, "label": k, "url": f"https://{k}.vibeloop.example", "enabled": True} for k in ("landing", "web")})
    assert all("ring" not in p for p in client.get("/web-properties").json())
    monkeypatch.setitem(BASE["features"], "landingRing", True); cache.clear()
    got = {p["key"]: p for p in client.get("/web-properties").json()}
    assert got["landing"]["ring"] is True and "ring" not in got["web"] and client.get("/app-config").json()["features"]["landingRing"] is True
    cache.clear()


def test_landing_skyline_is_off_by_default_and_needs_both_switches(client, monkeypatch):
    """R190: the website wears Skyline only while skyline AND landingSkyline are ON; default OFF, registered with its dependency."""
    from app.db import SessionLocal
    from app import feature_registry as FR
    assert BASE["features"]["landingSkyline"] is False and FR.META["landingSkyline"][3] == ["skyline"]
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    monkeypatch.setattr(W, "state", lambda db: {"landing": {"key": "landing", "label": "Website", "url": "https://vibeloop.example", "enabled": True},
                                               "web": {"key": "web", "label": "Web app", "url": "https://app.vibeloop.example", "enabled": True}})
    monkeypatch.setitem(BASE["features"], "skyline", True)
    assert all("skyline" not in p for p in client.get("/web-properties").json())
    monkeypatch.setitem(BASE["features"], "landingSkyline", True); cache.clear()
    got = {p["key"]: p for p in client.get("/web-properties").json()}
    assert got["landing"]["skyline"] is True and "skyline" not in got["web"]
    monkeypatch.setitem(BASE["features"], "skyline", False); cache.clear()
    with SessionLocal() as db: assert W.landing_skyline(db) is False
    cache.clear()


def test_landing_enterprise_page_is_off_by_default_and_needs_both_switches(client, monkeypatch):
    """The website's Enterprise page shows only while enterprise AND entRequestForm are ON; the landing website only."""
    from app.db import SessionLocal
    assert BASE["features"]["enterprise"] is False and BASE["features"]["entRequestForm"] is False
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    monkeypatch.setattr(W, "state", lambda db: {"landing": {"key": "landing", "label": "Website", "url": "https://vibeloop.example", "enabled": True},
                                               "web": {"key": "web", "label": "Web app", "url": "https://app.vibeloop.example", "enabled": True}})
    assert all("enterprise" not in p for p in client.get("/web-properties").json())
    monkeypatch.setitem(BASE["features"], "adsManager", True); monkeypatch.setitem(BASE["features"], "entRequestForm", True); cache.clear()
    assert all("enterprise" not in p for p in client.get("/web-properties").json())      # the form's switch alone is not enough
    monkeypatch.setitem(BASE["features"], "enterprise", True); cache.clear()
    got = {p["key"]: p for p in client.get("/web-properties").json()}
    assert got["landing"]["enterprise"] is True and "enterprise" not in got["web"]
    monkeypatch.setitem(BASE["features"], "entRequestForm", False); cache.clear()
    with SessionLocal() as db: assert W.landing_enterprise(db) is False
    cache.clear()


def test_a_page_with_its_own_switch_is_named_while_it_is_off(client, monkeypatch):
    """26 Dec: /status, /press and five more answered 200 with "We couldn't find that page" on the live website, because its server was never told they are off."""
    from app import site_look
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear()
    monkeypatch.setattr(W, "state", lambda db: {"landing": {"key": "landing", "label": "Website", "url": "https://vibeloop.example", "enabled": True}})
    off = lambda: set(client.get("/web-properties").json()[0].get("modulesOff") or [])
    pages = {**W.LANDING_PAGES}
    assert set(pages) <= off() and "enterprise" in off() and all(BASE["features"][k] is False for k in pages.values())
    for page, k in pages.items():
        if page == "stories": continue
        monkeypatch.setitem(BASE["features"], k, True); cache.clear()
        assert page not in off(), page
    monkeypatch.setitem(BASE["features"], "landingStories", True); cache.clear()
    assert "stories" in off()                                                       # on, but no story typed in yet: nothing to show
    monkeypatch.setattr(site_look, "shown", lambda db, site: {"texts": {"stories": "Riya | I post my drawings here."}} if site == "landing" else None)
    assert "stories" not in off()
    cache.clear()


def test_the_studio_sections_start_off_and_the_website_learns_their_switch(client, monkeypatch):
    """landingStudio (27 Dec): the page asks /app-config with no person."""
    from app.feature_registry import META
    assert BASE["features"]["landingStudio"] is False and META["landingStudio"][3] == ["landingRing"]
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); cache.clear(); assert client.get("/app-config").json()["features"].get("landingStudio") is not True
    monkeypatch.setitem(BASE["features"], "landingStudio", True); cache.clear(); assert client.get("/app-config").json()["features"]["landingStudio"] is True
    cache.clear()
