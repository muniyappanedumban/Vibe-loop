"""Is this person's money settled? One answer, for the erasure of an account: while something is open, erasing would leave a payment, a payout, a
refund or a dispute with nobody to ask. Reads only: no lock, no write, no flush. It can be old the next moment: ask again inside the erasure,
after the person's row is locked and nothing new of theirs can begin.
  unsettled(db, uid) -> list of reasons, e.g. ["payment:ord_1", "payout:po_2"]; empty = settled      money_settled(db, uid) -> bool
What is owed but not open (a creator's balance, an ad wallet) does NOT hold an erasure: it may never reach the smallest payout, and an account that can
never be erased is worse. What happens to it is the owner's decision; owed() says how much, so nobody has to guess."""
import time
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session
from . import models as M

PAYOUT_OVER = ("paid", "failed", "rejected", "reversed", "cancelled")       # anything else, also a word nobody knows yet, is open
ORDER_OVER = ("paid", "failed", "expired", "cancelled", "refunded", "chargeback", "voided")
REFUND_OVER = ("processed", "failed")


def unsettled(db: Session, uid: str) -> list[str]:
    from .models_recon import Refund
    from .money_limits import link_ttl_ms
    from .play_billing import renewing
    O = M.Order; mine = or_(O.user_id == uid, O.creator_id == uid); out: list[str] = []
    with db.no_autoflush:
        # A link nobody paid is asked about for 14 times its life; after that no payment can come from it, and it holds nobody.
        dead = and_(O.status == "created", O.at < M.now_ms() - 14 * link_ttl_ms(db))
        out += [f"payment:{i}" for i in db.scalars(select(O.id).where(mine, O.status.not_in(ORDER_OVER), ~dead).order_by(O.id))]
        out += [f"refund:{i}" for i in db.scalars(select(Refund.id).join(O, O.id == Refund.order_id).where(mine, Refund.status.not_in(REFUND_OVER)).order_by(Refund.id))]
        out += [f"refund_request:{i}" for i in db.scalars(select(M.Ticket.id).join(O, O.id == M.Ticket.target_id).where(M.Ticket.category == "refund", M.Ticket.status == "open", mine).order_by(M.Ticket.id))]
        out += [f"payout:{i}" for i in db.scalars(select(M.Payout.id).where(M.Payout.creator_id == uid, M.Payout.status.not_in(PAYOUT_OVER)).order_by(M.Payout.id))]
        ds = {k: v for k, v in db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == "disputes")) if not isinstance(v, dict) or v.get("status") not in ("won", "lost")}
        orders = {str(v["orderId"]) for v in ds.values() if isinstance(v, dict) and v.get("orderId")}
        of = set(db.scalars(select(O.id).where(mine, O.id.in_(orders)))) if orders else set()
        out += [f"dispute:{k}" for k, v in sorted(ds.items()) if isinstance(v, dict) and str(v.get("orderId")) in of]   # unmatched ones belong to nobody yet
        ahead = {s["orderId"]: s["id"] for s in getattr(db.get(M.KV, ("creator", "slots:" + uid), populate_existing=True), "value", None) or [] if s.get("orderId") and s["startAt"] > M.now_ms()}      # as the coach: held, or cancelled and paid back
        out += [f"session:{ahead[i]}" for i in db.scalars(select(O.id).where(O.id.in_(ahead), O.status == "paid").order_by(O.id))] if ahead else []
        out += [f"play:{i}" for i in renewing(db, uid)]      # Google would go on charging somebody who is gone; play_billing.look stops it within minutes
    return out

def money_settled(db: Session, uid: str) -> bool: return not unsettled(db, uid)

def owed(db: Session, uid: str) -> dict[str, int]:
    """Paise still standing in this person's name. Holds nothing up; for the notice to finance and to the person."""
    from . import models_ads as A
    from .ledger import LedgerEntry as L
    with db.no_autoflush:
        bal = db.scalar(select(func.coalesce(func.sum(L.net), 0)).where(L.account == "creator", L.creator_id == uid, L.status != "reversed"))
        ads = db.scalar(select(func.coalesce(func.sum(A.AdWalletEntry.amount), 0)).join(A.Advertiser, A.Advertiser.id == A.AdWalletEntry.advertiser_id).where(A.Advertiser.owner_id == uid))
    return {"earnings": int(bal or 0), "adWallet": int(ads or 0)}


LEAVING = "Your account is set to be deleted, so nothing new can be bought or started. Cancel the deletion first (Settings, Delete account)."
THEIRS = "This account is closing and can't take payments any more. Nothing was charged."
BUSY = "This account is being changed right now. Nothing was charged. Please try again in a moment."

TRIES, PAUSE = 4, 0.15

def may_begin(db: Session, me: str | None, *others: str | None, leaving_may: bool = False) -> None:
    """Before anything new with money: not for, and not to, somebody whose account is being deleted. Refunds, webhooks and whatever was begun never ask.
    The rows are held FOR KEY SHARE to the end of the transaction, so an erasure (FOR UPDATE) either waits and then finds the new payment, or was first and
    is seen here. Taken without waiting (SKIP LOCKED): the caller may hold a lock the erasure wants.
    leaving_may: taking one's own money out (a payout) is allowed until the erasure itself."""
    from .pay_orders import PayError
    ids = sorted({i for i in (me, *others) if i}); db.flush()
    q = select(M.User.id, M.User.settings).where(M.User.id.in_(ids)).order_by(M.User.id).with_for_update(read=True, key_share=True, skip_locked=True)
    got = dict(db.execute(q).all())
    for _ in range(TRIES):   # an upload's reservation holds its person for a moment; an erasure, for long, isn't waited for
        if len(got) == len(ids): break
        time.sleep(PAUSE); got = dict(db.execute(q).all())
    for i in ids:
        if i not in got: raise PayError(409, BUSY, "account_busy")
        s = got[i] or {}
        if s.get("deletedAt") or (s.get("deleteAt") and not leaving_may): raise PayError(403, LEAVING if i == me else THEIRS, "account_leaving")
