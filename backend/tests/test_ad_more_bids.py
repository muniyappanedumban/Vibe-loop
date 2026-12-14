"""vl5 audit #44: CPA, CPE, flat per-day and whole-run bids (features.adsMoreBids, OFF)."""
import pytest
from sqlalchemy import select
from app.db import SessionLocal
from app import models as M, models_ads as A
from tests.conftest import login
from tests.test_ad_billing import setup, advertiser, DAY, fake_provider  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")


@pytest.fixture
def on(monkeypatch):
    from app import config
    from app.cache import cache
    from app.config_resolver import BASE
    monkeypatch.setattr(config, "CONFIG_CACHE_TTL_SEC", 0); monkeypatch.setitem(BASE["features"], "adsMoreBids", True); monkeypatch.setitem(BASE["features"], "adsManager", True); cache.clear()


def camp(c, admin, h, bid_type, amount, days=7):
    pid = c.post("/posts", json={"kind": "thought", "text": "ad"}, headers=h).json()["id"]; now = M.now_ms()
    cp = c.post("/business/campaigns", json={"name": bid_type, "postId": pid, "budget": 300000, "startAt": now - 1000, "endAt": now + days * DAY}, headers=h).json()
    r = c.put(f"/business/campaigns/{cp['id']}/bid", json={"bidType": bid_type, "maxBid": amount}, headers=h); assert r.status_code == 200, r.text
    c.post(f"/business/campaigns/{cp['id']}/submit", headers=h); c.post(f"/admin/campaigns/{cp['id']}/review", json={"action": "approve"}, headers=admin)
    return cp["id"]

def show(c, who, cid, *types):
    v = login(c, who); s = c.get("/ads/slot?place=feed", headers=v).json()["ad"]; assert s and s["campaignId"] == cid, s
    return [c.post(f"/ads/campaigns/{cid}/event", json={"type": t, "token": s["token"]}, headers=v).json() for t in ("impression", *types)]


def test_new_bids_are_off_by_default(client, admin, riya):
    setup(client, admin); advertiser(client, admin, riya)
    pid = client.post("/posts", json={"kind": "thought", "text": "ad"}, headers=riya).json()["id"]; now = M.now_ms()
    cp = client.post("/business/campaigns", json={"name": "x", "postId": pid, "budget": 300000, "startAt": now, "endAt": now + DAY}, headers=riya).json()
    assert client.put(f"/business/campaigns/{cp['id']}/bid", json={"bidType": "day", "maxBid": 10000}, headers=riya).status_code == 400


def test_flat_day_is_charged_once_a_day(client, admin, riya, on):
    setup(client, admin); advertiser(client, admin, riya)
    cid = camp(client, admin, riya, "day", 20000)
    a = show(client, "u5@demo.vibeloop.app", cid); b = show(client, "u6@demo.vibeloop.app", cid)
    assert a[0]["cost"] == 20000 and b[0]["counted"] and b[0]["cost"] == 0


def test_whole_run_splits_over_days(client, admin, riya, on):
    setup(client, admin); advertiser(client, admin, riya)
    cid = camp(client, admin, riya, "dur", 70000, days=7)
    assert show(client, "u5@demo.vibeloop.app", cid)[0]["cost"] in (8750, 10000)   # 70,000 over 7 or 8 India dates the run touches


def test_cpe_charges_the_first_engagement_only(client, admin, riya, on):
    setup(client, admin); advertiser(client, admin, riya)
    cid = camp(client, admin, riya, "cpe", 500)
    imp, clk, view = show(client, "u5@demo.vibeloop.app", cid, "click", "view")
    assert imp["cost"] == 0 and clk["cost"] > 0 and view["cost"] == 0


def test_quote_shows_new_bids_with_gst(client, admin, riya, on):
    setup(client, admin); advertiser(client, admin, riya); now = M.now_ms()
    q = client.post("/business/campaigns/quote", json={"budget": 300000, "startAt": now, "endAt": now + 3 * DAY, "bid": {"type": "day", "amount": 50000}}, headers=riya).json()
    assert q["bid"]["total"] == 50000 * q["days"] and "gst" in q["bid"]
    q2 = client.post("/business/campaigns/quote", json={"budget": 100000, "startAt": now, "endAt": now + 3 * DAY, "bid": {"type": "day", "amount": 50000}}, headers=riya).json()
    assert not q2["ok"]


def test_cpa_bills_each_accepted_conversion_once_on_its_own_switch(client, admin, riya, on):
    """Only adsMoreBids is on: pay per outcome (adsOutcomeBilling) stays off and isn't needed."""
    from app.ad_outcomes import bill
    setup(client, admin); a = advertiser(client, admin, riya); cid = camp(client, admin, riya, "cpa", 5000)
    assert show(client, "u5@demo.vibeloop.app", cid)[0]["cost"] == 0
    with SessionLocal() as db:
        c = db.get(A.Campaign, cid)
        assert bill(db, c, "action", "cv1").amount == 5000 and bill(db, c, "action", "cv1") is None and bill(db, c, "lead", "l1") is None
        db.commit(); assert db.get(A.Campaign, cid).spent == 5000


def test_switching_it_off_stops_these_campaigns(client, admin, riya, on, monkeypatch):
    from app.cache import cache
    from app.config_resolver import BASE
    setup(client, admin); advertiser(client, admin, riya); cid = camp(client, admin, riya, "day", 20000)
    monkeypatch.setitem(BASE["features"], "adsMoreBids", False); cache.clear()
    s = client.get("/ads/slot?place=feed", headers=login(client, "u5@demo.vibeloop.app")).json()["ad"]
    assert not s or s["campaignId"] != cid


def test_a_day_that_is_paid_is_shown_all_day_even_with_no_money_left(client, admin, riya, on):
    setup(client, admin); advertiser(client, admin, riya)
    cid = camp(client, admin, riya, "day", 50000)
    assert show(client, "u5@demo.vibeloop.app", cid)[0]["cost"] == 50000
    from app.routes_advertisers import wallet, wallet_add
    with SessionLocal() as db: aid = db.get(A.Campaign, cid).advertiser_id; wallet_add(db, aid, "spend", -wallet(db, aid), idem="rest-of-the-money"); db.commit()
    assert show(client, "u6@demo.vibeloop.app", cid)[0] == {"counted": True, "cost": 0, "billing": "day"}


def test_the_last_paid_day_runs_to_its_end_and_not_one_day_more(client, admin, riya, on):
    """The whole budget is one day: that day is shown to everybody, a frozen company never is, and the next day it is over."""
    from app import routes_advertisers as RA
    from app.enterprise_models import EntCompany
    setup(client, admin); advertiser(client, admin, riya); cid = camp(client, admin, riya, "day", 300000); now = M.now_ms()
    assert show(client, "u5@demo.vibeloop.app", cid)[0]["cost"] == 300000 and show(client, "u6@demo.vibeloop.app", cid)[0] == {"counted": True, "cost": 0, "billing": "day"}
    with SessionLocal() as db:
        c = db.get(A.Campaign, cid); assert c.status == "active" and RA.day_is_paid(db, c, now) and not RA.day_is_paid(db, c, now + DAY) and RA.spent_out(db, c, now + DAY)
        db.add(EntCompany(id=c.advertiser_id, status="frozen")); db.commit()
        s = client.get("/ads/slot?place=feed", headers=login(client, "u4@demo.vibeloop.app")).json()["ad"]; assert not s or s["campaignId"] != cid
