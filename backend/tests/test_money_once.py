"""Money that went back is gone everywhere, and nothing is paid, refunded or credited twice."""
import pytest
from sqlalchemy import func, select
from app import makerchecker as MC, marketplace as MP, models as M, models_ads as A, models_recon as R, price_book as PB, wallet as W
from app.db import SessionLocal
from app.providers import razorpay
from app.providers.common import ProviderError
from app.routes_money import mark_paid
from tests.conftest import login
from tests.test_adworks import business, fake_provider, on  # noqa: F401
from tests.test_ad_topup_back import lost, topup  # noqa: F401
from tests.test_refund_requests import paid_tip
pytestmark = pytest.mark.usefixtures("dated")


def request(c, admin):
    fan = login(c, "u4@demo.vibeloop.app"); oid = paid_tip(c, admin, fan)
    return oid, c.post("/me/refund-requests", headers=fan, json={"orderId": oid, "reason": "accidental"}).json()
def refunds(oid):
    with SessionLocal() as db: return db.scalar(select(func.count()).select_from(R.Refund).where(R.Refund.order_id == oid))

def test_one_request_never_leads_to_two_part_refunds(client, admin):
    """The first click had saved its refund, but not yet closed the case."""
    oid, r = request(client, admin)
    with SessionLocal() as db: db.add(R.Refund(order_id=oid, amount=1000, reason=f"user request {r['ticket']}: accidental", requested_by="x")); db.commit()
    U = f"/admin/money/refund-requests/{r['id']}"
    assert client.post(U + "/reject", headers=admin, json={"reason": "changed my mind"}).status_code == 409
    a = client.post(U + "/approve", headers=admin, json={"amount": 1000})
    assert a.status_code == 200 and a.json()["refund"]["amount"] == 1000 and refunds(oid) == 1

def test_a_request_waiting_for_the_second_person_is_not_asked_again(client, admin):
    oid, r = request(client, admin)
    with SessionLocal() as db: db.merge(M.KV(ns="money", key="makerchecker", value={"enabled": True, "refundAbove": 0})); db.commit()
    U = f"/admin/money/refund-requests/{r['id']}/approve"
    assert client.post(U, headers=admin, json={"amount": 1000}).status_code == 202
    assert client.post(U, headers=admin, json={"amount": 1000}).status_code == 409
    with SessionLocal() as db: assert db.scalar(select(func.count()).select_from(MC.ApprovalRequest).where(MC.ApprovalRequest.target == "refund.create")) == 1


def test_a_lost_dispute_ends_the_plan(client):
    with SessionLocal() as db:
        db.add(M.Plan(id="mo_plan", name="P", prices={"IN": 9900}, period="month", perks=[], active=True))
        o = M.Order(user_id="u4", kind="subscription", ref_id="mo_plan", amount=9900, provider="razorpay"); db.add(o); db.commit(); oid = o.id
        mark_paid(db, oid, "razorpay"); db.commit()
    lost(oid, 9900)
    with SessionLocal() as db: assert db.scalar(select(M.Subscription.status).where(M.Subscription.order_id == oid)) == "cancelled"


@pytest.fixture()
def no_answer(monkeypatch):
    def f(cfg, **k): raise ProviderError("timeout")
    monkeypatch.setattr(razorpay, "create_link", f)

def test_a_brief_keeps_the_payment_whose_answer_was_lost(client, admin, riya, no_answer):
    on(client, admin); aid = business(client, admin, riya)["id"]
    with SessionLocal() as db:
        db.add(MP.Brief(id="mo_b", owner_id="usr_riya", advertiser_id=aid, title="Brief", fee=50000, deadline=2**45, status="open"))
        db.add(MP.Application(id="mo_a", brief_id="mo_b", creator_id="u4", status="verified")); db.commit()
    assert client.post("/applications/mo_a/pay", headers=riya, json={}).status_code == 503
    with SessionLocal() as db:
        o = db.get(M.Order, db.get(MP.Application, "mo_a").order_id or ""); assert o and o.status == "unknown"

