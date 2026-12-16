"""May this person see this Blink? ONE answer, for the tray, one Blink by id (view, reply, vote, stickers), chains and highlights.
Read once per request and per viewer: ask `Viewer(db, u)` and then `sees(s)` for every Blink."""
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .leaving import leaving
from .private_account import is_private


def alive(s: M.Spark) -> bool: return (s.expires_at or s.at + 86_400_000) > M.now_ms()

def removed(a: M.User | None) -> bool: return not a or bool(a.suspended) or bool((a.settings or {}).get("deletedAt")) or leaving(a)


def chosen(s: M.Spark, uid: str) -> bool:
    """The author's own choice of people. A stored choice that can't be read lets nobody in."""
    inc, hid = s.include_ids, s.hide_from
    return (inc is None or (isinstance(inc, list) and uid in inc)) and (hid is None or (isinstance(hid, list) and uid not in hid))

def for_some(s: M.Spark) -> bool: return bool(s.close) or s.include_ids is not None or s.hide_from is not None


class Viewer:
    def __init__(self, db: Session, u: M.User, close: set | None = None, follows: set | None = None):
        """close, follows: from a caller who has just read them (my_circles; everybody u follows, not a part of them)."""
        from .routes_feed import my_circles
        from .leaving import Blocked
        self.db, self.u, self.blocked, self.close = db, u, Blocked(db, u.id), my_circles(db, u) if close is None else close
        self.follows = set(db.scalars(select(M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind == "follow"))) if follows is None else follows
        self.authors: dict[str, M.User | None] = {}

    def load(self, ids) -> None:
        """The authors of a list in one query."""
        if ids := set(ids) - set(self.authors): self.authors.update(dict.fromkeys(ids) | {a.id: a for a in self.db.scalars(select(M.User).where(M.User.id.in_(ids)))}); self.blocked.load(ids)

    def person(self, uid: str) -> bool:
        """Anything at all of this author: not removed, no block either way, not a private account I don't follow."""
        if uid == self.u.id: return True
        self.load([uid]); a = self.authors[uid]
        return not removed(a) and uid not in self.blocked and (not is_private(a) or uid in self.follows)

    def sees(self, s: M.Spark, kept: bool = False) -> bool:
        """kept: its author keeps it on the profile (a highlight), so it doesn't end with its time."""
        if not kept and not alive(s): return False
        if s.author_id == self.u.id: return True
        if not s.chain_id: return self._alone(s)
        # A frame of a chain is never seen without its first Blink (also after that one has ended; gone: by nobody). Who started the chain sees
        # every frame that was added to it, unless the person is blocked, private or gone.
        root = self.db.get(M.Spark, s.chain_id)
        if not root: return False
        if root.author_id == self.u.id: return self.person(s.author_id)
        return self._alone(root) and self._alone(s)

    def _alone(self, s: M.Spark) -> bool:
        return self.person(s.author_id) and (not s.close or s.author_id in self.close) and chosen(s, self.u.id)

    def in_tray(self, s: M.Spark) -> bool:
        """What is put before me unasked: also not what I muted or hid. Opened by its id, it is mine to look at."""
        from .content_prefs import active, muted_author
        if not self.sees(s): return False
        p = active(self.db, self.u, "glow")
        return s.author_id == self.u.id or not (s.id in p["hide"].get("story", set()) | p["ni"].get("story", set()) or muted_author(p, s.author_id, "stories"))
