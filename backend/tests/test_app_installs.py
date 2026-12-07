"""HGV2-27: app-install campaigns — store links, store visits, Play referrer, install / first-open funnel, fraud checks."""
import pytest
from urllib.parse import unquote

pytestmark = pytest.mark.usefixtures("dated")   # business accounts are for adults (Mac line); the seed's people have no date of birth
from app.db import SessionLocal
from app import models as M
from tests.conftest import login
from tests.test_adworks import on, business, fund, post, campaign, fake_provider  # noqa: F401

PLAY = "https://play.google.com/store/apps/details?id=com.chai.app"


@pytest.fixture(autouse=True)
def _admin_personalization_on(monkeypatch):
    """Mac line (R32): an install is tied to a person only while the admin has personalised ads on and that adult opted in (trackable)."""
    from app import ads_auction
    monkeypatch.setattr(ads_auction, "admin_personalization_on", lambda db=None: True)


def viewer(client):
    v = login(client, "u4@demo.vibeloop.app")
    assert client.put("/me/ad-preferences", json={"personalized": True}, headers=v).status_code == 200   # opted in: installs may be tied to u4
    return v


def live(client, admin, riya):
    on(client, admin, cpmRate=20000, maxPerUserDay=10)
    business(client, admin, riya)
    c = campaign(client, riya, post(client, riya), objective="app_installs", creative={"androidUrl": PLAY, "iosUrl": "https://apps.apple.com/in/app/chai/id1"})
    fund(client, riya, 200000)
    client.post(f"/business/campaigns/{c['id']}/submit", headers=riya)
    client.post(f"/admin/campaigns/{c['id']}/review", json={"action": "approve"}, headers=admin)
    return c

def key(client, riya):
    return client.post("/business/measure/keys", headers=riya).json()["apiKey"]


def test_validation(client, admin, riya):
    on(client, admin); business(client, admin, riya); pid = post(client, riya)
    import pytest
    for cr in ({}, {"androidUrl": "https://evil.example/app"}):
        with pytest.raises(AssertionError): campaign(client, riya, pid, objective="app_installs", creative=cr)


def test_store_visit_referrer_funnel_and_fraud(client, admin, riya):
    c = live(client, admin, riya); k = key(client, riya)
    v = viewer(client)
    slot = client.get("/ads/slot?place=feed", headers=v).json()["ad"]  # (also starts the approved campaign)
    assert client.get(f"/ads/campaigns/{c['id']}/store?platform=android", headers=v).status_code == 409  # needs a counted impression first
    client.post(f"/ads/campaigns/{c['id']}/event", json={"type": "impression", "token": slot["token"]}, headers=v)
    s = client.get(f"/ads/campaigns/{c['id']}/store?platform=android", headers=v).json()
    assert s["url"].startswith(PLAY + "&referrer=") and "not guaranteed" in s["label"]
    clid = unquote(s["url"].split("referrer=")[1]).split("vlclid=")[1]
    client.get(f"/ads/campaigns/{c['id']}/store?platform=android", headers=v)  # once per day
    # click-injection: install 2 s after the click → rejected
    import app.routes_ad_measure as RM
    uid, cid, at = RM.parse_click(clid, c["advertiserId"])   # click ids are sealed per advertiser (Mac line, v2.)
    send = lambda ev, eid, t: client.post("/measure/conversions", headers={"X-VL-Key": k}, json={"events": [{"event": ev, "eventId": eid, "vlclid": clid, "at": t}]}).json()["results"][0]  # noqa: E731
    assert send("app_install", "i-1", at + 2000) == {"eventId": "i-1", "status": "rejected", "reason": "too_fast"}
    ok = send("app_install", "i-2", at + 60_000); assert ok["status"] == "accepted", ok and "campaignId" not in ok   # Mac line: the advertiser hears only taken or not (told); the campaign shows in the report below
    assert send("app_install", "i-3", at + 120_000)["reason"] == "repeat"
    fo = send("first_open", "o-1", at + 130_000); assert fo["status"] == "accepted", fo
    r = client.get(f"/business/campaigns/{c['id']}/report", headers=riya).json()["appInstalls"]
    assert r["impressions"] == 1 and r["storeVisits"] == 1 and r["storeVisitsByPlatform"] == {"android": 1} and r["installs"] == 1 and r["firstOpens"] == 1
    assert client.get(f"/business/campaigns/{c['id']}/report", headers=riya).json()["byDay"][0]["clicks"] == 0  # store visits aren't clicks


def test_install_without_store_visit_rejected(client, admin, riya):
    c = live(client, admin, riya); k = key(client, riya)
    v = viewer(client)
    slot = client.get("/ads/slot?place=feed", headers=v).json()["ad"]
    client.post(f"/ads/campaigns/{c['id']}/event", json={"type": "impression", "token": slot["token"]}, headers=v)
    import app.routes_ad_measure as RM
    clid = RM.click_id("u4", c["id"], M.now_ms() - 60_000, c["advertiserId"])
    r = client.post("/measure/conversions", headers={"X-VL-Key": k}, json={"events": [{"event": "app_install", "eventId": "x", "vlclid": clid}]}).json()["results"][0]
    assert r["reason"] == "no_store"


def test_no_click_id_in_the_referrer_without_consent_or_known_age(client, admin, riya):
    """vibeloop5 MED on 928f99810: the click id goes to the advertiser's app only for a known adult who opted in (ads_auction.trackable)."""
    from app.db import SessionLocal
    from app import models as M
    c = live(client, admin, riya); v = viewer(client)
    def store_url():
        slot = client.get("/ads/slot?place=feed", headers=v).json()["ad"]
        client.post(f"/ads/campaigns/{c['id']}/event", json={"type": "impression", "token": slot["token"]}, headers=v)
        return client.get(f"/ads/campaigns/{c['id']}/store?platform=android", headers=v).json()["url"]
    assert client.put("/me/ad-preferences", json={"personalized": False}, headers=v).status_code == 200
    u = store_url(); assert u == PLAY and "referrer=" not in u                     # opted out: the plain store link
    client.put("/me/ad-preferences", json={"personalized": True}, headers=v)
    with SessionLocal() as db:
        x = db.get(M.User, "u4"); x.profile = {k: w for k, w in (x.profile or {}).items() if k not in ("birthDate", "teen")}; db.commit()
    r = client.get(f"/ads/campaigns/{c['id']}/store?platform=android", headers=v)
    assert r.status_code != 200 or "referrer=" not in r.json()["url"]              # age unknown: never the click id
