from app.db import SessionLocal
from app import models as M
from app import models_recon as R
from tests.conftest import login
from tests.turns import blocked


def _order(status="paid", kind="product", provider="razorpay", amount=49900, test_mode=False, fee=0, at=None, ref="prd_zine"):
    db = SessionLocal()
    o = M.Order(id=M.nid("ord"), user_id="usr_riya", kind=kind, ref_id=ref, creator_id="u4", amount=amount, provider=provider,
                status=status, test_mode=test_mode, fee=fee, paid_at=M.now_ms() if status == "paid" else None, at=at or M.now_ms())
    db.add(o)
    if kind == "subscription" and status == "paid":
        db.add(M.Subscription(user_id="usr_riya", plan_id=ref, status="active", renews_at=M.now_ms() + 1, order_id=o.id))
    db.commit(); oid = o.id; db.close(); return oid

def _get(oid):
    db = SessionLocal(); o = db.get(M.Order, oid); s = o.status; db.close(); return s


def test_refund_requires_finance_staff(client, riya, admin):
    oid = _order()
    assert client.post("/admin/money/refunds", json={"orderId": oid}, headers=riya).status_code == 403
    assert client.get("/admin/money/refunds", headers=riya).status_code == 403
    assert client.post("/admin/money/reconcile", headers=riya).status_code == 403
    assert client.post("/admin/money/refunds", json={"orderId": oid}, headers=admin).status_code == 200


def test_partial_then_full_refund(client, admin):
    oid = _order(amount=10000)
    r1 = client.post("/admin/money/refunds", json={"orderId": oid, "amount": 4000, "reason": "late"}, headers=admin).json()
    assert r1["status"] == "requested" and r1["remaining"] == 6000
    # requested refunds hold the amount: cannot over-refund while pending
    assert client.post("/admin/money/refunds", json={"orderId": oid, "amount": 7000}, headers=admin).status_code == 400
    assert client.put(f"/admin/money/refunds/{r1['id']}", json={"status": "processed"}, headers=admin).status_code == 400  # needs provider ref
    p = client.put(f"/admin/money/refunds/{r1['id']}", json={"status": "processed", "providerRef": "rfnd_1"}, headers=admin).json()
    assert p["status"] == "processed" and p["orderStatus"] == "paid"
    assert client.put(f"/admin/money/refunds/{r1['id']}", json={"status": "failed"}, headers=admin).status_code == 409
    r2 = client.post("/admin/money/refunds", json={"orderId": oid}, headers=admin).json()
    assert r2["amount"] == 6000 and r2["remaining"] == 0
    assert client.put(f"/admin/money/refunds/{r2['id']}", json={"status": "processed", "providerRef": "rfnd_2"}, headers=admin).json()["orderStatus"] == "refunded"
    assert client.post("/admin/money/refunds", json={"orderId": oid}, headers=admin).status_code == 409
    assert len(client.get(f"/admin/money/refunds?orderId={oid}", headers=admin).json()) == 2


def test_failed_refund_frees_amount(client, admin):
    oid = _order(amount=5000)
    r = client.post("/admin/money/refunds", json={"orderId": oid}, headers=admin).json()
    client.put(f"/admin/money/refunds/{r['id']}", json={"status": "failed"}, headers=admin)
    assert client.post("/admin/money/refunds", json={"orderId": oid}, headers=admin).json()["amount"] == 5000


def test_unpaid_order_not_refundable(client, admin):
    assert client.post("/admin/money/refunds", json={"orderId": _order(status="created")}, headers=admin).status_code == 409
    assert client.post("/admin/money/refunds", json={"orderId": "ord_nope"}, headers=admin).status_code == 404


def test_full_subscription_refund_cancels_subscription(client, admin):
    oid = _order(kind="subscription", ref="plan_backstage", amount=9900)
    r = client.post("/admin/money/refunds", json={"orderId": oid}, headers=admin).json()
    client.put(f"/admin/money/refunds/{r['id']}", json={"status": "processed", "providerRef": "cf_rf_1"}, headers=admin)
    db = SessionLocal(); s = db.query(M.Subscription).filter_by(order_id=oid).one(); assert s.status == "cancelled"; db.close()


def test_ledger_reconcile_finds_issues(client, admin):
    good = _order(amount=20000, fee=1600)
    stale = _order(status="created", at=M.now_ms() - 2 * 86_400_000)
    bad_fee = _order(fee=999999)
    test_paid = _order(test_mode=True)
    db = SessionLocal(); db.add(M.Order(id="ord_sub_nosub", user_id="usr_riya", kind="subscription", ref_id="plan_backstage", amount=9900,
                                         provider="cashfree", status="paid", test_mode=False, paid_at=M.now_ms())); db.commit(); db.close()
    run = client.post("/admin/money/reconcile", headers=admin).json()
    kinds = {(i["kind"], i["orderId"]) for i in run["issues"]}
    assert ("stale_unpaid", stale) in kinds and ("bad_fee", bad_fee) in kinds and ("test_mode_paid", test_paid) in kinds
    assert ("subscription_missing", "ord_sub_nosub") in kinds
    assert not any(o == good for _, o in kinds)
    assert run["summary"]["errors"] >= 2 and run["summary"]["gross"] >= 20000
    listed = client.get("/admin/money/reconcile/runs", headers=admin).json()
    assert listed[0]["id"] == run["id"]
    assert client.get(f"/admin/money/reconcile/runs/{run['id']}", headers=admin).json()["issues"] == run["issues"]


