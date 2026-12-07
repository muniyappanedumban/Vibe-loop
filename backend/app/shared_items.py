"""One rule for everything one person puts into another's lists (planner events and tasks, notes): who may be asked, what is shown, and how the documents are written.
Nobody is put into anything: an invitation waits in the inbox ("ok": False) until it is accepted. Entries from before there was an answer have no "ok" and count as accepted.
Each person's things are one KV document. Whoever changes one holds its row and has read it again. Order, always: the people (KEY SHARE, by id), the owner's document, the inboxes by id."""
import copy
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .kvutil import kv_lock
from .leaving import gone_for

OPEN_FROM_ONE, WAIT_MAX, ACCEPT_MAX, FULL, NO = 10, 100, 2000, "Your list is full. Take something out first", "Someone on that list can't be invited"

def here(u: M.User | None) -> bool: return u is not None and not u.suspended and not (u.settings or {}).get("deletedAt")

def may_invite(db: Session, me: M.User, t: M.User | None) -> bool:
    """An invitation is a message: the rule of open_dm, and the answer never says which part of it refused."""
    from .v2common import are_friends, can_message, prof
    if gone_for(me, t) or t.id == me.id: return False
    try: can_message(db, me, t)
    except HTTPException: return False
    return prof(t)["who_can_message"] != "friends" or are_friends(db, me.id, t.id)

def between(db: Session, owner: str, uid: str) -> bool:
    """May what `owner` shared still be shown to `uid`, and changed by them?"""
    from .v2common import blocked_between
    return owner == uid or (not gone_for(None, db.get(M.User, owner)) and not blocked_between(db, owner, uid))

def people(db: Session, *ids) -> None:
    """Held so that no erasure runs meanwhile; read again: one of them may have been erased while this waited."""
    if x := sorted({i for i in ids if isinstance(i, str)}): db.scalars(select(M.User).where(M.User.id.in_(x)).order_by(M.User.id).with_for_update(read=True, key_share=True).execution_options(populate_existing=True)).all()

def writer(db: Session, u: M.User, *ids) -> None:
    people(db, u.id, *ids)
    if not here(u): db.rollback(); raise HTTPException(401, "This account has been deleted")

class Held:
    """A document under its row's lock, as a copy: the stored one is compared with it when it is written."""
    def __init__(self, db: Session, ns: str, uid: str, new: bool = True):
        """new=False: where something is only taken out. A row that isn't there isn't made (its person may be erased just now, and nothing of theirs comes back)."""
        db.flush()      # the app's sessions don't flush by themselves, and reading the row again throws away what was set on it and not flushed (the same inbox twice in one request)
        self.row = kv_lock(db, ns, uid) if new else db.get(M.KV, (ns, uid), with_for_update=True, populate_existing=True); self.d = copy.deepcopy(self.row.value) if self.row is not None and isinstance(self.row.value, dict) else {}
    def save(self) -> None:
        if self.row is not None: self.row.value = self.d

def opened(db: Session, u: M.User, ns: str, owner: str, named, *new) -> Held:
    """The document, with everybody held whose inbox this may touch: named(document) names them. Read once without its lock to learn them, then the people, then the document; somebody new in it
    meanwhile: from the beginning. (Taking the inbox of somebody who isn't held would be a circle with their erasure.)"""
    for _ in range(3):
        db.flush(); r = db.get(M.KV, (ns, owner), populate_existing=True); had = [x for x in named(r.value if r and isinstance(r.value, dict) else {}) if isinstance(x, str)]
        writer(db, u, owner, *had, *new); h = Held(db, ns, owner, new=owner == u.id)
        if {x for x in named(h.d) if isinstance(x, str)} <= {u.id, owner, *had, *new}: return h
        db.rollback()
    raise HTTPException(409, "That was just changed. Please try again")

def inboxes(db: Session, ns: str, had, new) -> None:
    """Every inbox a request will touch, in ONE pass by id, before anything is written: taken one kind after the other they'd be a circle."""
    for g in sorted({x for x in (*had, *new) if isinstance(x, str)}): Held(db, ns, g, new=g in new and g not in had)

def refs(db: Session, ns: str, uid: str) -> list[dict]:
    r = db.get(M.KV, (ns, uid)); v = r.value.get("items") if r and isinstance(r.value, dict) else None
    return [x for x in v if isinstance(x, dict) and isinstance(x.get("owner"), str) and isinstance(x.get("id"), str)] if isinstance(v, list) else []
def waiting(x: dict) -> bool: return x.get("ok") is False
def accepted(db: Session, ns: str, uid: str, owner: str, iid: str) -> bool: return any(x["owner"] == owner and x["id"] == iid and not waiting(x) for x in refs(db, ns, uid))

