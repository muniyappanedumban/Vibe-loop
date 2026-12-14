import pytest
from sqlalchemy import select
from app.db import SessionLocal
from app import models as M
from app import models_ads as A
from app.routes_money import mark_paid
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")   # who buys and sells here is an adult; the seed's people have no date

DAY = 86_400_000
BIZ = {"businessName": "Chai Corner", "email": "ads@chai.example", "category": "food"}


@pytest.fixture(autouse=True)
def fake_provider(monkeypatch):
    from app.providers import razorpay
    monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: {"ref": "pl_" + k["order_id"], "url": "https://rzp.example/" + k["order_id"]})

def on(c, admin, **pol):
    c.put("/admin/money/settings", json={"money": True, "ads": True, "reason": "test setup"}, headers=admin)
    c.put("/admin/integrations", json={"razorpay": {"keyId": "rzp_test_x", "keySecret": "s", "webhookSecret": "w"}}, headers=admin)
    if pol: assert c.put("/admin/ads/policy", json=pol, headers=admin).status_code == 200

def business(c, admin, h):
    a = c.post("/business/account", json=BIZ, headers=h).json()
    c.post(f"/admin/advertisers/{a['id']}/verify", json={"status": "verified"}, headers=admin)
    return a

def fund(c, h, amount):
    r = c.post("/business/wallet/topup", json={"amount": amount}, headers=h).json()
    db = SessionLocal(); mark_paid(db, r["orderId"], "razorpay"); db.commit(); db.close()

def post(c, h, text="Try our masala chai"):
    return c.post("/posts", json={"kind": "thought", "text": text}, headers=h).json()["id"]

def campaign(c, h, pid, **kw):
    now = M.now_ms()
    body = {"name": "Chai week", "postId": pid, "budget": 100000, "startAt": now - 1000, "endAt": now + 7 * DAY, **kw}
    r = c.post("/business/campaigns", json=body, headers=h); assert r.status_code == 200, r.text; return r.json()


def test_account_verification_and_topup_wallet(client, admin, riya):
    on(client, admin)
    a = client.post("/business/account", json=BIZ, headers=riya).json()
    assert a["status"] == "pending" and client.post("/business/account", json=BIZ, headers=riya).status_code == 409
    assert client.post("/business/wallet/topup", json={"amount": 100000}, headers=riya).status_code == 403  # not verified
    assert client.post(f"/admin/advertisers/{a['id']}/verify", json={"status": "verified"}, headers=riya).status_code == 403
    client.post(f"/admin/advertisers/{a['id']}/verify", json={"status": "verified"}, headers=admin)
    assert client.post("/business/wallet/topup", json={"amount": 1000}, headers=riya).status_code == 400  # below minimum
    fund(client, riya, 200000)
    acc = client.get("/business/account", headers=riya).json()
    assert acc["wallet"] == 200000 and acc["walletHistory"][0]["kind"] == "topup"
    inc = client.get("/admin/money/income", headers=admin).json()
    assert inc["totals"]["ads"] == 0  # top-up is not revenue until spent


