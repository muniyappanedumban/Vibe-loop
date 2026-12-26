"""Who may meet whom in Glow discovery (vlq #349): blocks both ways, suspended accounts, private profiles and the person's own hides.
routes_feed.can_see() covers audience and private profiles only; blocks are up to each list, so every list here goes through this."""
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M


class Viewer:
    hidden = None      # private or leaving authors, once picks() has looked a list up together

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
        known = {"hidden": self.hidden} if p and self.hidden is not None and p.author_id in self.hidden.known else {}
        return bool(p) and not p.hidden and self.person(p.author_id) and can_see(self.db, p, self.me, **known)

    def suggest(self, p: M.Post | None) -> bool:
        """May it be put in front of me? Also respects what I hid, muted or marked not interested."""
        from .content_prefs import post_blocked
        return self.post(p) and not (p.author_id != self.me.id and post_blocked(self.prefs, p))

    def picks(self, posts) -> list:
        """suggest() for a whole list: the same answers, with everybody in it looked up together (400 posts asked 2,000 questions one by one, vibeloop2 26 Dec)."""
        from .routes_v6 import HiddenAuthors
        if self.hidden is None: self.hidden = HiddenAuthors(self.db, self.me)
        posts = [p for p in posts if p]; ids = {p.author_id for p in posts}
        self.warm(ids); self.hidden.load(ids - {self.me.id}); return [p for p in posts if self.suggest(p)]

    def authors(self, col):
        """SQL condition for a list's LIMIT, so blocked or suspended authors don't use it up."""
        from .leaving import LIST, blocked_sql, gone_ids
        return blocked_sql(col, self.me.id) & col.notin_(gone_ids()) & (col.notin_(select(M.KV.key).where(M.KV.ns == LIST)) | (col == self.me.id))

    def warm(self, uids):
        """One query for many people, so person() asks no more (the identity map answers db.get)."""
        ids = [i for i in set(uids) if i and i not in self._ok]
        if ids: self._held += self.db.scalars(select(M.User).where(M.User.id.in_(ids))); self.blocked.load(ids)      # held in a name: SQLAlchemy forgets rows nobody holds, and then asks for each one again
