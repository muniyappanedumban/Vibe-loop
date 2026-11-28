"""vlq #363: advertiser delivery diagnostics — measured auction outcomes per campaign per day."""
from app import ads_delivery as D
from tests.conftest import login
from tests.test_ads_auction import setup, advertiser, campaign, fake_provider  # noqa: F401


def test_won_and_outranked_counted_preview_not(client, admin, riya):
    with D._lock: D._buf.clear()
    setup(client, admin)
    bob = login(client, "u4@demo.vibeloop.app")
    advertiser(client, admin, riya, "High bidder"); advertiser(client, admin, bob, "Low bidder")
    hi = campaign(client, admin, riya, bid={"bidType": "cpm", "maxBid": 50000})
    lo = campaign(client, admin, bob, bid={"bidType": "cpm", "maxBid": 20000})
    client.get("/admin/ads/auction/preview?userId=u5&place=feed", headers=admin)                 # preview: not counted
    viewer = login(client, "u5@demo.vibeloop.app")
    assert client.get("/ads/slot?place=feed", headers=viewer).json()["ad"]["campaignId"] == hi["id"]
    d = client.get(f"/business/campaigns/{hi['id']}/delivery?days=1", headers=riya).json()
    assert d["totals"]["won"] == 1 and d["totals"]["outranked"] == 0 and d["winRate"] == 1.0 and d["tips"]
    d = client.get(f"/business/campaigns/{lo['id']}/delivery?days=1", headers=bob).json()
    assert d["totals"]["outranked"] == 1 and d["totals"]["won"] == 0 and any("ranked higher" in t for t in d["tips"])
    assert client.get(f"/business/campaigns/{hi['id']}/delivery", headers=bob).status_code == 404   # not their campaign


def test_empty_campaign_says_so(client, admin, riya):
    with D._lock: D._buf.clear()
    setup(client, admin); advertiser(client, admin, riya, "Solo")
    cp = campaign(client, admin, riya, bid={"bidType": "cpm", "maxBid": 50000})
    d = client.get(f"/business/campaigns/{cp['id']}/delivery?days=3", headers=riya).json()
    assert d["auctions"] == 0 and d["winRate"] is None and len(d["days"]) == 3 and "hasn't been in any auction" in d["tips"][0]
