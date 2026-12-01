"""R26 Ads Manager pricing: a live (published, active) price book ads line is the one source for the CPM rate, the minimum
campaign budget and the CPC/CPV bid minimums. Lines are seeded OFF, so nothing changes until they are published."""
import pytest
from app.db import SessionLocal
from app import price_book as PB
from tests.test_makerchecker import finance_staff
from tests.test_ads_auction import setup, advertiser, campaign, fake_provider  # noqa: F401  (autouse: no real payment link)


pytestmark = pytest.mark.usefixtures("dated")   # advertisers are adults; the seed's people have no date


def switch_on(c, admin):
    """Turning it ON needs a second person, even with maker-checker off; the requester can't approve it."""
    r = c.put("/admin/ads/policy", json={"usePriceBook": True}, headers=admin)
    assert r.status_code == 202 and c.get("/admin/ads/policy", headers=admin).json()["usePriceBook"] is False
    rid = r.json()["request"]["id"]
    assert c.post(f"/admin/approvals/requests/{rid}/approve", headers=admin).status_code == 403
    fin = finance_staff(c)
    d = c.post(f"/admin/approvals/requests/{rid}/approve", json={"note": "ok"}, headers=fin).json(); assert d["status"] == "executed", d.get("result")
    assert c.get("/admin/ads/policy", headers=admin).json()["usePriceBook"] is True


def _set(code, price, active=True):
    db = SessionLocal(); PB.ensure(db); i = db.get(PB.PriceItem, code); i.price, i.active = price, active; db.commit(); db.close()


def test_off_by_default_policy_unchanged(client, admin):
    """The owner-approved ads lines are seeded live in the price book, but the switch is OFF: nothing changes."""
    db = SessionLocal(); PB.ensure(db); db.commit(); db.close()
    p = client.get("/admin/ads/policy", headers=admin).json()
    assert p["usePriceBook"] is False and p["fromPriceBook"] == {} and p["cpmRate"] == 15000 and p["minBudget"] == 50000
    assert client.put("/admin/ads/policy", json={"usePriceBook": "yes"}, headers=admin).status_code == 400


def test_live_lines_set_rate_budget_and_lock_policy(client, admin, riya):
    setup(client, admin); switch_on(client, admin)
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
    switch_on(client, admin)
    r = client.put(f"/business/campaigns/{cp['id']}/bid", json={"bidType": "cpc", "maxBid": 100}, headers=riya)
    assert r.status_code == 400 and "price book" in r.json()["detail"]
    assert client.put(f"/business/campaigns/{cp['id']}/bid", json={"bidType": "cpc", "maxBid": 200}, headers=riya).status_code == 200


def test_switch_off_never_waits_and_old_low_bids_sit_out(client, admin, riya):
    from app.routes_advertisers import auction_cfg
    from app import ads_auction as AU
    from app import models_ads as A
    from app import models as M
    setup(client, admin)
    advertiser(client, admin, riya, "Old bid")
    cp = campaign(client, admin, riya, bid={"bidType": "cpc", "maxBid": 600})   # ₹6/click, above the floor; saved before any minimum
    db = SessionLocal(); c = db.get(A.Campaign, cp["id"]); u = db.get(M.User, "u5")
    assert AU.run(db, u, [c], auction_cfg(db), M.now_ms()) is not None   # it can win today
    db.close()
    _set("ads.cpc_per_valid_click", 1000); switch_on(client, admin)
    db = SessionLocal(); c = db.get(A.Campaign, cp["id"]); u = db.get(M.User, "u5")
    assert auction_cfg(db)["bidMin"]["cpc"] == 1000 and AU.run(db, u, [c], auction_cfg(db), M.now_ms()) is None   # sits out, never charged more
    db.close()
    r = client.put("/admin/ads/policy", json={"usePriceBook": False}, headers=admin)
    assert r.status_code == 200 and r.json()["usePriceBook"] is False   # switching OFF: at once, no second person
    db = SessionLocal(); assert auction_cfg(db)["bidMin"] == {}; db.close()