def test_campaign_review_delivery_cpm_and_reporting(client, admin, riya):
    on(client, admin, cpmRate=20000, maxPerUserDay=10)
    business(client, admin, riya)
    pid = post(client, riya)
    c = campaign(client, riya, pid)
    assert client.post(f"/business/campaigns/{c['id']}/submit", headers=riya).status_code == 402  # empty wallet
    fund(client, riya, 200000)
    assert client.post(f"/business/campaigns/{c['id']}/submit", headers=riya).json()["status"] == "pending"
    viewer = login(client, "u4@demo.vibeloop.app")
    assert client.get("/ads/slot?place=feed", headers=viewer).json()["ad"] is None or "campaignId" not in client.get("/ads/slot?place=feed", headers=viewer).json()["ad"]
    assert client.post(f"/admin/campaigns/{c['id']}/review", json={"action": "reject"}, headers=admin).status_code == 400  # needs a note
    r = client.post(f"/admin/campaigns/{c['id']}/review", json={"action": "approve"}, headers=admin).json()
    assert r["status"] == "approved" and r["cpmRate"] == 20000
    slot = client.get("/ads/slot?place=feed", headers=viewer).json()
    assert slot["ad"]["campaignId"] == c["id"] and slot["ad"]["label"] == "Sponsored" and slot["ad"]["post"]["id"] == pid
    assert client.get("/ads/slot?place=chat_list", headers=viewer).json()["ad"] is None  # never in Hush
    e1 = client.post(f"/ads/campaigns/{c['id']}/event", json={"type": "impression", "session": "s1", "token": slot["ad"]["token"]}, headers=viewer).json()
    e2 = client.post(f"/ads/campaigns/{c['id']}/event", json={"type": "impression", "session": "s1", "token": slot["ad"]["token"]}, headers=viewer).json()
    assert e1["counted"] and e1["billing"] == "cpm" and 0 < e1["cost"] <= 20 and e2["counted"] is False  # charged the auction's cleared price; deduped within the hour
    p = e1["cost"]
    assert client.post(f"/ads/campaigns/{c['id']}/event", json={"type": "click", "token": slot["ad"]["token"]}, headers=viewer).json()["counted"] is True
    rep = client.get(f"/business/campaigns/{c['id']}/report", headers=riya).json()
    assert rep["impressions"] == 1 and rep["clicks"] == 1 and rep["ctr"] == 1.0 and rep["spent"] == p and rep["reach"] == 1 and rep["status"] == "active"
    assert client.get("/business/account", headers=riya).json()["wallet"] == 200000 - p
    assert client.get("/admin/money/income", headers=admin).json()["totals"]["ads"] == p
    # refund invalid traffic back to the wallet
    assert client.post(f"/admin/campaigns/{c['id']}/refund", json={"amount": 999, "reason": "bot", "idempotencyKey": "rf-adw-0001"}, headers=admin).status_code == 400
    client.post(f"/admin/campaigns/{c['id']}/refund", json={"amount": p, "reason": "bot traffic", "idempotencyKey": "rf-adw-0002"}, headers=admin)
    assert client.get("/business/account", headers=riya).json()["wallet"] == 200000
    inv = client.get(f"/admin/advertisers/{c['advertiserId']}/invoice", headers=admin).json()
    assert inv["topups"] == 200000 and inv["spend"] == p and inv["refunds"] == p and inv["closing"] == 200000


def test_targeting_teens_frequency_and_pause(client, admin, riya):
    on(client, admin, maxPerUserDay=1)
    business(client, admin, riya); fund(client, riya, 300000)
    pid = post(client, riya)
    c = campaign(client, riya, pid, targeting={"countries": ["IN"], "adultsOnly": True})
    client.post(f"/business/campaigns/{c['id']}/submit", headers=riya)
    client.post(f"/admin/campaigns/{c['id']}/review", json={"action": "approve"}, headers=admin)
    viewer = login(client, "u4@demo.vibeloop.app")
    db = SessionLocal(); u = db.get(M.User, "u4"); u.profile = {**(u.profile or {}), "birthDate": "1995-01-01", "teen": False, "country": "IN"}; db.commit(); db.close()
    sl = client.get("/ads/slot?place=feed", headers=viewer).json(); assert sl["ad"]["campaignId"] == c["id"]
    client.post(f"/ads/campaigns/{c['id']}/event", json={"type": "impression", "token": sl["ad"]["token"]}, headers=viewer)
    assert (client.get("/ads/slot?place=feed", headers=viewer).json()["ad"] or {}).get("campaignId") is None  # daily cap 1 reached
    db = SessionLocal(); u = db.get(M.User, "u4"); u.profile = {**u.profile, "teen": True}; db.commit(); db.close()
    teen = login(client, "u5@demo.vibeloop.app")
    db = SessionLocal(); t = db.get(M.User, "u5"); t.profile = {**(t.profile or {}), "teen": True, "birthDate": "2012-01-01"}; db.commit(); db.close()
    assert (client.get("/ads/slot?place=feed", headers=teen).json()["ad"] or {}).get("campaignId") is None  # adults only
    assert client.post(f"/business/campaigns/{c['id']}/pause", headers=riya).json()["status"] == "paused"
    assert client.post(f"/admin/campaigns/{c['id']}/review", json={"action": "resume"}, headers=admin).json()["status"] == "approved"


def test_fixed_price_and_validation(client, admin, riya):
    on(client, admin)
    business(client, admin, riya); fund(client, riya, 100000)
    other = post(client, login(client, "u4@demo.vibeloop.app"), "not yours")
    assert client.post("/business/campaigns", json={"name": "xx", "postId": other, "budget": 60000, "startAt": 1, "endAt": 2}, headers=riya).status_code == 400
    pid = post(client, riya)
    assert client.post("/business/campaigns", json={"name": "xx", "postId": pid, "budget": 60000, "startAt": 1, "endAt": 2, "placements": ["chat_list"]}, headers=riya).status_code == 422
    assert client.post("/business/campaigns", json={"name": "xx", "postId": pid, "budget": 60000, "startAt": 1, "endAt": 2, "targeting": {"mood": "sad"}}, headers=riya).status_code == 400
    c = campaign(client, riya, pid, pricing="fixed", budget=80000)
    client.post(f"/business/campaigns/{c['id']}/submit", headers=riya)
    client.post(f"/admin/campaigns/{c['id']}/review", json={"action": "approve"}, headers=admin)
    client.get("/ads/slot?place=feed", headers=login(client, "u4@demo.vibeloop.app"))  # starts the campaign
    db = SessionLocal(); cc = db.get(A.Campaign, c["id"]); st, spent = cc.status, cc.spent; db.close()
    assert st == "active" and spent == 80000
    assert client.get("/business/account", headers=riya).json()["wallet"] == 20000
    assert client.put("/admin/ads/policy", json={"placements": ["chat_list"]}, headers=admin).status_code == 400


