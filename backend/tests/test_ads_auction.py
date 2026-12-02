import pytest
from app.db import SessionLocal
from app import models as M
from app import models_ads as A
from app import ads_auction as AU
from app.routes_money import mark_paid
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")   # who buys and sells here is an adult; the seed's people have no date

DAY = 86_400_000


@pytest.fixture(autouse=True)
def fake_provider(monkeypatch):
    from app.providers import razorpay
    monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: {"ref": "pl_" + k["order_id"], "url": "https://rzp.example/x"})

def setup(c, admin, **pol):
    c.put("/admin/money/settings", json={"money": True, "ads": True, "reason": "test setup"}, headers=admin)
    c.put("/admin/integrations", json={"razorpay": {"keyId": "rzp_test_x", "keySecret": "s", "webhookSecret": "w"}}, headers=admin)
    c.put("/admin/ads/policy", json={"maxPerUserDay": 50, "maxPerSession": 20, **pol}, headers=admin)

def advertiser(c, admin, h, name):
    a = c.post("/business/account", json={"businessName": name, "email": "a@b.co", "category": "food"}, headers=h).json()
    c.post(f"/admin/advertisers/{a['id']}/verify", json={"status": "verified"}, headers=admin)
    o = c.post("/business/wallet/topup", json={"amount": 500000}, headers=h).json()
    db = SessionLocal(); mark_paid(db, o["orderId"], "razorpay"); db.commit(); db.close()
    return a

def campaign(c, admin, h, bid=None, **kw):
    pid = c.post("/posts", json={"kind": "thought", "text": "ad"}, headers=h).json()["id"]
    now = M.now_ms()
    cp = c.post("/business/campaigns", json={"name": "Camp", "postId": pid, "budget": 300000, "startAt": now - 1000, "endAt": now + 7 * DAY, **kw}, headers=h).json()
    if bid: assert c.put(f"/business/campaigns/{cp['id']}/bid", json=bid, headers=h).status_code == 200
    c.post(f"/business/campaigns/{cp['id']}/submit", headers=h); c.post(f"/admin/campaigns/{cp['id']}/review", json={"action": "approve"}, headers=admin)
    return cp


def test_second_price_winner_pays_runner_up(client, admin, riya):
    setup(client, admin)
    bob = login(client, "u4@demo.vibeloop.app")
    advertiser(client, admin, riya, "High bidder"); advertiser(client, admin, bob, "Low bidder")
    hi = campaign(client, admin, riya, bid={"bidType": "cpm", "maxBid": 50000})
    lo = campaign(client, admin, bob, bid={"bidType": "cpm", "maxBid": 20000})
    viewer = login(client, "u5@demo.vibeloop.app")
    slot = client.get("/ads/slot?place=feed", headers=viewer).json()["ad"]
    assert slot["campaignId"] == hi["id"] and slot["billing"] == "cpm" and slot["token"]
    tok = AU.unseal(slot["token"], hi["id"], "u5", 3600, M.now_ms())
    assert tok["p"] == 20  # pays ~runner-up's ₹200/1000 (=20 paise per impression), not its own ₹500/1000
    ev = client.post(f"/ads/campaigns/{hi['id']}/event", json={"type": "impression", "token": slot["token"]}, headers=viewer).json()
    assert ev == {"counted": True, "cost": 20, "billing": "cpm"}
    # tampered or foreign token is ignored (falls back to list price, never to a client-chosen price)
    assert AU.unseal(slot["token"][:-2] + "AA", hi["id"], "u5", 3600, M.now_ms()) is None
    assert AU.unseal(slot["token"], hi["id"], "u4", 3600, M.now_ms()) is None


