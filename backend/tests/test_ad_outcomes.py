"""R135 §8: pay per lead / install / download — billed once per outcome, ever; disputes; duplicate refunds once (money reader vibeloop5)."""
import pytest
from sqlalchemy import select
from app import models as M, models_ads as A, ad_outcomes as AO
from app.db import SessionLocal
from tests.conftest import login
from tests.test_ad_creatives import setup, go_live, upload, fake_provider  # noqa: F401  (autouse: no real payment provider is ever called)

pytestmark = pytest.mark.usefixtures("dated")

def outcomes_on(c, admin):
    assert c.put("/admin/config/base", headers=admin, json={"features": {"adsManager": True, "adsOutcomeBilling": True}}).status_code == 200
    c.put("/admin/money/settings", json={"money": True, "ads": True, "reason": "test setup"}, headers=admin)   # the base PUT replaces the feature map: ads back on

def lead_campaign(client, admin, riya, bid=10000):   # ₹100 a lead: 10000 × 0.01 × 0.1 × 1000 = floor
    a, cp = setup(client, admin, riya); go_live(client, admin, riya, cp)
    outcomes_on(client, admin)
    assert client.put(f"/business/campaigns/{cp['id']}/bid", headers=riya, json={"bidType": "cpl", "maxBid": bid}).status_code == 200, "bid"
    lf = client.post(f"/business/campaigns/{cp['id']}/creatives", json={"format": "lead_form", "title": "Quote", "cta": "Sign up", "media": [{"mediaId": upload(client, riya)}],
                     "leadForm": {"fields": ["name", "phone"], "privacyUrl": "https://dosa.in/privacy"}}, headers=riya).json()
    client.post(f"/business/creatives/{lf['id']}/submit", headers=riya); client.post(f"/admin/ads/creatives/{lf['id']}/review", json={"action": "approve"}, headers=admin)
    return cp, lf

def lead(client, cp, lf, who):
    v = login(client, who); r = client.get("/ads/slot?place=feed", headers=v).json(); assert "ad" in r, r; s = r["ad"]
    if not s: return None
    client.post(f"/ads/campaigns/{cp['id']}/event", json={"type": "impression", "token": s["token"]}, headers=v)
    return client.post(f"/ads/creatives/{lf['id']}/lead", json={"fields": {"name": "Asha", "phone": "9876543210"}, "consent": True}, headers=v).json()

def spend(cid):
    with SessionLocal() as db: return db.get(A.Campaign, cid).spent

def test_off_means_404_and_no_outcome_bids(client, admin, riya):
    a, cp = setup(client, admin, riya)
    assert client.get(f"/business/campaigns/{cp['id']}/billing-events", headers=riya).status_code == 404
    assert client.put(f"/business/campaigns/{cp['id']}/bid", headers=riya, json={"bidType": "cpl", "maxBid": 5000}).status_code == 400

def test_a_lead_is_billed_once_ever_and_disputes(client, admin, riya):
    cp, lf = lead_campaign(client, admin, riya)
    before = spend(cp["id"])
    assert lead(client, cp, lf, "u5@demo.vibeloop.app")["submitted"]
    assert spend(cp["id"]) == before + 10000                                   # billed at the bid, not per impression
    lead(client, cp, lf, "u5@demo.vibeloop.app")                              # same person again: duplicate lead, no second charge
    assert spend(cp["id"]) == before + 10000
    with SessionLocal() as db:   # a replay of the billing call for the same lead bills nothing
        from app.routes_ad_creatives import AdLead
        l = db.scalar(select(AdLead)); c = db.get(A.Campaign, cp["id"]); assert AO.bill(db, c, "lead", l.id) is None; db.commit()
    items = client.get(f"/business/campaigns/{cp['id']}/billing-events", headers=riya).json()["items"]
    assert len(items) == 1 and items[0]["kind"] == "lead" and items[0]["dedupKey"].startswith("lead:") and items[0]["amount"] == 10000
    eid = items[0]["id"]
    assert client.post(f"/business/campaigns/{cp['id']}/billing-events/{eid}/dispute", headers=riya, json={"reason": "short"}).status_code == 422
    d = client.post(f"/business/campaigns/{cp['id']}/billing-events/{eid}/dispute", headers=riya, json={"reason": "This person was a test by our own staff"}).json()
    assert d["status"] == "disputed"
    assert client.post(f"/business/campaigns/{cp['id']}/billing-events/{eid}/dispute", headers=riya, json={"reason": "This person was a test by our own staff"}).status_code == 409
    assert client.post(f"/admin/ads/billing-events/{eid}/decide", headers=riya, json={"action": "refund", "reason": "ok"}).status_code == 403
    assert client.post(f"/admin/ads/billing-events/{eid}/decide", headers=admin, json={"action": "refund", "reason": "Own staff test"}).json()["status"] == "refunded"
    assert spend(cp["id"]) == before + 10000                                  # spent stays; the refund counts via the wallet (one rule with the admin refund)
    with SessionLocal() as db:
        from app import ledger as L, journal
        net = db.scalar(select(__import__("sqlalchemy").func.coalesce(__import__("sqlalchemy").func.sum(L.LedgerEntry.net), 0)).where(L.LedgerEntry.idem.in_([f"adspend:outcome:{items[0]['dedupKey']}", f"refund:{eid}"])))
        tb = journal.trial_balance(db)
    assert net == 0, net                                                       # revenue booked and taken back
    assert tb.get("balanced", True) is True or abs(tb.get("debit", 0) - tb.get("credit", 0)) == 0, tb
    assert client.post(f"/admin/ads/billing-events/{eid}/decide", headers=admin, json={"action": "refund", "reason": "again"}).status_code == 409
    r = client.get(f"/business/campaigns/{cp['id']}/report", headers=riya).json()["outcomes"]
    assert r["leads"] == 1 and r["refunded"] == 10000 and r["billed"] == 0
    assert "cpl" in client.get(f"/business/campaigns/{cp['id']}/bid", headers=riya).json()["bidType"]

