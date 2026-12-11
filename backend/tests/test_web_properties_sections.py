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