def state(db: Session, ns: str, g: str, x: dict) -> str:
    """Of a waiting entry: "shown" to the guest, "hidden" (blocked, suspended: may come back), or "gone" (its item, or the guest in it, isn't there any more). Owners' documents are read without
    a lock, and after the inbox was taken: whoever writes an entry writes the item in the same commit. A document that can't be read hides, it doesn't make anything gone."""
    if not isinstance(x.get("owner"), str) or not isinstance(x.get("id"), str): return "gone"
    doc, key = ("notes", "items") if ns == "notes_in" else ("planner", f"{x.get('kind')}s"); db.flush(); r = db.get(M.KV, (doc, x["owner"]), populate_existing=True)
    if r is None: return "gone"
    v = r.value.get(key) if isinstance(r.value, dict) else None
    if not isinstance(v, list): return "hidden"
    e = next((e for e in v if isinstance(e, dict) and e.get("id") == x["id"]), None)
    if e is None or g not in (e.get("guests" if x.get("kind") == "event" else "shared") or []): return "gone"
    return "shown" if between(db, x["owner"], g) else "hidden"

def room(db: Session, ns: str, g: str, u: M.User, items: list) -> list | None:
    """Asked only when the raw count has reached the cap. Places are taken by what the guest would be shown; what is hidden stays and takes none (or nobody could ever make room), what is gone goes.
    Friends aren't refused by it (OPEN_FROM_ONE holds for them too). None: no room."""
    from .v2common import are_friends
    st = [state(db, ns, g, x) if waiting(x) else "" for x in items]
    if st.count("shown") >= WAIT_MAX and not are_friends(db, u.id, g): return None
    return [x for x, s in zip(items, st) if s != "gone"]

def with_due(db: Session, ns: str, due, batch: int = 500):
    """The people in whose document due(document) finds something, a few hundred documents a query and without a lock. One that can't be read is given too: its own turn says so in the log."""
    last = ""
    while rows := db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == ns, M.KV.key > last).order_by(M.KV.key).limit(batch)).all():
        last = rows[-1][0]
        for uid, v in rows:
            try: yes = bool(due(v))
            except Exception: yes = True
            if yes: yield uid

def names(v, me: str) -> list[str]:
    if not isinstance(v, list) or len(v) > 50 or not all(isinstance(x, str) for x in v): raise HTTPException(400, "up to 50 users")
    return [x for x in dict.fromkeys(v) if x != me]

def change(db: Session, u: M.User, ns: str, had: list, new: list, ref: dict) -> list[str]:
    """Who is in it now. Asked are only the new ones; who is taken out loses the entry. The caller holds the people and the document."""
    had = [x for x in had if isinstance(x, str)]; add, gone = [x for x in new if x not in had], [x for x in had if x not in new]
    if add and not all(may_invite(db, u, db.get(M.User, x)) for x in add): raise HTTPException(400, NO)
    for g in sorted({*add, *gone}):
        h = Held(db, ns, g, new=g in add); items = [x for x in h.d.get("items") or [] if isinstance(x, dict) and not (x.get("owner") == u.id and x.get("id") == ref["id"])]
        if g in add:
            if sum(1 for x in items if waiting(x)) >= WAIT_MAX: items = room(db, ns, g, u, items)
            if items is None: raise HTTPException(400, NO)      # says nothing about somebody else's inbox
            if sum(1 for x in items if x.get("owner") == u.id and waiting(x)) >= OPEN_FROM_ONE: raise HTTPException(409, "Too many invitations are waiting for an answer")
            items.append({**ref, "owner": u.id, "ok": False})
        h.d["items"] = items; h.save()
    return new

def answer(db: Session, ns: str, uid: str, owner: str, iid: str, yes: bool) -> bool:
    """Accept or take out of one's list. False: there is nothing of that. The caller holds the owner's document."""
    h = Held(db, ns, uid, new=False); items = [x for x in h.d.get("items") or [] if isinstance(x, dict)]
    if not any(x.get("owner") == owner and x.get("id") == iid for x in items): return False
    mine = lambda x: x.get("owner") == owner and x.get("id") == iid
    if yes and any(mine(x) and waiting(x) for x in items) and sum(1 for x in items if not waiting(x)) >= ACCEPT_MAX: raise HTTPException(409, FULL)      # said to the person themselves; a no always works
    h.d["items"] = [{**x, "ok": True} if mine(x) else x for x in items] if yes else [x for x in items if not mine(x)]; h.save(); return True

def limit(u: M.User, req) -> None:
    from .ratelimit import client_ip, enforce_write
    enforce_write("invite_item", u.id, client_ip(req) if req is not None else "")      # the bucket is in ratelimit.WRITE_LIMITS, so its admin settings exist from the start
