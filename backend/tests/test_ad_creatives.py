import pytest
from app.db import SessionLocal
from app import models as M
from app.routes_money import mark_paid
from tests.conftest import login
pytestmark = pytest.mark.usefixtures("dated")   # who buys and sells here is an adult; the seed's people have no date

DAY = 86_400_000
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


@pytest.fixture(autouse=True)
def fake_provider(monkeypatch):
    from app.providers import razorpay
    monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: {"ref": "pl_" + k["order_id"], "url": "https://rzp.example/x"})

def setup(c, admin, h, placements=("feed",)):
    c.put("/admin/money/settings", json={"money": True, "ads": True, "reason": "test setup"}, headers=admin)
    c.put("/admin/integrations", json={"razorpay": {"keyId": "rzp_test_x", "keySecret": "s", "webhookSecret": "w"}}, headers=admin)
    c.put("/admin/ads/policy", json={"maxPerUserDay": 50, "maxPerSession": 20, "placements": ["feed", "explore", "flicks", "blinks"]}, headers=admin)
    a = c.post("/business/account", json={"businessName": "Dosa Corner", "email": "a@b.co", "category": "food"}, headers=h).json()
    c.post(f"/admin/advertisers/{a['id']}/verify", json={"status": "verified"}, headers=admin)
    o = c.post("/business/wallet/topup", json={"amount": 500000}, headers=h).json()
    db = SessionLocal(); mark_paid(db, o["orderId"], "razorpay"); db.commit(); db.close()
    now = M.now_ms()
    cp = c.post("/business/campaigns", json={"name": "Camp", "type": "profile_promotion", "budget": 300000, "startAt": now - 1000, "endAt": now + 7 * DAY,
                                             "placements": list(placements)}, headers=h).json()
    return a, cp

def go_live(c, admin, h, cp):
    c.post(f"/business/campaigns/{cp['id']}/submit", headers=h); c.post(f"/admin/campaigns/{cp['id']}/review", json={"action": "approve"}, headers=admin)

def upload(c, h):
    return c.post("/media", files={"file": ("a.png", PNG, "image/png")}, headers=h).json()["id"]

def video(owner, dur):
    db = SessionLocal(); mid = M.nid("v").replace("_", ""); db.add(M.MediaFile(id=mid, owner_id=owner, mime="video/mp4", size=10, kind="video", duration_sec=dur)); db.commit(); db.close()
    return mid


def test_formats_validation_and_brand_safety(client, admin, riya):
    a, cp = setup(client, admin, riya)
    img = upload(client, riya)
    base = f"/business/campaigns/{cp['id']}/creatives"
    assert client.post(base, json={"format": "carousel", "media": [{"mediaId": img}], "url": "https://x.in"}, headers=riya).status_code == 400  # needs 2+
    assert client.post(base, json={"format": "image", "media": [{"mediaId": img}], "url": "http://x.in"}, headers=riya).status_code == 400
    assert client.post(base, json={"format": "flick", "media": [{"mediaId": video(a["ownerId"], 30)}]}, headers=riya).status_code == 400  # campaign isn't in flicks
    assert client.post(base, json={"format": "video", "media": [{"mediaId": video(a["ownerId"], 90)}], "url": "https://x.in"}, headers=riya).status_code == 400
    bob = login(client, "u4@demo.vibeloop.app")
    assert client.post(base, json={"format": "image", "media": [{"mediaId": upload(client, bob)}], "url": "https://x.in"}, headers=riya).status_code == 400  # not yours
    bad = client.post(base, json={"format": "image", "title": "Guaranteed returns", "media": [{"mediaId": img}], "url": "https://x.in"}, headers=riya).json()
    assert any(f["code"] == "blocked_term" for f in bad["safety"]["flags"])
    r = client.post(f"/business/creatives/{bad['id']}/submit", headers=riya)
    assert r.status_code == 400 and "blocked term" in r.json()["detail"]
    ok = client.post(base, json={"format": "carousel", "title": "FREE dosa today", "media": [{"mediaId": img}, {"mediaId": upload(client, riya), "headline": "Masala"}],
                                 "url": "https://dosa.example.in", "cta": "Shop now"}, headers=riya).json()
    assert [f["code"] for f in ok["safety"]["flags"]] == ["claim_term"] and ok["placements"] == ["feed", "explore"]
    assert client.post(f"/business/creatives/{ok['id']}/submit", headers=riya).json()["status"] == "pending"
    q = client.get("/admin/ads/creatives", headers=admin).json()["creatives"]
    assert [x["id"] for x in q] == [ok["id"]] and q[0]["advertiser"] == "Dosa Corner"
    assert client.post(f"/admin/ads/creatives/{ok['id']}/review", json={"action": "reject"}, headers=admin).status_code == 400  # say why
    client.put("/admin/ads/brand-safety", json={"blockedTerms": ["guaranteed returns"], "reviewTerms": [], "blockedDomains": ["dosa.example.in"]}, headers=admin)
    assert client.post(f"/admin/ads/creatives/{ok['id']}/review", json={"action": "approve"}, headers=admin).status_code == 400  # domain now blocked
    assert client.get("/admin/ads/creatives", headers=riya).status_code == 403