def test_settlement_compare(client, admin):
    ok = _order(amount=10000)
    wrong = _order(amount=10000)
    unpaid = _order(status="created")
    missing = _order(amount=3000)
    rows = [{"orderId": ok, "amount": 10000}, {"orderId": wrong, "amount": 9000}, {"orderId": unpaid, "amount": 49900},
            {"orderId": "ord_ghost", "amount": 100}, {"orderId": ok, "amount": 10000}]
    run = client.post("/admin/money/reconcile/settlement", json={"provider": "razorpay", "rows": rows, "fromMs": 0, "toMs": M.now_ms() + 1000}, headers=admin).json()
    kinds = {(i["kind"], i["orderId"]) for i in run["issues"]}
    assert ("amount_mismatch", wrong) in kinds and ("unpaid_in_ledger", unpaid) in kinds and ("missing_in_ledger", "ord_ghost") in kinds
    assert ("duplicate_in_settlement", ok) in kinds and ("missing_in_settlement", missing) in kinds
    assert run["summary"]["matched"] == 1


def test_a_refund_is_settled_once_when_two_settle_it_at_the_same_moment(client, admin):
    """vibeloop5's sweep (LOW): staff settling by hand while the provider's webhook arrives. The second waits for the first's row lock, then finds it
    settled: one 200 and one 409 (never a 500 from the ledger's unique key), one reversal in the ledger."""
    import threading
    import pytest
    from app.db import engine
    if engine.dialect.name != "postgresql": pytest.skip("row locks: Postgres only")
    from app import routes_recon as RR
    from app.ledger import LedgerEntry
    oid = _order(amount=10000); rid = client.post("/admin/money/refunds", json={"orderId": oid, "reason": "late"}, headers=admin).json()["id"]
    out = []
    with SessionLocal() as hold:
        RR.locked_refund(hold, rid)                         # the webhook's transaction (order, then refund), stopped while it holds them
        t = threading.Thread(target=lambda: out.append(client.put(f"/admin/money/refunds/{rid}", json={"status": "processed", "providerRef": "rf_hand"}, headers=admin).status_code))
        t.start(); assert blocked(t) and not out, "the manual settle must wait for the refund's lock"
        RR.on_refund_event(hold, "razorpay", {"refundId": rid, "status": "processed", "ref": "rf_hook"}); hold.commit()
    t.join(20); assert out == [409], out
    with SessionLocal() as db:
        assert db.get(R.Refund, rid).provider_ref == "rf_hook" and db.get(R.Refund, rid).status == "processed"   # (this bare order has no sale entries, so the reversal may be empty)
        assert len({e.idem for e in db.query(LedgerEntry).filter(LedgerEntry.idem.like(f"refund:{rid}:%"))}) == db.query(LedgerEntry).filter(LedgerEntry.idem.like(f"refund:{rid}:%")).count()


def test_sync_holds_no_refund_lock_while_it_asks_the_provider(client, admin, monkeypatch):
    """vibeloop2's MEDIUM on 3c7eaebe: while the sync waits on the provider's network call, no refund row may be locked,
    or a webhook / manual settle for an earlier refund would wait behind seconds of network I/O."""
    import pytest
    from sqlalchemy import text
    from app.db import engine
    if engine.dialect.name != "postgresql": pytest.skip("row locks: Postgres only")
    from app import routes_recon as RR, routes_integrations as RI
    from app.providers import razorpay
    rids = []
    for _ in range(2):
        oid = _order(amount=10000); rid = client.post("/admin/money/refunds", json={"orderId": oid, "reason": "late"}, headers=admin).json()["id"]
        with SessionLocal() as db: x = db.get(R.Refund, rid); x.status, x.provider_ref = "processing", f"rfnd_{rid}"; db.commit()   # sent: the gateway's refund id is known, so the sync asks refund_status
        rids.append(rid)
    blocked = []
    def status(cfg, ref):
        with SessionLocal() as other:   # what a webhook would do right now: take each refund's lock without waiting
            for rid in rids:
                try: other.execute(text("SELECT id FROM refunds WHERE id = :i FOR UPDATE NOWAIT"), {"i": rid}).all()
                except Exception: blocked.append(rid); other.rollback()
            other.rollback()
        return "processed"
    monkeypatch.setattr(RI, "get_config", lambda db, p: {"keyId": "k", "keySecret": "s"})
    monkeypatch.setattr(razorpay, "refund_status", status)
    with SessionLocal() as db:
        done = RR.sync_processing(db); db.commit()
    assert done["settled"] >= 2 and blocked == [], (done, blocked)
