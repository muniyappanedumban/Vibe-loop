"""The one lock order of the money code. A transaction may wait for a lock only if it stands AFTER everything it already holds:

    order  <  refund, dispute, payout, flag  <  creator  <  token, row

This covers ONLY the kinds above. Not covered, and not ordered by this file: the user row (suspend), the approval row, a refund request's
ticket (taken before the order), KV rows of slots, quotes and splits, the product row, the per-payer order lock, the advertiser row.
(two of the same kind only in ascending key order; a lock already held may be taken again). Every helper that takes one of these calls
took(). In production that only remembers; with CHECK on (tests) a wrong order fails at once, without needing two sessions to meet."""
from sqlalchemy import event
from sqlalchemy.orm import Session

RANK = {"order": 1, "refund": 2, "dispute": 2, "payout": 2, "flag": 2, "creator": 3, "token": 4}
CHECK = False

def took(db: Session, kind: str, key: str):
    """Call BEFORE waiting for the lock."""
    held = db.info.setdefault("money_locks", []); me = (RANK[kind], kind, key)
    if me in held: return
    if CHECK and (bad := [h for h in held if h[:1] > me[:1] or (h[0] == me[0] and (h[1] != kind or h[2] > key))]):
        raise AssertionError(f"lock order: {kind} {key} wanted while holding {bad}")
    held.append(me)

def forget(db: Session, kind: str, key: str):
    """A savepoint that took it was rolled back."""
    if (me := (RANK[kind], kind, key)) in db.info.get("money_locks", []): db.info["money_locks"].remove(me)

def nothing_held(db: Session):
    """For code that must be able to let go of what it takes: a lock from before its savepoint would stay."""
    if held := db.info.get("money_locks"): raise RuntimeError(f"money locks already held: {held}")

@event.listens_for(Session, "after_transaction_end")
def _ended(session, transaction):
    if transaction.parent is None: session.info.pop("money_locks", None)
