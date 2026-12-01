"""R26 Ads Manager pricing: a live (published, active) price book ads line is the one source for the CPM rate, the minimum
campaign budget and the CPC/CPV bid minimums. Lines are seeded OFF, so nothing changes until they are published."""
from app.db import SessionLocal
from app import price_book as PB
from tests.test_ads_auction import setup, advertiser, campaign, fake_provider  # noqa: F401  (autouse: no real payment link)


def _set(code, price, active=True):
    db = SessionLocal(); PB.ensure(db); i = db.get(PB.PriceItem, code); i.price, i.active = price, active; db.commit(); db.close()


def test_off_by_default_policy_unchanged(client, admin):
    """The owner-approved ads lines are seeded live in the price book, but the switch is OFF: nothing changes."""
    db = SessionLocal(); PB.ensure(db); db.commit(); db.close()
    p = client.get("/admin/ads/policy", headers=admin).json()
    assert p["usePriceBook"] is False and p["fromPriceBook"] == {} and p["cpmRate"] == 15000 and p["minBudget"] == 50000
    assert client.put("/admin/ads/policy", json={"usePriceBook": "yes"}, headers=admin).status_code == 400


def test_live_lines_set_rate_budget_and_lock_policy(client, admin, riya):
    setup(client, admin, usePriceBook=True)
    _set("ads.cpm_per_1000_valid_impressions", 2000); _set("ads.minimum_campaign_budget", 5000)
    p = client.get("/admin/ads/policy", headers=admin).json()
    assert p["cpmRate"] == 2000 and p["minBudget"] == 5000 and set(p["fromPriceBook"]) == {"cpmRate", "minBudget"}
    r = client.put("/admin/ads/policy", json={"cpmRate": 9000}, headers=admin)
    assert r.status_code == 409 and "price book" in r.json()["detail"]
    assert client.put("/admin/ads/policy", json={"minTopup": 60000}, headers=admin).status_code == 200  # other keys still editable
    # stored policy keeps its own value; switching the line off brings it back
    _set("ads.cpm_per_1000_valid_impressions", 2000, active=False)
    assert client.get("/admin/ads/policy", headers=admin).json()["cpmRate"] == 15000
    # a campaign approved while the line is live locks the price book rate
    _set("ads.cpm_per_1000_valid_impressions", 2000)
    advertiser(client, admin, riya, "Rate card")
    cp = campaign(client, admin, riya)
    from app import models_ads as A
    db = SessionLocal(); assert db.get(A.Campaign, cp["id"]).cpm_rate == 2000; db.close()


def test_bid_minimums_from_price_book(client, admin, riya):
    setup(client, admin)
    advertiser(client, admin, riya, "Bidder")
    cp = campaign(client, admin, riya)
    _set("ads.cpc_per_valid_click", 200)
    assert client.put(f"/business/campaigns/{cp['id']}/bid", json={"bidType": "cpc", "maxBid": 100}, headers=riya).status_code == 200  # switch OFF
    assert client.put("/admin/ads/policy", json={"usePriceBook": True}, headers=admin).status_code == 200
    r = client.put(f"/business/campaigns/{cp['id']}/bid", json={"bidType": "cpc", "maxBid": 100}, headers=riya)
    assert r.status_code == 400 and "price book" in r.json()["detail"]
    assert client.put(f"/business/campaigns/{cp['id']}/bid", json={"bidType": "cpc", "maxBid": 200}, headers=riya).status_code == 200
