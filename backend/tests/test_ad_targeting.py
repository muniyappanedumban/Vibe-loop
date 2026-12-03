"""EM-16: language, city, app-version and IST dayparting targeting for paid campaigns (fail closed)."""
import datetime as dt
from app import ad_targeting as AT
from app.db import SessionLocal
from app import models as M
from tests.conftest import login
from tests.test_ad_zones import live
from tests.test_adworks import fake_provider  # noqa: F401  (autouse: stub payment links)
import pytest as _pt
pytestmark = _pt.mark.usefixtures("dated")   # R114 port: business accounts are for known adults on the tip


def ms(h, m=0, day=1): return int(dt.datetime(2026, 12, day, h, m, tzinfo=AT.IST).timestamp() * 1000)  # 1 Dec 2026 = Tuesday


def test_rules_unit():
    u = M.User(id="x", city="coimbatore", profile={"lang": "ta"})
    t = AT.clean({"langs": ["ta"], "cities": ["Coimbatore"], "appVersion": {"min": "2.4"}, "hours": {"days": ["tue"], "from": "09:00", "to": "21:00"}})
    assert AT.allowed(u, t, ms(10), "2.5.0")
    assert not AT.allowed(u, t, ms(22), "2.5.0") and not AT.allowed(u, t, ms(10, day=6), "2.5.0")  # late / Sunday
    assert not AT.allowed(u, t, ms(10), "2.3") and not AT.allowed(u, t, ms(10), None)           # old / unknown version
    assert not AT.allowed(M.User(id="y", city="", profile={"lang": "ta"}), t, ms(10), "2.5")      # unknown city
    for bad in ({"langs": ["tamil"]}, {"appVersion": {"min": "3", "max": "2"}}, {"hours": {"from": "21:00", "to": "09:00"}}, {"cities": "x"}):
        try: AT.clean(dict(bad)); raise AssertionError(bad)
        except Exception as e: assert getattr(e, "status_code", 0) == 400


def test_slot_respects_language_and_version(client, admin, riya):
    c = live(client, admin, riya, langs=["ta"], appVersion={"min": "2.4"})
    v = login(client, "u4@demo.vibeloop.app")
    with SessionLocal() as db: u = db.get(M.User, "u4"); u.profile = {**(u.profile or {}), "lang": "ta"}; db.commit()
    seen = lambda ver: (client.get("/ads/slot?place=feed", headers={**v, "X-App-Version": ver}).json().get("ad") or {}).get("campaignId") == c["id"]  # noqa: E731
    assert not seen("2.3") and seen("2.4.1")
    with SessionLocal() as db: u = db.get(M.User, "u4"); u.profile = {**(u.profile or {}), "lang": "hi"}; db.commit()
    assert not seen("2.4.1")


@_pt.fixture(autouse=True)
def _ads_on(monkeypatch):
    """The Ads Manager master is OFF in the first release; this file's helpers (test_ad_zones.live) use /business/ routes, so it is turned on here
    (conftest only does it for files that name /business/ themselves)."""
    from app.config_resolver import BASE
    monkeypatch.setitem(BASE["features"], "adsManager", True)