def test_an_ad_shows_its_own_words_and_page(client, admin, riya):
    """Apps read title, body, cta and url of the ad itself: an approved ad without them had no text and no button."""
    _, cp = setup(client, admin, riya); go_live(client, admin, riya, cp); v = login(client, "u5@demo.vibeloop.app")
    cr = client.post(f"/business/campaigns/{cp['id']}/creatives", headers=riya, json={"format": "image", "title": "Masala dosa", "body": "Hot till 11", "cta": "Order now",
                     "url": "https://dosa.example.in", "media": [{"mediaId": upload(client, riya)}]}).json()
    client.post(f"/business/creatives/{cr['id']}/submit", headers=riya)
    assert client.post(f"/admin/ads/creatives/{cr['id']}/review", json={"action": "approve"}, headers=admin).status_code == 200
    ad = client.get("/ads/slot?place=feed", headers=v).json()["ad"]
    assert [ad[k] for k in ("title", "body", "cta", "url")] == ["Masala dosa", "Hot till 11", "Order now", "https://dosa.example.in"]
    with SessionLocal() as db:      # only a title: the campaign's older text isn't put under it
        from app.routes_advertisers import A
        c = db.get(A.Campaign, cp["id"]); c.creative = {**(c.creative or {}), "title": "Old", "body": "Old text"}
        from app.routes_ad_creatives import AdCreative
        db.get(AdCreative, cr["id"]).body = ""; db.commit()
    ad = client.get("/ads/slot?place=feed", headers=v).json()["ad"]; assert ad["title"] == "Masala dosa" and not ad["body"]


def test_only_approved_creative_serves_and_edit_resets(client, admin, riya):
    a, cp = setup(client, admin, riya, placements=("feed", "flicks"))
    go_live(client, admin, riya, cp)
    v = login(client, "u5@demo.vibeloop.app")
    assert client.get("/ads/slot?place=feed", headers=v).json()["ad"]["format"] == "sponsored_post"  # legacy: no creatives
    r = client.post(f"/business/campaigns/{cp["id"]}/creatives", json={"format": "flick", "title": "Hot dosas", "cta": "Learn more", "url": "https://dosa.example/menu", "media": [{"mediaId": video(a["ownerId"], 20)}]}, headers=riya)
    assert r.status_code == 200, r.text; fl = r.json()
    assert client.get("/ads/slot?place=flicks", headers=v).json()["ad"] is None  # has creatives, none approved
    client.post(f"/business/creatives/{fl['id']}/submit", headers=riya)
    client.post(f"/admin/ads/creatives/{fl['id']}/review", json={"action": "approve"}, headers=admin)
    s = client.get("/ads/slot?place=flicks", headers=v).json()["ad"]
    assert s["format"] == "flick" and s["creative"]["media"][0]["kind"] == "video" and "status" not in s["creative"]
    assert (s["title"], s["url"]) == ("Hot dosas", "https://dosa.example/menu")      # people see the words that were reviewed
    assert client.get("/ads/slot?place=feed", headers=v).json()["ad"] is None  # a flick doesn't fit the feed
    client.put("/admin/promotions/settings", json={"formats": {"flick": False}}, headers=admin)  # Promotion Centre format switch
    assert client.get("/ads/slot?place=flicks", headers=v).json()["ad"] is None  # a format that is off is never served
    client.put("/admin/promotions/settings", json={"formats": {"flick": True}}, headers=admin)
    assert client.get("/ads/slot?place=flicks", headers=v).json()["ad"]["format"] == "flick"
    client.put(f"/business/creatives/{fl['id']}", json={"format": "flick", "media": [{"mediaId": video(a["ownerId"], 25)}]}, headers=riya)
    assert client.get("/ads/slot?place=flicks", headers=login(client, "u6@demo.vibeloop.app")).json()["ad"] is None  # edited → re-review


