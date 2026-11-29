"""What holds an erasure, and what doesn't: each state of each kind, for the payer, the creator and somebody else."""
import pytest
from sqlalchemy import event
from app import models as M, money_settled as S
from app.db import SessionLocal, engine
from app.models_recon import Refund
from app.pay_orders import LINK_TTL_MS

BUYER, SELLER, OTHER = "u1", "usr_riya", "u2"
@pytest.fixture()
def db(client):
    with SessionLocal() as s: yield s
def order(db, status="paid", oid="ord_t", at=None):
    db.add(M.Order(id=oid, user_id=BUYER, kind="tip", ref_id="x", creator_id=SELLER, amount=100, provider="razorpay", status=status, at=at or M.now_ms())); db.flush()
def who(db, what): return [bool([x for x in S.unsettled(db, u) if x == what]) for u in (BUYER, SELLER, OTHER)]
def test_nothing_open(db): assert all(S.money_settled(db, u) for u in (BUYER, OTHER, "nobody"))

@pytest.mark.parametrize("status,open_", [("created", True), ("creating", True), ("unknown", True), ("a_new_word", True), ("paid", False), ("failed", False), ("expired", False), ("refunded", False), ("chargeback", False), ("voided", False)])
def test_a_payment(db, status, open_): order(db, status); assert who(db, "payment:ord_t") == [open_, open_, False]
@pytest.mark.parametrize("status,lives,open_", [("created", 13, True), ("created", 15, False), ("unknown", 15, True), ("creating", 15, True)])
def test_a_link_nobody_paid_ends_and_an_unclear_payment_doesnt(db, status, lives, open_): order(db, status, at=M.now_ms() - lives * LINK_TTL_MS); assert who(db, "payment:ord_t") == [open_, open_, False]
@pytest.mark.parametrize("status,open_", [("requested", True), ("processing", True), ("unclear", True), ("processed", False), ("failed", False)])
def test_a_refund(db, status, open_): order(db); db.add(Refund(id="rf_t", order_id="ord_t", amount=100, status=status, requested_by="@a")); db.flush(); assert who(db, "refund:rf_t") == [open_, open_, False]
@pytest.mark.parametrize("cat,status,open_", [("refund", "open", True), ("refund", "closed", False), ("refund", "actioned", False), ("other", "open", False)])
def test_a_refund_request(db, cat, status, open_):
    order(db); t = M.Ticket(code="VL-TEST01", reporter_id=BUYER, category=cat, target_type="order", target_id="ord_t", details="x", evidence=[], priority="high", status=status, at=1, updated_at=1, history=[]); db.add(t); db.flush()
    assert who(db, f"refund_request:{t.id}") == [open_, open_, False]
@pytest.mark.parametrize("status,open_", [("pending_review", True), ("approved", True), ("processing", True), ("a_new_word", True), ("paid", False), ("failed", False), ("rejected", False)])
def test_a_payout(db, status, open_): db.add(M.Payout(id="po_t", creator_id=SELLER, amount=1, status=status, token_id="t")); db.flush(); assert who(db, "payout:po_t") == [False, open_, False]
@pytest.mark.parametrize("value,open_", [({"status": "open", "orderId": "ord_t"}, True), ({"status": "odd", "orderId": "ord_t"}, True), ({"status": "won", "orderId": "ord_t"}, False), ({"status": "lost", "orderId": "ord_t"}, False),
                                         ({"status": "unmatched", "orderId": None}, False), ({"status": "open", "orderId": "gone"}, False), ([], False)])
def test_a_dispute(db, value, open_): order(db); db.add(M.KV(ns="disputes", key="d_t", value=value)); db.flush(); assert who(db, "dispute:d_t") == [open_, open_, False]

def test_it_only_reads_and_locks_nothing(db):
    order(db, "unknown"); db.commit(); seen = []
    u = db.get(M.User, BUYER); u.name = "not flushed"
    def see(conn, cur, sql, *a): seen.append(sql)
    event.listen(engine, "before_cursor_execute", see)
    try: S.unsettled(db, BUYER); S.owed(db, BUYER)
    finally: event.remove(engine, "before_cursor_execute", see)
    assert seen and all(q.lstrip().upper().startswith("SELECT") and not any(w in q.upper() for w in ("FOR UPDATE", "FOR SHARE", "FOR KEY", "FOR NO KEY")) for q in seen)
    with SessionLocal() as other: assert other.get(M.User, BUYER, with_for_update={"nowait": True})
def test_what_is_owed_holds_nothing(db):
    from app import models_ads as A
    from app.ledger import LedgerEntry as L
    b = S.owed(db, SELLER)
    for i, (n, st) in enumerate([(500, "available"), (300, "pending"), (-200, "paid"), (-100, "reversed")]): db.add(L(account="creator", creator_id=SELLER, kind="tip", net=n, status=st, idem=f"t{i}"))
    a = A.Advertiser(owner_id=SELLER, business_name="x", email="a@b.co", category="food"); db.add(a); db.flush(); db.add(A.AdWalletEntry(advertiser_id=a.id, kind="topup", amount=700, idem="w")); db.flush()
    n = S.owed(db, SELLER); assert n["earnings"] - b["earnings"] == 600 and n["adWallet"] == 700 and S.unsettled(db, OTHER) == []
