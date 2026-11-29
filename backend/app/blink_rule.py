"""May this person see this Blink? ONE answer, for the tray, one Blink by id (view, reply, vote, stickers), chains and highlights.
Read once per request and per viewer: ask `Viewer(db, u)` and then `sees(s)` for every Blink."""
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .private_account import is_private


def alive(s: M.Spark) -> bool: return (s.expires_at or s.at + 86_400_000) > M.now_ms()

def removed(a: M.User | None) -> bool: return not a or bool(a.suspended) or bool((a.settings or {}).get("deletedAt"))


class Viewer:
    def __init__(self, db: Session, u: M.User):
        from .routes_feed import blocked_ids, my_circles
        self.db, self.u, self.blocked, self.close = db, u, blocked_ids(db, u), my_circles(db, u)
        self.follows = set(db.scalars(select(M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind == "follow")))
        self.authors: dict[str, M.User | None] = {}

    def load(self, ids) -> None:
        """The authors of a list in one query."""
        if ids := set(ids) - set(self.authors): self.authors.update(dict.fromkeys(ids) | {a.id: a for a in self.db.scalars(select(M.User).where(M.User.id.in_(ids)))})

    def person(self, uid: str) -> bool:
        """Anything at all of this author: not removed, no block either way, not a private account I don't follow."""
        if uid == self.u.id: return True
        self.load([uid]); a = self.authors[uid]
        return not removed(a) and uid not in self.blocked and (not is_private(a) or uid in self.follows)

    def sees(self, s: M.Spark, kept: bool = False) -> bool:
        """kept: its author keeps it on the profile (a highlight), so it doesn't end with its time."""
        if not kept and not alive(s): return False
        return s.author_id == self.u.id or (self.person(s.author_id) and (not s.close or s.author_id in self.close))

    def sees_frame(self, root: M.Spark, f: M.Spark) -> bool:
        """A frame in its chain. Who started the chain sees every frame that was added to it, unless the person is blocked, private or gone."""
        return self.sees(root) and (self.sees(f) or (root.author_id == self.u.id and alive(f) and self.person(f.author_id)))

    def in_tray(self, s: M.Spark) -> bool:
        """What is put before me unasked: also not what I muted or hid. Opened by its id, it is mine to look at."""
        from .content_prefs import active, muted_author
        if not self.sees(s): return False
        p = active(self.db, self.u, "glow")
        return s.author_id == self.u.id or not (s.id in p["hide"].get("story", set()) | p["ni"].get("story", set()) or muted_author(p, s.author_id, "stories"))
