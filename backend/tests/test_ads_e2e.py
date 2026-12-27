"""vibeloop1 13 Dec: the Ads Manager journey end to end in test mode — personal account → ad account → sandbox wallet top-up →
Hush + Glow campaign with a zone → GST quote → submit → admin approve → feed slot → impression + click counted → spend billed →
monthly invoice → pause (no more delivery) → refund. Each step asserts; the step list is mirrored in .coord/ADS_E2E_13DEC.md."""
import pytest
from sqlalchemy import select, update
from app.db import SessionLocal
from app import models as M, models_ads as A, journal as J
from tests.conftest import login
from tests.test_ad_billing import setup, advertiser, in_prev, PREV, DAY, fake_provider  # noqa: F401  (fixture reused)
pytestmark = pytest.mark.usefixtures("dated")


def test_ads_manager_end_to_end(client, admin, riya):
    c = client
    setup(c, admin)                                                                  # 1 admin turns money + ads on (test keys)
    c.put("/admin/gst/settings", json={"enabled": True, "gstin": "33ABCDE1234F1Z5", "stateCode": "33", "rateBps": 1800}, headers=admin)
    c.put("/admin/ads/policy", json={"floorCpm": 1180000, "placements": ["feed", "hush_inbox"]}, headers=admin)
    assert c.get("/me", headers=riya).status_code == 200                             # 2 personal account
    a = advertiser(c, admin, riya)                                                   # 3 ad account + verified + 4 sandbox top-up
    db = SessionLocal()
    bal = sum(e.amount for e in db.scalars(select(A.AdWalletEntry).where(A.AdWalletEntry.advertiser_id == a["id"])))
    jb = J.balances(db, include_test=True)                                           # #33: the top-up is customer money, a liability, not revenue
    assert jb.get("revenue_ads", 0) == 0 and jb.get("advertiser_wallet", 0) == -500000, jb
    db.close(); assert bal == 500000
    now = M.now_ms(); tz = {"zone": {"states": ["TN"]}}
    q = c.post("/business/campaigns/quote", json={"budget": 300000, "startAt": now - 1000, "endAt": now + 7 * DAY,
                                                  "placements": ["feed", "hush_inbox"], "targeting": tz}, headers=riya)
    assert q.status_code == 200, q.text; q = q.json()                                # 5 quote with GST
    assert q["ok"], q["problems"]; assert q["gst"]["tax"] > 0 and q["rate"]["cpm"] > 0
    pid = c.post("/posts", json={"kind": "thought", "text": "ad"}, headers=riya).json()["id"]
    cp = c.post("/business/campaigns", json={"name": "E2E", "postId": pid, "budget": 300000, "startAt": now - 1000, "endAt": now + 7 * DAY,
                                              "placements": ["feed", "hush_inbox"], "targeting": tz}, headers=riya)
    assert cp.status_code == 200, cp.text; cid = cp.json()["id"]                     # 6 campaign: Glow feed + Hush inbox, TN zone
    c.put(f"/business/campaigns/{cid}/bid", json={"bidType": "cpm", "maxBid": 1500000}, headers=riya)
    r = c.post(f"/business/campaigns/{cid}/submit", headers=riya); assert r.status_code == 200, r.text   # 7 submit
    r = c.post(f"/admin/campaigns/{cid}/review", json={"action": "approve"}, headers=admin); assert r.status_code == 200, r.text  # 8 approve
    db = SessionLocal(); db.execute(update(M.User).where(M.User.email.like("u%@demo.vibeloop.app")).values(state="TN")); db.commit(); db.close()
    v = login(c, "u5@demo.vibeloop.app")
    s = c.get("/ads/slot?place=feed", headers=v).json()["ad"]; assert s and s["campaignId"] == cid, s   # 9 delivered to a feed slot
    imp = c.post(f"/ads/campaigns/{cid}/event", json={"type": "impression", "token": s["token"]}, headers=v).json()
    clk = c.post(f"/ads/campaigns/{cid}/event", json={"type": "click", "token": s["token"]}, headers=v)
    assert imp["cost"] == 1180 and clk.status_code == 200                            # 10 counted, 11 spend billed (₹11.80 floor)
    assert c.get(f"/business/campaigns/{cid}/report", headers=riya).status_code == 200    # small counts may be shown as a range (ad_numbers.quiet)
    db = SessionLocal(); row = db.get(A.Campaign, cid); assert (row.impressions, row.clicks) == (1, 1); db.close()
    db = SessionLocal()
    db.execute(update(A.AdWalletEntry).where(A.AdWalletEntry.advertiser_id == a["id"], A.AdWalletEntry.kind == "spend").values(at=in_prev())); db.commit(); db.close()
    inv = c.post(f"/admin/ads/invoices/run?month={PREV}", headers=admin).json()["issued"]   # 12 invoice
    assert inv and inv[0]["gross"] == 1180 and inv[0]["number"].startswith("VL/")
    assert c.get(f"/business/invoices/{inv[0]['id']}", headers=riya).status_code == 200
    h = c.get("/ads/slot?place=hush_inbox", headers=login(c, "u6@demo.vibeloop.app")).json()["ad"]
    assert h and h["campaignId"] == cid, h                                           # 9b the same campaign fills a Hush slot
    r = c.post(f"/business/campaigns/{cid}/pause", headers=riya); assert r.status_code == 200, r.text   # 13 pause
    s2 = c.get("/ads/slot?place=feed", headers=login(c, "u4@demo.vibeloop.app")).json()["ad"]
    assert not s2 or s2["campaignId"] != cid
    r = c.post(f"/admin/campaigns/{cid}/refund", json={"amount": 1180, "reason": "e2e check", "idempotencyKey": "e2e-rf-1"}, headers=admin)
    assert r.status_code == 200, r.text                                              # 14 refund
    db = SessionLocal()
    assert sum(e.amount for e in db.scalars(select(A.AdWalletEntry).where(A.AdWalletEntry.advertiser_id == a["id"]))) == 500000
    assert J.trial_balance(db, include_test=True)["balanced"]; db.close()