def test_no_duplicate_row_can_exist_and_a_refund_pays_once(client, admin, riya):
    """The unique (advertiser, dedupKey) makes a second billed row impossible; a refund called twice credits the wallet once."""
    from sqlalchemy.exc import IntegrityError
    cp, lf = lead_campaign(client, admin, riya)
    lead(client, cp, lf, "u5@demo.vibeloop.app")
    with SessionLocal() as db:
        e1 = db.scalar(select(AO.AdBillingEvent).where(AO.AdBillingEvent.campaign_id == cp["id"]))
        db.add(AO.AdBillingEvent(advertiser_id=e1.advertiser_id, campaign_id=e1.campaign_id, kind="lead", ref=e1.ref, dedup_key=e1.dedup_key, amount=e1.amount))
        with pytest.raises(IntegrityError): db.flush()
    with SessionLocal() as db:
        e1 = db.scalar(select(AO.AdBillingEvent).where(AO.AdBillingEvent.campaign_id == cp["id"]))
        AO._refund(db, e1, "first", "t"); db.commit()
        e1 = db.get(AO.AdBillingEvent, e1.id); e1.status = "billed"; db.commit()   # even if the row were reset, the wallet idem holds
        AO._refund(db, e1, "second", "t"); db.commit()
        n = db.scalar(select(__import__("sqlalchemy").func.count()).select_from(A.AdWalletEntry).where(A.AdWalletEntry.kind == "refund", A.AdWalletEntry.campaign_id == cp["id"]))
    assert n == 1


def test_two_outcomes_cannot_overspend_the_budget(client, admin, riya):
    cp, lf = lead_campaign(client, admin, riya)
    with SessionLocal() as db: c = db.get(A.Campaign, cp["id"]); c.budget = c.spent + 10000; db.commit()   # room for exactly one bid
    with SessionLocal() as db:
        c = db.get(A.Campaign, cp["id"])
        stale = AO.AdBillingEvent  # noqa: F841
        a = AO.bill(db, c, "lead", "lead_a"); db.commit()
        b = AO.bill(db, c, "lead", "lead_b"); db.commit()   # same stale object: the lock re-reads spent
    assert a is not None and b is None


def test_an_ad_that_cannot_pay_for_a_result_is_not_shown(client, admin, riya):
    """Not enough left for one more lead, the day's limit reached, or outcome billing OFF: the ad waits. It never runs for nothing."""
    cp, lf = lead_campaign(client, admin, riya)
    v = login(client, "u5@demo.vibeloop.app"); shown = lambda: bool(client.get("/ads/slot?place=feed", headers=v).json().get("ad"))
    def put(**kw):
        with SessionLocal() as db:
            c = db.get(A.Campaign, cp["id"])
            for k, x in kw.items(): setattr(c, k, x)
            db.commit()
    assert shown()
    put(budget=9_000); assert not shown()                                     # less than one lead's price
    put(budget=300_000, daily_cap=15_000)
    with SessionLocal() as db:
        c = db.get(A.Campaign, cp["id"]); from app import ads_auction as AU
        AU.bid_of(db, c).pacing = "asap"; db.commit()
    assert shown()
    with SessionLocal() as db:
        c = db.get(A.Campaign, cp["id"])
        assert AO.bill(db, c, "lead", "lead_a"); db.commit(); assert AO.bill(db, c, "lead", "lead_b") is None; db.commit()      # 100 of 150 rupees are gone today
    assert not shown()
    put(daily_cap=None); assert shown()
    assert client.put("/admin/config/base", headers=admin, json={"features": {"adsManager": True, "adsOutcomeBilling": False}}).status_code == 200
    client.put("/admin/money/settings", json={"money": True, "ads": True, "reason": "test setup"}, headers=admin)
    assert not shown()
    assert client.put(f"/business/campaigns/{cp['id']}/bid", headers=riya, json={"bidType": "cpl", "maxBid": 10000}).status_code == 400


@pytest.mark.parametrize("off", [{"money": False, "ads": True}, {"money": True, "ads": False}])
def test_no_payment_page_while_money_or_ads_is_off(client, admin, riya, monkeypatch, off):
    """An existing business could top up with the admin's switch off: the payment provider was asked for a link."""
    from app.providers import razorpay
    setup(client, admin, riya); calls = []
    monkeypatch.setattr(razorpay, "create_link", lambda cfg, **k: calls.append(k) or {"ref": "r" + k["order_id"], "url": "https://rzp.example/x"})
    assert client.post("/business/wallet/topup", json={"amount": 70000}, headers=riya).status_code == 200 and len(calls) == 1      # on: works
    client.put("/admin/money/settings", json={**off, "reason": "test setup"}, headers=admin)
    assert client.post("/business/wallet/topup", json={"amount": 80000}, headers=riya).status_code == 403 and len(calls) == 1
