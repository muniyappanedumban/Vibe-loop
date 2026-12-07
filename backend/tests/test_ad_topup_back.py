"""An ad top-up whose money went back is gone from the ad wallet; part refunds add up to the sale."""
import threading, time
import pytest
from sqlalchemy import func, select
from app import disputes as D, ledger as L, models as M, models_ads as A, models_recon as R
from app.db import SessionLocal
from app.routes_advertisers import wallet
from app.routes_money import mark_paid
from tests.test_adworks import business, fake_provider, fund, on  # noqa: F401
pytestmark = pytest.mark.usefixtures("dated")


@pytest.fixture()
def topup(client, admin, riya, monkeypatch):
    from app.config_resolver import BASE
    monkeypatch.setitem(BASE["features"], "adsManager", True)      # conftest turns it on only in files that name /business/ themselves; these reach it through test_adworks.business()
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