def test_a_quote_with_a_lost_answer_is_not_paid_a_second_way(client, admin, riya, no_answer):
    on(client, admin)
    q = client.post("/pricing/quote", headers=riya, json={"items": [{"code": "credit_packs.basic_package"}]}).json()
    assert client.post(f"/pricing/quotes/{q['id']}/confirm", headers=riya, json={}).status_code == 503
    with SessionLocal() as db:
        oid = db.get(PB.ServiceQuote, q["id"]).order_id
        assert oid and db.scalar(select(func.count()).select_from(PB.OrderLine).where(PB.OrderLine.order_id == oid)) == 1
    assert client.post(f"/pricing/quotes/{q['id']}/pay-credits", headers=riya).status_code == 409


def test_what_expires_is_the_credit_that_expired(client):
    with SessionLocal() as db:
        W.post(db, "u4", "credit", 100, "stays", "t", "mo_credit_1"); W.post(db, "u4", "credit", 50, "ends", "t", "mo_credit_2", expires_at=M.now_ms() - 1)
        assert W.expire_due(db, "u4") == 50 and W.expire_due(db, "u4") == 0
        stays = db.scalar(__import__("sqlalchemy").select(W.WalletEntry.id).where(W.WalletEntry.user_id == "u4", W.WalletEntry.reason == "stays"))
        assert [(p.key, p.left) for p in W._pots(db, "u4")] == [(stays, 100)]      # wallet.py keeps credits as pots now (R136 C/61)

def test_backfill_books_nothing_that_is_booked(client, admin, topup):
    """A paid lead and a refunded outcome, as lead_billing.charge and ad_outcomes._refund book them."""
    from app import journal as J
    aid, _ = topup
    with SessionLocal() as db:
        db.add(A.AdWalletEntry(advertiser_id=aid, kind="spend", amount=-500, idem="lead:mo1")); db.add(A.AdWalletEntry(advertiser_id=aid, kind="refund", amount=300, idem="refund:mo2"))
        J.post(db, "lead_spend", [("advertiser_wallet", aid, 500), ("revenue_ads", None, -500)], idem="lead:mo1")
        J.on_ad_refund(db, aid, 300, "refund:mo2", "c", "test"); db.commit()
    n = client.post("/admin/journal/backfill", headers=admin).json(); assert n["adSpend"] == 0 and n["adRefunds"] == 0


def test_an_outcome_is_not_refunded_after_its_campaign_was(client, admin, topup):
    from app import ad_outcomes as AO
    aid, _ = topup
    with SessionLocal() as db:
        db.add(A.Campaign(id="mo_o", type="profile_promotion", advertiser_id=aid, name="c", status="completed", pricing="cpm", budget=10000, spent=10000, start_at=1, end_at=2, placements=["feed"]))
        db.add(AO.AdBillingEvent(id="mo_e", advertiser_id=aid, campaign_id="mo_o", kind="lead", ref="l", dedup_key="lead:mo", amount=6000, status="disputed")); db.commit()
    assert client.post("/admin/campaigns/mo_o/refund", json={"amount": 9000, "reason": "invalid traffic", "idempotencyKey": "mo-outcome"}, headers=admin).status_code == 200
    assert client.post("/admin/ads/billing-events/mo_e/decide", json={"action": "refund", "reason": "not a lead"}, headers=admin).json()["status"] == "refunded"
    with SessionLocal() as db: assert db.scalar(select(func.sum(A.AdWalletEntry.amount)).where(A.AdWalletEntry.campaign_id == "mo_o", A.AdWalletEntry.kind == "refund")) == 10000

def test_an_unreviewed_fee_returns_only_what_is_left(client):
    with SessionLocal() as db:
        o = M.Order(user_id="u4", kind="service", ref_id="q", amount=4900, provider="razorpay", status="paid"); db.add(o); db.flush()
        db.add(PB.OrderLine(order_id=o.id, code="verification.organisation_review", name="Review", unit_price=4900, qty=1, amount=4900, refundable=True, status="paid")); db.add(R.Refund(order_id=o.id, amount=2000, reason="part", requested_by="x")); db.commit()
        assert PB.refund_unreviewed(db, o.id, "nobody looked")["amount"] == 2900

def test_an_old_refund_still_in_the_ad_wallet_is_listed(client, admin, topup):
    _, oid = topup
    with SessionLocal() as db: db.add(R.Refund(order_id=oid, amount=1000, reason="old", requested_by="x", status="processed")); db.commit()
    assert [i for i in client.post("/admin/money/reconcile", headers=admin).json()["issues"] if i["kind"] == "topup_refund_in_wallet"]
