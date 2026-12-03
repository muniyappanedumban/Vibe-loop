"""HGV2-D5: "Hide this ad" is saved on the server, applies on every device, and can be undone."""
from tests.conftest import login
from tests.test_adworks import on, business, post, campaign, fund, fake_provider  # noqa: F401 (autouse fixture)
import pytest
pytestmark = pytest.mark.usefixtures("dated")   # who buys and sells here is an adult; the seed's people have no date


def test_hidden_ad_not_served_again(client, admin, riya):
    on(client, admin, cpmRate=20000, maxPerUserDay=10)
    business(client, admin, riya); pid = post(client, riya); c = campaign(client, riya, pid); fund(client, riya, 200000)
    client.post(f"/business/campaigns/{c['id']}/submit", headers=riya)
    client.post(f"/admin/campaigns/{c['id']}/review", json={"action": "approve"}, headers=admin)
    viewer = login(client, "u4@demo.vibeloop.app")
    assert client.get("/ads/slot?place=feed", headers=viewer).json()["ad"]["campaignId"] == c["id"]
    assert client.post(f"/ads/{c['id']}/hide", headers=viewer).json()["ok"]
    ad = client.get("/ads/slot?place=feed", headers=viewer).json()["ad"]
    assert ad is None or ad.get("campaignId") != c["id"]
    assert client.get("/me/ad-preferences", headers=viewer).json()["hiddenAds"] == 1
    client.delete(f"/ads/{c['id']}/hide", headers=viewer)
    assert client.get("/ads/slot?place=feed", headers=viewer).json()["ad"]["campaignId"] == c["id"]
    assert client.post("/ads/nope/hide", headers=viewer).status_code == 404
