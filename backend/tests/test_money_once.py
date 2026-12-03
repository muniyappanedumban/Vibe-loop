"""Money that went back is gone everywhere, and nothing is paid, refunded or credited twice."""
import threading, time
import pytest
from sqlalchemy import func, select
from app import disputes as D, ledger as L, makerchecker as MC, marketplace as MP, models as M, models_ads as A, models_recon as R, price_book as PB, wallet as W
from app.db import SessionLocal
from app.providers import razorpay
from app.providers.common import ProviderError
from app.routes_advertisers import wallet
from app.routes_money import mark_paid
from tests.conftest import login
from tests.test_adworks import business, fake_provider, fund, on  # noqa: F401
from tests.test_refund_requests import paid_tip
pytestmark = pytest.mark.usefixtures("dated")


@pytest.fixture()
def topup(client, admin, riya):
    on(client, admin); aid = business(client, admin, riya)["id"]; fund(client, riya, 100000)
    with SessionLocal() as db: return aid, db.scalar(select(M.Order.id).where(M.Order.kind == "ad_topup", M.Order.ref_id == aid))
def funds(aid):
    with SessionLocal() as db: return wallet(db, aid)
def spend(aid, n):
    with SessionLocal() as db: db.add(A.AdWalletEntry(advertiser_id=aid, kind="spend", amount=-n, idem=M.nid("t"))); db.commit()
def ask(c, h, oid, n=None): return c.post("/admin/money/refunds", json={"orderId": oid, "amount": n, "reason": "test refund"}, headers=h)
def settle(c, h, rid, st): return c.put(f"/admin/money/refunds/{rid}", json={"status": st, "providerRef": "rfnd_" + rid}, headers=h)
def lost(oid, n):
    with SessionLocal() as db:
        d = D.open_dispute(db, "razorpay", "dp_" + oid, oid, n, "test", "t"); db.commit()
        D._save(db, D.resolve(db, dict(d), "lost", "t")); db.commit()


def test_a_refunded_top_up_leaves_the_ad_wallet(client, admin, topup):
    aid, oid = topup
    rid = ask(client, admin, oid, 40000).json()["id"]; assert funds(aid) == 60000       # gone while it is on its way
    assert settle(client, admin, rid, "failed").status_code == 200 and funds(aid) == 100000
    rid = ask(client, admin, oid).json()["id"]; assert funds(aid) == 0
    assert settle(client, admin, rid, "processed").status_code == 200 and funds(aid) == 0

def test_spent_ad_money_is_not_refunded(client, admin, topup):
    aid, oid = topup; spend(aid, 30000)
    assert ask(client, admin, oid).status_code == 409 and funds(aid) == 70000
    with SessionLocal() as db: assert not db.scalar(select(func.count()).select_from(R.Refund).where(R.Refund.order_id == oid))
    assert ask(client, admin, oid, 70000).status_code == 200 and funds(aid) == 0

def test_a_lost_dispute_takes_the_top_up_back(client, topup):
    aid, oid = topup; spend(aid, 30000); lost(oid, 100000); assert funds(aid) == -30000

def test_two_campaign_refunds_at_once_never_pass_what_was_spent(client, admin, topup):
    aid, _ = topup; out = []
    with SessionLocal() as db:
        db.add(A.Campaign(id="mo_c", type="profile_promotion", advertiser_id=aid, name="c", status="completed", pricing="cpm", budget=10000, spent=10000, start_at=1, end_at=2, placements=["feed"])); db.commit()
    with SessionLocal() as db:
        db.get(A.Campaign, "mo_c", with_for_update=True)
        db.add(A.AdWalletEntry(advertiser_id=aid, kind="refund", amount=10000, campaign_id="mo_c", idem="mo_first")); db.flush()
        t = threading.Thread(target=lambda: out.append(client.post("/admin/campaigns/mo_c/refund", json={"amount": 10000, "reason": "again", "idempotencyKey": "mo-second-1"}, headers=admin).status_code))
        t.start(); time.sleep(1.5); db.commit()
    t.join(20); assert out == [400] and funds(aid) == 110000


def test_part_refunds_add_up_to_the_whole_sale(client, admin):
    with SessionLocal() as db:
        o = M.Order(user_id="usr_riya", kind="product", ref_id="prd_zine", creator_id="u4", amount=10001, provider="razorpay"); db.add(o); db.commit()
        mark_paid(db, o.id, "razorpay"); db.commit()
        for i, n in enumerate((3333, 3333, 3335)): L.record_refund(db, o, f"mo{i}", n)
        db.commit()
        left = db.execute(select(L.LedgerEntry.account, func.sum(L.LedgerEntry.net), func.sum(L.LedgerEntry.commission)).where(L.LedgerEntry.order_id == o.id).group_by(L.LedgerEntry.account)).all()
        assert len(left) == 2 and all(n == 0 and c == 0 for _, n, c in left)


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
        assert [(r.reason, n) for r, n in W._unspent_credits(db, "u4")] == [("stays", 100)]

def test_backfill_books_nothing_that_is_booked(client, admin, topup):
    """A paid lead and a refunded outcome, as lead_billing.charge and ad_outcomes._refund book them."""
    from app import journal as J
    aid, _ = topup
    with SessionLocal() as db:
        db.add(A.AdWalletEntry(advertiser_id=aid, kind="spend", amount=-500, idem="lead:mo1")); db.add(A.AdWalletEntry(advertiser_id=aid, kind="refund", amount=300, idem="refund:mo2"))
        J.post(db, "lead_spend", [("advertiser_wallet", aid, 500), ("revenue_ads", None, -500)], idem="lead:mo1")
        J.on_ad_refund(db, aid, 300, "refund:mo2", "c", "test"); db.commit()
    n = client.post("/admin/journal/backfill", headers=admin).json(); assert n["adSpend"] == 0 and n["adRefunds"] == 0
