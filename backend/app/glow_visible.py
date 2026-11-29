"""Who may meet whom in Glow discovery (vlq #349): blocks both ways, suspended accounts, private profiles and the person's own hides.
routes_feed.can_see() covers audience and private profiles only; blocks are up to each list, so every list here goes through this."""
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M


class Viewer:
    def __init__(self, db: Session, me: M.User):
        from .routes_feed import blocked_ids
        from .content_prefs import active
        self.db, self.me, self.blocked, self.prefs = db, me, blocked_ids(db, me), active(db, me)
        self._ok: dict[str | None, bool] = {}

    def person(self, uid: str | None) -> bool:
        """May they meet at all? Yourself always; never across a block (either way), a suspended or a missing account."""
        if uid == self.me.id: return True
        if uid not in self._ok:
            a = self.db.get(M.User, uid) if uid and uid not in self.blocked else None
            self._ok[uid] = bool(a and not a.suspended)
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
        return col.notin_(self.blocked | {""}) & col.notin_(select(M.User.id).where(M.User.suspended.is_(True)))
