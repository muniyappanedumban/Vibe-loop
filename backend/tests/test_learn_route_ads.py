"""R186 Learn Route ads: only the business staff named may advertise a listing, only while it is checked and the switches are on, and only people who may open it see the ad."""
import pytest
from tests.test_ad_hold import biz, run, staff  # noqa: F401
from tests.test_ads_radius_audio_text import viewer
from tests.test_adworks import campaign
from tests.test_app_family import second_staff
from tests.test_learn_route import ALL, APP, WEB, WHY, _place, _setup
from tests.test_shop_people import shown
from tests.test_trust_safety import cfg

pytestmark = pytest.mark.usefixtures("dated")
ADS = {**ALL, "learnRouteAds": True, "learnRouteAdsWeb": True, "learnRouteAdsMobile": True, "adsManager": True, "ads": True, "money": True}


def _ready(client, admin, riya, **kw):
    cats = _setup(client, admin); other = second_staff(client); lid = _place(client, admin, cats["Coaching Centres"], **kw)
    assert client.post(f"/admin/learn-route/listings/{lid}/verify", headers=other, json=WHY).status_code == 200
    return lid, other, cats


def _try(client, riya, lid, **kw):
    from app import models as M
    now = M.now_ms()
    return client.post("/business/campaigns", headers=riya, json={"name": "Course ad", "type": "profile_promotion", "budget": 100000, "startAt": now - 1000, "endAt": now + 7 * 86_400_000,
                                                                 "placements": ["feed"], "creative": {"title": "Join us", "learnRouteId": lid}, **kw})


def test_the_choice_follows_each_switch_and_the_named_business(client, admin, riya, run):
    me = client.get("/business/account", headers=riya).json(); handle = client.get("/me", headers=riya).json()["handle"]
    mine, other, cats = _ready(client, admin, riya, business=handle); foreign = _place(client, admin, cats["Coaching Centres"], name="Another Hall")
    client.post(f"/admin/learn-route/listings/{foreign}/verify", headers=other, json=WHY); path = "/business/learn-route/listings"
    cfg(client, admin, {"features": {**ALL, "adsManager": True, "ads": True, "money": True}})
    assert client.get(path, headers={**riya, **WEB}).status_code == 404 and _try(client, riya, mine).status_code == 400                 # off by default
    cfg(client, admin, {"features": {**ADS, "learnRouteAdsMobile": False}})
    assert client.get(path, headers={**riya, **APP}).status_code == 404 and client.get(path, headers=riya).status_code == 404            # each surface has its own switch
    got = client.get(path, headers={**riya, **WEB}).json()["items"]; assert [x["id"] for x in got] == [mine]                             # never somebody else's
    for bad in (foreign, "lr_nothere", 5, ""): assert _try(client, riya, bad).status_code == 400
    assert _try(client, riya, mine, placements=["hush_inbox"]).status_code == 400                                                        # Glow only
    r = _try(client, riya, mine); assert r.status_code == 200 and r.json()["creative"]["learnRouteId"] == mine, r.text
    assert client.post("/admin/learn-route/listings", headers=admin, json={"category": cats["Coaching Centres"], "kind": "physical", "name": "X hall", "address": "12 Test Road, Nagar", "price": "free", "business": "@nobodyhere", **WHY}).status_code == 400
    assert me["id"]


def test_the_ad_opens_the_listing_and_stops_the_moment_it_is_not_open(client, admin, riya, run):
    handle = client.get("/me", headers=riya).json()["handle"]; lid, other, _ = _ready(client, admin, riya, business=handle); v = viewer(client, admin)
    cfg(client, admin, {"features": ADS}); c = _try(client, riya, lid).json()
    assert biz(client, riya, c["id"], "submit").status_code == 200 and shown(client, v) is None                                         # the same review as any ad
    assert staff(client, admin, c["id"], "approve").status_code == 200
    ad = shown(client, v); assert ad["campaignId"] == c["id"] and ad["learnRoute"] == {"id": lid, "name": "Test Coaching Hall"} and ad["label"] == "Sponsored"
    for off in ("learnRouteAds", "learnRouteMobile", "learnRoute", "learnRoutePhysical"):
        cfg(client, admin, {"features": {**ADS, off: False}}); assert shown(client, v) is None, off                                       # off: no ad, so no charge
    cfg(client, admin, {"features": ADS}); assert shown(client, v)
    assert client.post(f"/admin/learn-route/listings/{lid}/reject", headers=admin, json=WHY).status_code == 200; assert shown(client, v) is None      # taken off by staff