def test_lead_form_consent_once_encrypted_and_teens_excluded(client, admin, riya):
    a, cp = setup(client, admin, riya)
    go_live(client, admin, riya, cp)
    base = f"/business/campaigns/{cp['id']}/creatives"
    assert client.post(base, json={"format": "lead_form", "media": [{"mediaId": upload(client, riya)}], "leadForm": {"fields": ["name", "ssn"], "privacyUrl": "https://p.in"}}, headers=riya).status_code == 400
    lf = client.post(base, json={"format": "lead_form", "title": "Catering quote", "cta": "Sign up", "media": [{"mediaId": upload(client, riya)}],
                                 "leadForm": {"fields": ["name", "phone"], "privacyUrl": "https://dosa.in/privacy"}}, headers=riya).json()
    client.post(f"/business/creatives/{lf['id']}/submit", headers=riya)
    client.post(f"/admin/ads/creatives/{lf['id']}/review", json={"action": "approve"}, headers=admin)
    v = login(client, "u5@demo.vibeloop.app")
    url = f"/ads/creatives/{lf['id']}/lead"
    assert client.post(url, json={"fields": {"name": "Asha", "phone": "9876543210"}, "consent": True}, headers=v).status_code == 404  # never shown
    s = client.get("/ads/slot?place=feed", headers=v).json()["ad"]
    assert s["format"] == "lead_form" and s["creative"]["leadForm"]["fields"] == ["name", "phone"] and 0 < s["creative"]["leadForm"]["keptDays"] <= 90
    client.post(f"/ads/campaigns/{cp['id']}/event", json={"type": "impression", "token": s["token"]}, headers=v)
    assert client.post(url, json={"fields": {"name": "Asha", "phone": "98765"}, "consent": True}, headers=v).status_code == 400
    assert client.post(url, json={"fields": {"name": "Asha", "phone": "9876543210"}, "consent": False}, headers=v).status_code == 400
    assert client.post(url, json={"fields": {"name": "Asha", "phone": "9876543210"}, "consent": True}, headers=v).json()["submitted"]
    assert client.post(url, json={"fields": {"name": "Asha", "phone": "9876543210"}, "consent": True}, headers=v).json()["duplicate"]
    from app.routes_ad_creatives import AdLead
    db = SessionLocal(); raw = db.query(AdLead).one().data
    t = db.get(M.User, "u6"); t.profile = {**(t.profile or {}), "teen": True}; db.commit(); db.close()
    assert "9876543210" not in raw  # encrypted at rest
    leads = client.get("/business/leads", headers=riya).json()["leads"]
    assert leads[0]["fields"] == {"name": "Asha", "phone": "9876543210"}
    assert client.get("/ads/slot?place=feed", headers=login(client, "u6@demo.vibeloop.app")).json()["ad"] is None  # teens never get lead forms


def test_click_to_chat_opens_dm_with_business(client, admin, riya):
    a, cp = setup(client, admin, riya)
    go_live(client, admin, riya, cp)
    base = f"/business/campaigns/{cp['id']}/creatives"
    assert client.post(base, json={"format": "click_to_chat", "media": [{"mediaId": upload(client, riya)}]}, headers=riya).status_code == 400  # needs 'Message us'
    cr = client.post(base, json={"format": "click_to_chat", "cta": "Message us", "title": "Order on chat", "media": [{"mediaId": upload(client, riya)}]}, headers=riya).json()
    client.post(f"/business/creatives/{cr['id']}/submit", headers=riya)
    client.post(f"/admin/ads/creatives/{cr['id']}/review", json={"action": "approve"}, headers=admin)
    v = login(client, "u5@demo.vibeloop.app")
    s = client.get("/ads/slot?place=feed", headers=v).json()["ad"]
    assert (s["title"], s["cta"], s["creative"]["cta"]) == ("Order on chat", "Learn more", "Message us") and not s["url"]      # `cta` only names what a link can do
    client.post(f"/ads/campaigns/{cp['id']}/event", json={"type": "impression", "token": s["token"]}, headers=v)
    db = SessionLocal(); t = db.get(M.User, "u6"); t.profile = {**(t.profile or {}), "birthDate": "2012-01-01", "teen": True}; db.commit(); db.close()
    teen = login(client, "u6@demo.vibeloop.app"); assert client.get("/ads/slot?place=feed", headers=teen).json()["ad"] is None      # a business never gets a chat with a minor from an ad
    assert client.post(f"/ads/creatives/{cr['id']}/chat", headers=teen).status_code == 404
    r = client.post(f"/ads/creatives/{cr['id']}/chat", headers=v)
    assert r.status_code in (200, 403), r.text  # 403 only if the business owner accepts friends-only messages
    if r.status_code == 200:
        assert r.json()["convId"] and r.json()["business"] == "Dosa Corner"
        assert client.post(f"/ads/creatives/{cr['id']}/chat", headers=v).json()["convId"] == r.json()["convId"]


def test_row1554_an_ad_never_reads_like_a_notice_from_vibeloop(client, admin, riya):
    """ONE LIST 1554 (shared check with promotions, vibeloop5): title, body, button and card headlines; look-alikes too."""
    a, cp = setup(client, admin, riya)
    img = upload(client, riya); base = f"/business/campaigns/{cp['id']}/creatives"
    def code(**k): return client.post(base, json={"format": "image", "media": [{"mediaId": img, **k.pop("card", {})}], "url": "https://x.in", **k}, headers=riya)
    for k in ({"title": "V1be-L00p rewards"}, {"body": "Your account is limited"}, {"title": "Action required"}, {"card": {"headline": "Official notice"}}):
        r = code(**k); assert r.status_code == 400 and "VibeLoop notice" in r.text, (k, r.text[:120])
    assert code(title="Official store sale", body="50% off").status_code == 200
