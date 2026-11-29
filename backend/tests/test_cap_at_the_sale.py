"""Owner decision 53 (29 Nov, OWNER_DECISIONS_2026-11-29b): refunds and lost disputes together never take back more than the sale."""
import threading
import pytest
from sqlalchemy import func, select
from app import models as M, models_recon as R, ledger as L, journal as J, disputes as D, routes_recon as RC
from app.db import SessionLocal
from app.routes_money import mark_paid

@pytest.fixture(autouse=True)
def lock_order_is_checked(monkeypatch):
    from app import locks
    monkeypatch.setattr(locks, "CHECK", True)
@pytest.fixture()
def oid(client):
    with SessionLocal() as db:
        o = M.Order(user_id="usr_riya", kind="tip", ref_id="u4", creator_id="u4", amount=10000, provider="razorpay", provider_ref="pl_1"); db.add(o); db.commit(); mark_paid(db, o.id, "razorpay"); db.commit(); return o.id
def refund(oid, amount, status="requested"):
    with SessionLocal() as db: r = R.Refund(order_id=oid, amount=amount, status=status, requested_by="t"); db.add(r); db.commit(); return r.id
def done(rid):
    with SessionLocal() as db: RC.finalize(db, db.get(R.Refund, rid), "processed", "rf", "t"); db.commit()
def lost(oid, amount, ref="d1"):
    with SessionLocal() as db:
        d = dict(D.open_dispute(db, "razorpay", ref, oid, amount, "card", "t")); db.commit(); d = D.resolve(db, d, "lost", "t", "letter"); D._save(db, d); db.commit(); return d
def back(oid):
    """(taken back of the sale, of it from the creator, booked as our loss, journal balanced)"""
    with SessionLocal() as db:
        s = lambda col, acc: -int(db.scalar(select(func.coalesce(func.sum(col), 0)).where(L.LedgerEntry.order_id == oid, L.LedgerEntry.kind == "refund", L.LedgerEntry.account == acc)))  # noqa: E731
        over = int(db.scalar(select(func.coalesce(func.sum(J.JournalLine.amount), 0)).join(J.JournalEntry).where(J.JournalEntry.kind == "refund_over", J.JournalLine.account == "adjustments_expense")))
        clearing = int(db.scalar(select(func.coalesce(func.sum(J.JournalLine.amount), 0)).where(J.JournalLine.account == "gateway_clearing")))
        return s(L.LedgerEntry.gross, "platform"), s(L.LedgerEntry.net, "creator"), over, clearing, J.trial_balance(db, include_test=True)["balanced"]
def share(oid):
    with SessionLocal() as db: return db.scalar(select(L.LedgerEntry.net).where(L.LedgerEntry.order_id == oid, L.LedgerEntry.account == "creator", L.LedgerEntry.kind != "refund"))

@pytest.mark.parametrize("first,then,taken,over", [(0, 4000, 4000, 0), (4000, 6000, 10000, 0), (6000, 6000, 10000, 2000), (10000, 4000, 10000, 4000), (10000, 10000, 10000, 10000)])
@pytest.mark.parametrize("order", ["refund first", "dispute first"])
def test_together(client, oid, first, then, taken, over, order):
    rid = refund(oid, first) if first else None
    if order == "refund first":
        if rid: done(rid)
        assert (lost(oid, then)["takenBack"]) == taken - first
    else:
        lost(oid, then)
        if rid: done(rid)
    t, c, o, clearing, ok = back(oid); assert (t, o, ok) == (taken, over, True) and c <= share(oid) and clearing == 10000 - first - then   # the cash that really left is all there
    assert c == share(oid) * taken // 10000 or taken < 10000 and abs(c - share(oid) * taken // 10000) <= 1
def test_the_same_refund_twice_is_booked_once(client, oid):
    with SessionLocal() as db:
        for _ in range(2): L.record_refund(db, db.get(M.Order, oid), "rf_1", 6000)
        db.commit()
    assert back(oid)[0] == 6000 and back(oid)[2] == 0
def test_the_same_over_refund_twice_is_one_loss(client, oid):
    done(refund(oid, 10000))
    with SessionLocal() as db:
        for _ in range(2): L.record_refund(db, db.get(M.Order, oid), "cb_x", 3000)
        db.commit()
    assert back(oid)[:3] == (10000, share(oid), 3000)
def test_two_disputes(client, oid): lost(oid, 7000, "a"); lost(oid, 7000, "b"); assert back(oid)[0] == 10000 and back(oid)[2] == 4000
@pytest.mark.parametrize("n", range(4))
def test_at_once(client, oid, n):
    rid = refund(oid, 6000, "processing"); b, out = threading.Barrier(2), []
    def go(f):
        b.wait(10)
        try: out.append(f())
        except Exception as e: out.append(e)
    ts = [threading.Thread(target=go, args=(f,)) for f in (lambda: done(rid), lambda: lost(oid, 6000))]; [t.start() for t in ts]; [t.join(30) for t in ts]
    assert len(out) == 2 and not any(isinstance(x, Exception) for x in out), out
    assert back(oid)[0] == 10000 and back(oid)[2] == 2000 and back(oid)[4]
def test_another_orders_refunds_dont_count(client, oid):
    with SessionLocal() as db:
        o = M.Order(user_id="usr_riya", kind="tip", ref_id="u4", creator_id="u4", amount=10000, provider="razorpay", provider_ref="pl_2"); db.add(o); db.commit(); mark_paid(db, o.id, "razorpay"); db.commit(); other = o.id
    done(refund(other, 10000)); lost(oid, 10000); assert back(oid)[0] == 10000 and back(oid)[2] == 0
