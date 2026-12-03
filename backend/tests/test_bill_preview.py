"""R136 item 4: what a saved campaign can cost. Off = 404; the owner's only; a draft answers; installs, downloads and clicks are counted apart."""
import pytest
from app import models as M, models_ads as A
from app.ads_auction import AdBid
from app.config_resolver import BASE
from app.db import SessionLocal
from tests.conftest import login
from tests.test_ad_creatives import setup, fake_provider  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")

def test_bill_preview(client, admin, riya, monkeypatch):
    a, c = setup(client, admin, riya); url = f"/business/campaigns/{c['id']}/bill-preview"; see = lambda h=riya: client.get(url, headers=h)
    assert BASE["features"]["billPreview"] is False and see().status_code == 404
    monkeypatch.setitem(BASE["features"], "billPreview", True); from app.cache import cache; cache.clear()
    assert see(login(client, "u5@demo.vibeloop.app")).status_code in (403, 404)
    before = client.get("/business/campaigns", headers=riya).json()
    r = see().json(); pol = client.get("/business/account", headers=riya).json()["policy"]
    assert r["type"] == "cpm" and r["totalMax"] == 300000 and r["lines"][0]["amount"] == pol["cpmRate"] and r["paymentNeeded"] == 0 and "counts" not in r
    assert client.get("/business/campaigns", headers=riya).json() == before
    with SessionLocal() as db: x = db.get(A.Campaign, c["id"]); x.status, x.daily_cap, x.budget = "rejected", 10000, 9_000_000; db.commit(); days = r["days"]
    assert see().json()["totalMax"] == 10000 * days
    with SessionLocal() as db:
        from app.routes_ad_measure import AdConversion as V
        x = db.get(A.Campaign, c["id"]); x.daily_cap, x.clicks = None, 7; db.add(AdBid(campaign_id=c["id"], bid_type="cpi", max_bid=2500))
        for i, (e, t) in enumerate([("app_install", "click"), ("download", "click"), ("download", "click"), ("app_install", "none")]): db.add(V(advertiser_id=a["id"], event=e, event_id=f"e{i}", source="app", campaign_id=c["id"], attribution=t))
        db.commit()
    r = see().json(); assert r["lines"] == [{"code": "ads.cpi", "label": "Price per verified install", "amount": 2500, "unit": "verified install"}] and r["paymentNeeded"] == 9_000_000 - 500_000
    assert r["counts"] == {"clicks": 7, "downloads": 2, "verifiedInstalls": 1, "billedOn": "verifiedInstalls"}
    from app import ad_numbers; from app.ad_outcomes import AdBillingEvent
    monkeypatch.setattr(ad_numbers, "on", lambda db: True)          # the attributed install was never charged: 0, and the rest is hidden
    assert see().json()["counts"] == {"clicks": None, "downloads": None, "verifiedInstalls": 0, "billedOn": "verifiedInstalls"}
    with SessionLocal() as db: db.add(AdBillingEvent(advertiser_id=a["id"], campaign_id=c["id"], kind="install", ref="x", dedup_key="install:x", amount=2500)); db.commit()
    assert see().json()["counts"]["verifiedInstalls"] == 1

def test_a_daily_cap_counts_the_dates_in_india():
    import datetime as dt
    from app.ads_quote import _dates
    t = lambda d, h: int(dt.datetime(2026, 12, d, h, tzinfo=dt.timezone(dt.timedelta(hours=5, minutes=30))).timestamp() * 1000)
    assert (_dates(t(1, 18), t(2, 18)), _dates(t(1, 0), t(2, 0)), _dates(t(1, 9), t(1, 12)), _dates(t(1, 0), t(8, 0))) == (2, 1, 1, 7)
