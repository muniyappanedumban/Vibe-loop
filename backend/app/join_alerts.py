"""R71: many new accounts come into one group at once. Its admins are told once, and how to make people ask first. Nobody is kept out by this.
Counted: people who join by themselves (public group, QR code, admission code) or ask to. People an admin adds are the admin's own choice.
Kept for ten minutes: when somebody came and whether the account was new. Who it was isn't kept, only a short mark so that nobody counts twice. Switch features.joinAlerts (OFF)."""
import hashlib
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .kvutil import kv_lock

BASE["features"].setdefault("joinAlerts", False)
NS, WITHIN, MANY, NEW, AGAIN = "join_burst", 10 * 60_000, 10, 7 * 86_400_000, 6 * 3_600_000


def burst(came: list, now: int) -> bool:
    """came: [time, 1 for a new account, mark]. Ten in ten minutes, and more than half of them new: a class that joins together has older accounts too."""
    t = [x for x in came if now - x[0] < WITHIN]; return len(t) >= MANY and sum(x[1] for x in t) * 2 > len(t)

def came(db: Session, c: M.Conv, u: M.User) -> None:
    """Just before the commit that lets this person in, or notes that they asked."""
    from .config_resolver import resolve
    if resolve(db, None)["features"].get("joinAlerts") is not True: return
    now = M.now_ms(); r = kv_lock(db, NS, c.id); v = r.value or {}
    mark = hashlib.sha256(f"{c.id}:{u.id}".encode()).hexdigest()[:8]
    t = [x for x in v.get("t") or [] if now - x[0] < WITHIN and x[2] != mark][-99:] + [[now, int(now - (u.created_at or 0) < NEW), mark]]; told = v.get("told", 0)
    if burst(t, now) and now - told > AGAIN:
        from .routes_chat import my_state
        from .routes_groups import settings
        g = settings(c); told = now; asks = g.get("approval")
        for uid in {g["owner"], *g["admins"]} & set(c.members):
            hidden = my_state(c, uid).get("locked")      # a locked chat's name stays behind its PIN
            db.add(M.Notice(user_id=uid, kind="system", module="chat", title=f"Many new accounts are coming to {'one of your groups' if hidden else c.title}"[:200], **({} if hidden else {"route": "GroupInfo", "params": {"id": c.id}}),
                            body="Look at the requests before you let people in." if asks else "If you don't expect them, open Group info and let people ask before they join."))
    r.value = {"t": t, "told": told}; db.flush()      # autoflush is off: unflushed, the next kv_lock (populate_existing) would reload the old row and lose this one