def test_event_needs_a_sealed_token(client, admin, riya):
    """Audit #112: a forged/missing token never counts or charges (no wallet draining)."""
    on(client, admin); business(client, admin, riya); fund(client, riya, 100000)
    c = campaign(client, riya, post(client, riya)); client.post(f"/business/campaigns/{c['id']}/submit", headers=riya)
    client.post(f"/admin/campaigns/{c['id']}/review", json={"action": "approve"}, headers=admin)
    viewer = login(client, "u4@demo.vibeloop.app")
    for body in ({"type": "impression"}, {"type": "impression", "token": "forged"}, {"type": "click", "token": "x" * 40}):
        assert client.post(f"/ads/campaigns/{c['id']}/event", json=body, headers=viewer).json()["counted"] is False
    other = login(client, "u6@demo.vibeloop.app")
    tok = client.get("/ads/slot?place=feed", headers=viewer).json()["ad"]["token"]
    assert client.post(f"/ads/campaigns/{c['id']}/event", json={"type": "impression", "token": tok}, headers=other).json()["counted"] is False  # someone else's token
    assert client.get("/business/account", headers=riya).json()["wallet"] == 100000


def test_ads_desk_list_returns_ad_campaigns_not_notification_campaigns(client, admin, riya):
    """HGV2-D1: GET /admin/campaigns belongs to notification campaigns; the Ads Desk list lives at /admin/ad-campaigns."""
    on(client, admin); business(client, admin, riya); fund(client, riya, 500000)
    c = campaign(client, riya, post(client, riya))
    client.post("/admin/campaigns", json={"title": "Diwali drop", "body": "New stickers are live"}, headers=admin)
    ads = client.get("/admin/ad-campaigns", headers=admin).json()
    assert [x["id"] for x in ads] == [c["id"]] and ads[0]["advertiser"]
    assert c["id"] not in [x.get("id") for x in client.get("/admin/campaigns", headers=admin).json()]
    assert client.get("/admin/ad-campaigns", headers=riya).status_code == 403


def test_row1449_no_age_or_gender_targeting_for_jobs(client, admin, riya):      # ONE LIST 1449; since 14 Dec other ads may choose, behind switches that start OFF
    on(client, admin); business(client, admin, riya); fund(client, riya, 300000); pid = post(client, riya)
    def ask(bad):
        return client.post("/business/campaigns", headers=riya, json={"name": "Hiring", "type": "sponsored_post", "postId": pid, "placements": ["feed"],
                           "pricing": "cpm", "budget": 100000, "dailyCap": 50000, "startAt": M.now_ms(), "endAt": M.now_ms() + 7 * 86_400_000, "targeting": {"countries": ["IN"], "category": "jobs", **bad}})
    for bad in ({"ageMin": 25}, {"ages": [18, 30]}, {"genders": ["m"]}):
        r = ask(bad); assert r.status_code in (400, 422) and "Unsupported targeting" in r.text and next(iter(bad)) in r.text, (bad, r.text[:120])
    for bad in ({"gender": "women"}, {"age": {"min": 25, "max": 40}}):      # the switches are OFF; test_shop_people proves a jobs ad is refused with them ON too
        r = ask(bad); assert r.status_code == 400 and "turned off by LoopVib" in r.text, (bad, r.text[:120])
    ok = client.post("/business/campaigns", headers=riya, json={"name": "Hiring", "type": "sponsored_post", "postId": pid, "placements": ["feed"], "pricing": "cpm", "budget": 100000,
                     "dailyCap": 50000, "startAt": M.now_ms(), "endAt": M.now_ms() + 7 * 86_400_000, "targeting": {"countries": ["IN"], "category": "jobs"}})
    assert ok.status_code == 200, ok.text[:160]      # the same jobs ad without age/gender is accepted: the refusals above are about those keys only


