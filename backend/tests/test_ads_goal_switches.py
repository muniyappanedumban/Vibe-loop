"""Audit I2: the admin switches one ad goal off; the others and what already runs go on."""
import pytest
from app import models as M
from tests.test_ad_creatives import setup, go_live, fake_provider  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")

def test_one_goal_off(client, admin, riya):
    _, run = setup(client, admin, riya); go_live(client, admin, riya, run); now = M.now_ms()
    new = lambda o: client.post("/business/campaigns", headers=riya, json={"type": "profile_promotion", "objective": o, "budget": 300000, "startAt": now, "endAt": now + 86_400_000})
    d = new("leads").json(); put = lambda v: client.put("/admin/ads/policy", headers=admin, json={"goalsOff": v}).status_code
    assert put(["nonsense"]) == 400 and put("leads") == 400 and put(["leads", "reach"]) == 200
    assert new("leads").status_code == 400 and new("clicks").status_code == 200 and client.post(f"/business/campaigns/{d['id']}/submit", headers=riya).status_code == 400
    assert client.get("/business/account", headers=riya).json()["policy"]["goalsOff"] == ["reach", "leads", "discovery", "enquiries", "creator_promo", "subscriptions",
                                                                                           "sales", "conversions", "products", "app_engagement", "store_visits", "local", "word_link"]      # the R169 and R191 goals stay off until offered by name; word_link until its switch commentLinkAds is on
    assert client.post(f"/business/campaigns/{run['id']}/pause", headers=riya).status_code == 200 and client.post(f"/business/campaigns/{run['id']}/resume", headers=riya).status_code == 200
    assert put([]) == 200 and new("leads").status_code == 200