def test_cpc_charges_on_click_only_and_floor(client, admin, riya):
    setup(client, admin, floorCpm=5000)
    advertiser(client, admin, riya, "Clicky")
    assert client.put("/business/campaigns/x/bid", json={"bidType": "cpm", "maxBid": 10}, headers=riya).status_code == 404
    cp = campaign(client, admin, riya, bid={"bidType": "cpc", "maxBid": 1000})  # ₹10/click × 1% prior CTR = ₹100 eCPM ≥ floor ₹50
    viewer = login(client, "u5@demo.vibeloop.app")
    slot = client.get("/ads/slot?place=feed", headers=viewer).json()["ad"]
    assert slot["campaignId"] == cp["id"] and slot["billing"] == "cpc"
    imp = client.post(f"/ads/campaigns/{cp['id']}/event", json={"type": "impression", "token": slot["token"]}, headers=viewer).json()
    assert imp["cost"] == 0  # impressions are free on CPC
    clk = client.post(f"/ads/campaigns/{cp['id']}/event", json={"type": "click", "token": slot["token"]}, headers=viewer).json()
    assert clk["counted"] and 0 < clk["cost"] <= 1000
    b = client.get(f"/business/campaigns/{cp['id']}/bid", headers=riya).json()
    assert b["bidType"] == "cpc" and b["estimatedCtr"] > 0.01  # the click raised its predicted CTR
    client.put("/admin/ads/policy", json={"floorCpm": 50000}, headers=admin)
    assert client.get("/ads/slot?place=feed", headers=login(client, "u6@demo.vibeloop.app")).json()["ad"] is None  # below the floor


def test_frequency_cap_and_placements(client, admin, riya):
    setup(client, admin, placements=["feed", "explore", "flicks", "blinks"])
    advertiser(client, admin, riya, "Capped")
    cp = campaign(client, admin, riya, bid={"bidType": "cpm", "maxBid": 30000, "freqCapPerDay": 1}, placements=["flicks"])
    viewer = login(client, "u5@demo.vibeloop.app")
    assert client.get("/ads/slot?place=feed", headers=viewer).json()["ad"] is None  # not booked for feed
    s = client.get("/ads/slot?place=flicks", headers=viewer).json()["ad"]
    assert s["campaignId"] == cp["id"]
    client.post(f"/ads/campaigns/{cp['id']}/event", json={"type": "impression", "token": s["token"]}, headers=viewer)
    assert client.get("/ads/slot?place=flicks", headers=viewer).json()["ad"] is None  # capped at 1/day for this viewer
    assert client.get("/ads/slot?place=chat_list", headers=viewer).json()["ad"] is None


def test_preview_explains_the_auction(client, admin, riya):
    setup(client, admin)
    advertiser(client, admin, riya, "Explained")
    cp = campaign(client, admin, riya, bid={"bidType": "cpv", "maxBid": 50})
    pv = client.get("/admin/ads/auction/preview?userId=u5&place=feed", headers=admin).json()
    row = pv["candidates"][0]
    assert row["campaignId"] == cp["id"] and row["bidType"] == "cpv" and row["ecpm"] == round(50 * 0.3 * 1000)
    assert pv["winner"]["campaignId"] == cp["id"] and pv["winner"]["billing"] == "cpv"
    assert client.get("/admin/ads/auction/preview?userId=u5", headers=riya).status_code == 403


