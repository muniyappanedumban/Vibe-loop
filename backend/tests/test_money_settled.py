"""What holds an erasure, and what doesn't: each state of each kind, for the payer, the creator and somebody else."""
import pytest
from sqlalchemy import event
from app import models as M, money_settled as S
from app.db import SessionLocal, engine
from app.models_recon import Refund
LINK_TTL_MS = 86_400_000  # the admin's default payLinkHours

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


# ---- nothing new with money of somebody who is leaving
from fastapi import HTTPException  # noqa: E402
from tests.turns import blocked
def mark(uid, **kw):
    with SessionLocal() as s: u = s.get(M.User, uid); u.settings = {**(u.settings or {}), **kw}; s.commit()
def begin(*a, **k):
    with SessionLocal() as s:
        try: S.may_begin(s, *a, **k); return "ok"
        except HTTPException as e: return e.code
@pytest.mark.parametrize("who_,args,kw,want", [
    (None, (BUYER, SELLER), {}, "ok"), (BUYER, (BUYER, SELLER), {}, "account_leaving"), (SELLER, (BUYER, SELLER), {}, "account_leaving"), (OTHER, (BUYER, SELLER), {}, "ok"),
    (BUYER, (BUYER,), {"leaving_may": True}, "ok"), (SELLER, (None, SELLER), {}, "account_leaving"), (None, (BUYER, None), {}, "ok"), (None, (BUYER, BUYER), {}, "ok"), (None, ("gone",), {}, "account_busy")])
def test_who_may_begin(client, who_, args, kw, want):
    if who_: mark(who_, deleteAt=M.now_ms() + 10 ** 9)
    assert begin(*args, **kw) == want
def test_an_erased_account_takes_nothing_out(client): mark(BUYER, deletedAt=1); assert begin(BUYER, leaving_may=True) == "account_leaving"
def test_cancelling_brings_it_back(client):
    mark(BUYER, deleteAt=1); assert begin(BUYER) == "account_leaving"
    with SessionLocal() as s: u = s.get(M.User, BUYER); u.settings = {k: v for k, v in u.settings.items() if k != "deleteAt"}; s.commit()
    assert begin(BUYER) == "ok"
def test_held_by_an_erasure_it_refuses_and_doesnt_wait(client):
    import time
    with SessionLocal() as hold: hold.get(M.User, SELLER, with_for_update=True); t = time.monotonic(); assert begin(BUYER, SELLER) == "account_busy" and time.monotonic() - t < 2
def test_the_erasure_waits_for_a_payment_under_way_and_then_sees_it(client):
    import threading
    out, at = [], threading.Event()
    def erase():
        with SessionLocal() as s: at.set(); s.get(M.User, SELLER, with_for_update=True); out.append(S.unsettled(s, SELLER))
    with SessionLocal() as pay:
        S.may_begin(pay, BUYER, SELLER); t = threading.Thread(target=erase); t.start(); at.wait(5); assert blocked(t) and out == []
        order(pay, "creating"); pay.commit()
    t.join(10); assert out and "payment:ord_t" in out[0]
def test_a_save_of_settings_under_way_doesnt_refuse_anybody(client):
    with SessionLocal() as hold: hold.get(M.User, BUYER, with_for_update={"key_share": True}); assert begin(BUYER) == "ok"
def test_every_place_that_begins_something_asks():
    """By the source: whoever makes one of these rows asks may_begin in the same function. A new way to pay must too."""
    import ast, pathlib
    made = {"Order", "Payout", "Subscription", "SparkBoost"}; root = pathlib.Path(S.__file__).parent; got = set()
    for f in root.rglob("*.py"):
        for fn in ast.walk(ast.parse(f.read_text())):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)): continue
            calls = [n.func for n in ast.walk(fn) if isinstance(n, ast.Call)]; name = lambda c: c.attr if isinstance(c, ast.Attribute) else getattr(c, "id", "")
            if made & {name(c) for c in calls if not (isinstance(c, ast.Attribute) and c.value.__class__ is ast.Call)}: got.add((f.name, fn.name, any(name(c) == "may_begin" for c in calls)))
    free = {("demo_seed.py", "_paid"), ("demo_seed.py", "seed"), ("seed.py", "run"), ("routes_money.py", "mark_paid"), ("play_billing.py", "_book")}   # demo data; mark_paid and _book finish what was begun (play_billing.start asks)
    bad = {g[:2] for g in got if not g[2]} - free; assert not bad, bad

def test_a_moments_holder_is_let_pass(client):
    import threading
    with SessionLocal() as hold:
        hold.get(M.User, SELLER, with_for_update=True); t = threading.Timer(0.2, hold.rollback); t.start(); assert begin(BUYER, SELLER) == "ok"; t.join()
def test_busy_is_try_again_and_leaves_no_order(client, admin):
    """What app 206 gets: plain words in detail, 409, nothing stored, so a later tap begins afresh. It never repeats a 409 by itself (lib/api retries only 401)."""
    from app import routes_money as R
    with SessionLocal() as hold:
        hold.get(M.User, SELLER, with_for_update=True)
        with SessionLocal() as s:
            n = s.query(M.Order).count()
            from app import sandbox
            keep, sandbox.enabled = sandbox.enabled, lambda: True
            try:
                with pytest.raises(HTTPException) as e: R.create_order(s, s.get(M.User, BUYER), kind="tip", ref_id=SELLER, creator_id=SELLER, amount=1000, currency="INR", provider="razorpay", description="x")
            finally: sandbox.enabled = keep
            s.rollback(); assert e.value.status_code == 409 and e.value.code == "account_busy" and isinstance(e.value.detail, str) and "try again" in e.value.detail and "Nothing was charged" in e.value.detail and s.query(M.Order).count() == n
