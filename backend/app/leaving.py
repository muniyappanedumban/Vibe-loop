"""An account whose deletion is running: hidden from others at once, erased only when the date is over AND its money is settled. Nothing is written into posts, so cancelling brings
everything back. Chats stay for the other side. The person's own export, sign-in and cancelling work."""
from sqlalchemy import and_, select
from sqlalchemy.orm import Session
from . import models as M

NS, TELL_AGAIN = "purge_wait", 30 * 86_400_000
WORDS = {"payment": "a payment that isn't finished", "payout": "a payout that isn't finished", "refund": "a refund that isn't finished",
         "refund_request": "a refund you asked for that isn't answered", "dispute": "a dispute about a payment"}

def leaving(u: M.User | None) -> bool:
    s = (u.settings if u else None) or {}; return bool(s.get("deleteAt")) and not s.get("deletedAt")

def hidden_from(me: M.User | None, t: M.User | None) -> bool: return leaving(t) and (me is None or t is None or me.id != t.id)

def leaving_ids(db: Session) -> set[str]:
    return set(db.scalars(select(M.User.id).where(and_(M.User.settings["deleteAt"].as_string().is_not(None), M.User.settings["deletedAt"].as_string().is_(None)))))

def words(reasons: list[str]) -> str:
    """Kinds only: no number of an order or a dispute in a notice."""
    return " and ".join(sorted({WORDS.get(r.split(":", 1)[0], "money that isn't settled") for r in reasons}))

def reasons(db: Session, uid: str) -> list[str]:
    from .money_settled import unsettled
    return unsettled(db, uid)

def may_erase(db: Session, u: M.User) -> list[str]:
    """The last question before the first step of an erasure: what still holds it (empty: nothing). The caller holds the person's row FOR UPDATE and has read nothing of money before
    it, so a payment either began earlier and is seen here, or waits for the row and is refused. What holds it is written down, and the person told, at first and every 30 days."""
    why, now = reasons(db, u.id), M.now_ms(); k = db.get(M.KV, (NS, u.id), populate_existing=True)
    if not why:
        if k: db.delete(k)
        return why
    v = dict(k.value) if k and isinstance(k.value, dict) else {}; told = v.get("told") if isinstance(v.get("told"), int) else 0
    if tell := told < now - TELL_AGAIN:
        db.add(M.Notice(user_id=u.id, kind="system", title="Your account can't be erased yet", body=f"There is {words(why)}. Your account stays hidden, and it is erased as soon as that is settled. You can still cancel in Privacy & Safety.", route="AccountStanding"))
    new = {"since": v.get("since") if isinstance(v.get("since"), int) else now, "reasons": why[:50], "at": now, "told": now if tell else told}
    if k: k.value = new
    else: db.add(M.KV(ns=NS, key=u.id, value=new))
    return why

def forget(db: Session, uid: str) -> None:
    if k := db.get(M.KV, (NS, uid)): db.delete(k)