def test_personalization_off_for_teens_and_opt_out(client, admin, riya):
    setup(client, admin)
    advertiser(client, admin, riya, "Interest brand")
    cp = campaign(client, admin, riya, bid={"bidType": "cpm", "maxBid": 30000}, targeting={"interests": ["food"]})
    db = SessionLocal()
    adult = db.get(M.User, "u5"); adult.social = {**(adult.social or {}), "interests": ["food"]}; adult.profile = {**(adult.profile or {}), "birthDate": "1995-01-01", "teen": False}
    teen = db.get(M.User, "u6"); teen.social = {**(teen.social or {}), "interests": ["food"]}; teen.profile = {**(teen.profile or {}), "teen": True}
    db.commit(); db.close()
    a, t = login(client, "u5@demo.vibeloop.app"), login(client, "u6@demo.vibeloop.app")
    assert client.get("/me/ad-preferences", headers=a).json()["personalized"] is False   # never chose: off
    assert client.get("/ads/slot?place=feed", headers=a).json()["ad"] is None
    assert client.put("/me/ad-preferences", json={"personalized": True}, headers=a).json()["personalized"] is True
    assert client.get("/ads/slot?place=feed", headers=a).json()["ad"]["campaignId"] == cp["id"]
    tp = client.get("/me/ad-preferences", headers=t).json()
    assert tp["personalized"] is False and tp["canPersonalize"] is False
    assert client.put("/me/ad-preferences", json={"personalized": True}, headers=t).status_code == 403
    assert client.get("/ads/slot?place=feed", headers=t).json()["ad"] is None  # interest-targeted → never to teens
    assert client.put("/me/ad-preferences", json={"personalized": False}, headers=a).json()["personalized"] is False
    assert client.get("/ads/slot?place=feed", headers=a).json()["ad"] is None  # opted out → no interest targeting
    db = SessionLocal(); u = db.get(M.User, "u5")
    c = db.get(A.Campaign, cp["id"]); assert AU.quality(db, c, u, 0.01, AU.settings({})) == AU.quality(db, c, db.get(M.User, "u6"), 0.01, AU.settings({}))  # opted-out adult == teen: interests ignored
    db.close()


def test_row1479_the_daily_cap_is_checked_again_when_the_event_is_charged(client, admin, riya):
    """ONE LIST 1479: a slot served before the day's cap was reached can't charge past it."""
    from app.routes_advertisers import day
    setup(client, admin); advertiser(client, admin, riya, "Capped daily")
    cp = campaign(client, admin, riya, bid={"bidType": "cpm", "maxBid": 50000}, dailyCap=100)
    viewers = [login(client, f"u{i}@demo.vibeloop.app") for i in (5, 6)]
    slots = [client.get("/ads/slot?place=feed", headers=v).json()["ad"] for v in viewers]   # both served while nothing was spent
    assert all(s and s["campaignId"] == cp["id"] for s in slots)
    def spent(cost):
        with SessionLocal() as db:
            db.add(A.AdEvent(campaign_id=cp["id"], user_id="usr_riya", kind="impression", dedupe=f"t:{cost}:{M.now_ms()}", cost=cost, day=day(M.now_ms()))); db.commit()
    p = AU.unseal(slots[0]["token"], cp["id"], "u5", 3600, M.now_ms())["p"]
    spent(100 - min(p, 100) // 2 if p > 1 else 99)                       # less than one full charge is left today
    left = 100 - (100 - min(p, 100) // 2 if p > 1 else 99)
    ev = client.post(f"/ads/campaigns/{cp['id']}/event", json={"type": "impression", "token": slots[0]["token"]}, headers=viewers[0]).json()
    assert ev["counted"] and ev["cost"] == min(p, left)                    # charged only up to the cap
    ev2 = client.post(f"/ads/campaigns/{cp['id']}/event", json={"type": "impression", "token": slots[1]["token"]}, headers=viewers[1]).json()
    assert ev2 == {"counted": False, "reason": "daily cap reached"}       # the cap is full: nothing more today
    with SessionLocal() as db:
        from sqlalchemy import func, select
        assert db.scalar(select(func.sum(A.AdEvent.cost)).where(A.AdEvent.campaign_id == cp["id"], A.AdEvent.day == day(M.now_ms()))) <= 100


@pytest.fixture(autouse=True)
def _admin_personalization_on(monkeypatch):
    """R32 (1 Dec): personalised ads are the admin's switch, OFF by default (tests/test_personalized_admin_only.py).
    These cases test the per-person rules that apply once the admin has it on."""
    from app import ads_auction
    monkeypatch.setattr(ads_auction, "admin_personalization_on", lambda db=None: True)