def test_money_game_ads_are_refused_and_never_served(client, admin, riya):
    """R125 row 19 (Online Gaming Act 2025): ads for online money games / gambling are refused, and one saved before the rule is never served."""
    on(client, admin)
    business(client, admin, riya); fund(client, riya, 300000)
    pid = post(client, riya); now = M.now_ms()
    for cat in ("gambling", "online_money_games", "Gambling", " betting ", "Casino", "online-money games", "rummy", "Poker"):
        r = client.post("/business/campaigns", json={"name": "Win big", "postId": pid, "budget": 100000, "startAt": now - 1000, "endAt": now + DAY,
                                                     "targeting": {"countries": ["IN"], "category": cat}}, headers=riya)
        assert r.status_code == 400 and "Online Gaming Act" in r.text, r.text
    c = campaign(client, riya, pid, targeting={"countries": ["IN"]})
    client.post(f"/business/campaigns/{c['id']}/submit", headers=riya)
    client.post(f"/admin/campaigns/{c['id']}/review", json={"action": "approve"}, headers=admin)
    viewer = login(client, "u4@demo.vibeloop.app")
    db = SessionLocal(); u = db.get(M.User, "u4"); u.profile = {**(u.profile or {}), "birthDate": "1995-01-01", "teen": False, "country": "IN"}; db.commit(); db.close()
    assert client.get("/ads/slot?place=feed", headers=viewer).json()["ad"]["campaignId"] == c["id"]   # a lawful ad serves
    db = SessionLocal(); x = db.get(A.Campaign, c["id"]); x.targeting = {**(x.targeting or {}), "category": "gambling"}; db.commit(); db.close()   # as saved before the rule
    assert (client.get("/ads/slot?place=feed", headers=viewer).json()["ad"] or {}).get("campaignId") != c["id"]


def test_gambling_has_no_staff_override_and_is_never_charged(client, admin, riya):
    """R127: one saved before the rule can't be sent in, approved or resumed, and a fixed price isn't taken for an ad that can't be shown."""
    on(client, admin); business(client, admin, riya); fund(client, riya, 300000); pid = post(client, riya)
    def put(cid, status, cat="Teen Patti"):
        with SessionLocal() as db: x = db.get(A.Campaign, cid); x.targeting = {**(x.targeting or {}), "category": cat}; x.status = status; db.commit()
    c = campaign(client, riya, pid, pricing="fixed")["id"]; before = client.get("/business/account", headers=riya).json()["wallet"]
    for status, url, who, body in (("draft", f"/business/campaigns/{c}/submit", riya, None), ("pending", f"/admin/campaigns/{c}/review", admin, {"action": "approve"}),
                                   ("paused", f"/business/campaigns/{c}/resume", riya, None), ("paused", f"/admin/campaigns/{c}/review", admin, {"action": "resume"})):
        put(c, status); assert client.post(url, headers=who, json=body).status_code == 400, (status, url)
    put(c, "approved"); client.get("/ads/slot?place=feed", headers=login(client, "u4@demo.vibeloop.app"))
    with SessionLocal() as db: assert db.get(A.Campaign, c).status == "rejected"
    with SessionLocal() as db: x = db.get(A.Campaign, c); x.status, x.spent = "active", x.budget; db.commit()      # running since before the rule, and already paid
    client.get("/ads/slot?place=feed", headers=login(client, "u5@demo.vibeloop.app"))
    with SessionLocal() as db:
        assert db.get(A.Campaign, c).status == "rejected"
        assert any("refund by hand" in x for x in db.scalars(select(M.Audit.detail).where(M.Audit.action == "campaign.gambling_stopped")))
        assert any("what you paid" in x for x in db.scalars(select(M.Notice.body).where(M.Notice.user_id == "usr_riya")))
    assert client.get("/business/account", headers=riya).json()["wallet"] == before
    r = client.post("/business/campaigns", headers=riya, json={"name": "x", "postId": pid, "budget": 100000, "startAt": M.now_ms(), "endAt": M.now_ms() + DAY, "targeting": {"category": "gamblng"}})
    assert r.status_code == 400      # a misspelt category isn't a known one

def test_a_fixed_price_ad_is_shown_after_it_is_paid(client, admin, riya):
    """vibeloop5, 3 Dec: the whole budget is taken at the start, and then "budget spent" hid the ad from everybody."""
    on(client, admin); business(client, admin, riya); fund(client, riya, 300000)
    c = campaign(client, riya, post(client, riya), pricing="fixed")
    client.post(f"/business/campaigns/{c['id']}/submit", headers=riya); client.post(f"/admin/campaigns/{c['id']}/review", json={"action": "approve"}, headers=admin)
    for who in ("u4", "u5"):
        v = login(client, f"{who}@demo.vibeloop.app"); ad = client.get("/ads/slot?place=feed", headers=v).json()["ad"]
        assert ad and ad["campaignId"] == c["id"], who
    with SessionLocal() as db: x = db.get(A.Campaign, c["id"]); assert (x.status, x.spent) == ("active", x.budget)
