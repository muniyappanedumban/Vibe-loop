"""Who may meet whom in Glow discovery (vlq #349): blocks both ways, suspended accounts, private profiles and the person's own hides.
routes_feed.can_see() covers audience and private profiles only; blocks are up to each list, so every list here goes through this."""
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M


class Viewer:
    def __init__(self, db: Session, me: M.User):
        from .leaving import Blocked
        from .content_prefs import active
        self.db, self.me, self.blocked, self.prefs = db, me, Blocked(db, me.id), active(db, me)
        self._ok: dict[str | None, bool] = {}; self._held: list = []

    def person(self, uid: str | None) -> bool:
        """May they meet at all? Yourself always; never across a block (either way), a suspended or a missing account."""
        if uid == self.me.id: return True
        if uid not in self._ok:
            from .leaving import leaving
            a = self.db.get(M.User, uid) if uid and uid not in self.blocked else None
            st = (getattr(a, "settings", None) or {}) if a else {}
            self._ok[uid] = bool(a) and not a.suspended and not st.get("deletedAt") and not (hasattr(a, "settings") and leaving(a))   # suspended, erased or leaving: as leaving.gone_for
        return self._ok[uid]

    def post(self, p: M.Post | None) -> bool:
        """May I open it? (a link, a trail step, an answer)"""
        from .routes_feed import can_see
        return bool(p) and not p.hidden and self.person(p.author_id) and can_see(self.db, p, self.me)

    def suggest(self, p: M.Post | None) -> bool:
        """May it be put in front of me? Also respects what I hid, muted or marked not interested."""
        from .content_prefs import post_blocked
        return self.post(p) and not (p.author_id != self.me.id and post_blocked(self.prefs, p))

    def authors(self, col):
        """SQL condition for a list's LIMIT, so blocked or suspended authors don't use it up."""
        from .leaving import LIST
        gone = select(M.User.id).where(M.User.suspended.is_(True) | M.User.settings["deletedAt"].as_string().is_not(None))
        from .leaving import blocked_sql
        return blocked_sql(col, self.me.id) & col.notin_(gone) & (col.notin_(select(M.KV.key).where(M.KV.ns == LIST)) | (col == self.me.id))

    def warm(self, uids):
        """One query for many people, so person() asks no more (the identity map answers db.get)."""
        ids = [i for i in set(uids) if i and i not in self._ok]
        if ids: self._held += self.db.scalars(select(M.User).where(M.User.id.in_(ids))); self.blocked.load(ids)      # held in a name: SQLAlchemy forgets rows nobody holds, and then asks for each one again
