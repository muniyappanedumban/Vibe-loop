"""v4 micro-features: Mini Vote (post polls), Pin 3, Save Stack (collections), Love Trail (/me/likes), Friend Flame."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .leaving import gone_for
from .db import get_db
from . import models as M
from .security import current_user
from .serial import post_json, posts_json
from .v2common import DAY

router = APIRouter()
MAX_PINS = 3
MAX_COLLECTIONS = 50

def today() -> int: return M.now_ms() // DAY

# ---------- Friend Flame ----------
def flame_of(f: M.Friend) -> int:
    """Streak shows while it's alive: the last shared day is today or yesterday."""
    return f.flame if f.flame and f.flame_day is not None and f.flame_day >= today() - 1 else 0

def bump_flame(db: Session, sender: str, other: str):
    """Called on every 1:1 message. A day counts when both sides messaged; consecutive days extend the streak."""
    mine, theirs = db.get(M.Friend, (sender, other)), db.get(M.Friend, (other, sender))
    if not mine or not theirs: return
    d = today(); mine.last_msg_day = d
    if theirs.last_msg_day == d and mine.flame_day != d:
        n = (mine.flame + 1) if mine.flame_day == d - 1 else 1
        for f in (mine, theirs): f.flame, f.flame_day = n, d

# ---------- Mini Vote ----------
class VoteIn(BaseModel): option: int = Field(ge=0, le=3)
@router.post("/posts/{pid}/vote")
def vote(pid: str, b: VoteIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_feed import viewable_post
    p = viewable_post(db, pid, u)
    db.refresh(p, with_for_update={"key_share": True})      # one vote at a time: none is lost
    if not p.poll: raise HTTPException(400, "This post has no poll")
    if b.option >= len(p.poll["options"]): raise HTTPException(400, "Unknown option")
    if p.poll.get("right") is not None and p.author_id == u.id: raise HTTPException(409, "You wrote this quiz")
    if u.id in (p.poll.get("voters") or {}): raise HTTPException(409, "You already voted")
    poll = {**p.poll, "options": [dict(o) for o in p.poll["options"]], "voters": {**(p.poll.get("voters") or {}), u.id: b.option}}
    poll["options"][b.option]["votes"] += 1; p.poll = poll; db.commit(); return post_json(db, p, u)

# ---------- Pin 3 ----------
@router.post("/posts/{pid}/pin")
def pin(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.get(M.Post, pid)
    if not p or p.hidden or p.author_id != u.id: raise HTTPException(404, "Post not found")
    if p.pinned_at: p.pinned_at = None
    else:
        n = db.scalar(select(func.count()).select_from(M.Post).where(M.Post.author_id == u.id, M.Post.pinned_at != None, M.Post.hidden == False))  # noqa: E711,E712
        from .user_app import setting
        mx = setting(db, "limits.pinnedPostsMax", u); mx = MAX_PINS if mx is None else int(mx)   # R96
        if n >= mx: raise HTTPException(409, f"You can pin up to {mx} posts — unpin one first")
        p.pinned_at = M.now_ms()
    db.commit(); return post_json(db, p, u)

@router.get("/users/{uid}/pinned")
def pinned(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    uid = u.id if uid == "me" else uid
    from .routes_feed import can_see, blocked_ids
    if uid != u.id and uid in __import__("app.leaving", fromlist=["Away"]).Away(db, u): return []
    rows = db.scalars(select(M.Post).where(M.Post.author_id == uid, M.Post.pinned_at != None, M.Post.hidden == False, M.Post.publish_at.is_(None)).order_by(M.Post.pinned_at.desc()).limit(10)).all()  # noqa: E711,E712
    return posts_json(db, [p for p in rows if can_see(db, p, u)], u)

# ---------- Save Stack ----------
# EM-14-013 Together: a collection can be shared with friends, who can add and remove posts. Members live in KV
# ("col_members"/<collection id>, plus a reverse index "col_shared"/<user id>) — no new table.
def members_of(db: Session, cid: str) -> list[str]:
    r = db.get(M.KV, ("col_members", cid)); return list(((r.value or {}) if r else {}).get("members") or [])

def _set_members(db: Session, cid: str, members: list[str]):
    old = set(members_of(db, cid)); new = set(members)
    r = db.get(M.KV, ("col_members", cid))
    if r: r.value = {"members": sorted(new)}
    else: db.add(M.KV(ns="col_members", key=cid, value={"members": sorted(new)}))
    for uid in old ^ new:
        x = db.get(M.KV, ("col_shared", uid)); cols = set(((x.value or {}) if x else {}).get("cols") or [])
        cols = cols | {cid} if uid in new else cols - {cid}
        if x: x.value = {"cols": sorted(cols)}
        else: db.add(M.KV(ns="col_shared", key=uid, value={"cols": sorted(cols)}))

def can_edit(db: Session, c: M.Collection, u: M.User) -> bool:
    """Its owner, and who they share it with: not while either has blocked the other."""
    from .v2common import blocked_between
    return c.owner_id == u.id or (u.id in members_of(db, c.id) and not blocked_between(db, u.id, c.owner_id))

def col_json(c: M.Collection, db: Session | None = None, u: M.User | None = None) -> dict:
    out = {"id": c.id, "name": c.name, "items": c.items or [], "count": len(c.items or []), "at": c.at}
    if db is not None and u is not None:
        from .leaving import gone_for
        mem = members_of(db, c.id); owner = db.get(M.User, c.owner_id)
        out.update(mine=c.owner_id == u.id, owner={"id": owner.id, "name": owner.name, "handle": owner.handle} if not gone_for(u, owner) else None,
                   members=[{"id": x.id, "name": x.name, "handle": x.handle} for x in (db.get(M.User, i) for i in mem) if not gone_for(u, x)], shared=bool(mem))
        if c.owner_id != u.id:  # members only see posts they're allowed to see
            from .routes_feed import blocked_ids, can_see
            blocked = __import__("app.leaving", fromlist=["Blocked"]).Blocked(db, u.id)
            _ps = {p.id: p for p in __import__("app.leaving", fromlist=["pre"]).pre(blocked, db.scalars(select(M.Post).where(M.Post.id.in_(list(c.items or []) or [""]))), "author_id")}
            _hid = __import__("app.routes_v6", fromlist=["hidden_private"]).hidden_private(db, u).load(p.author_id for p in _ps.values())   # scale: one load for the collection, not one author per Drop
            vis = [pid for pid in (c.items or []) if (p := _ps.get(pid)) and not p.hidden and p.author_id not in blocked and can_see(db, p, u, None, _hid)]
            out.update(items=vis, count=len(vis))
    return out

@router.get("/collections")
def collections(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    own = list(db.scalars(select(M.Collection).where(M.Collection.owner_id == u.id).order_by(M.Collection.at)))
    x = db.get(M.KV, ("col_shared", u.id)); shared_ids = ((x.value or {}) if x else {}).get("cols") or []
    shared = [c for c in (db.get(M.Collection, i) for i in shared_ids) if c and can_edit(db, c, u)]
    if not _tools(db, u): return [col_json(c, db, u) for c in own + shared]
    pos = {x: i for i, x in enumerate(_order(db, u))}; rows = sorted(own + shared, key=lambda c: pos.get(c.id, len(pos)))   # stable: unlisted ones keep today's order, after
    priv = _privates(db, [c.id for c in rows])
    return [{**col_json(c, db, u), "private": c.id in priv} for c in rows]

class MemberIn(BaseModel): userId: str = Field(min_length=1, max_length=40)

@router.post("/collections/{cid}/members")
def add_member(cid: str, b: MemberIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = db.get(M.Collection, cid)
    if not c or c.owner_id != u.id: raise HTTPException(404, "Collection not found")
    from .v2common import are_friends, blocked_between
    t = db.get(M.User, b.userId)
    if gone_for(u, t) or t.id == u.id or blocked_between(db, u.id, t.id) or not are_friends(db, u.id, t.id): raise HTTPException(400, "You can share collections with friends")
    if _tools(db, u) and _private(db, cid): raise HTTPException(409, "This collection is private. Make it shared first")   # UX lane 1 (stackTools)
    mem = members_of(db, cid)
    if len(mem) >= 20: raise HTTPException(409, "A collection can be shared with up to 20 friends")
    from .v2common import chat_notice
    if t.id not in mem:   # told once, when added: repeating the call must not push them again
        _set_members(db, cid, [*mem, t.id])
        chat_notice(db, t.id, "collection", f"{u.name} shared a collection with you", c.name, "SaveStack", {})
    db.commit(); return col_json(c, db, u)

@router.delete("/collections/{cid}/members/{uid}")
def remove_member(cid: str, uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = db.get(M.Collection, cid)
    if not c or (c.owner_id != u.id and uid != u.id) or uid not in members_of(db, cid): raise HTTPException(404, "Not found")
    _set_members(db, cid, [m for m in members_of(db, cid) if m != uid]); db.commit()
    return col_json(c, db, u) if c.owner_id == u.id else {"left": True}

class ColIn(BaseModel): id: str | None = Field(default=None, pattern=r"^[\w-]{3,40}$"); name: str = Field(min_length=1, max_length=40)
@router.post("/collections")
def new_collection(b: ColIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if b.id and (ex := db.get(M.Collection, b.id)):
        if ex.owner_id != u.id: raise HTTPException(409, "Id in use")
        return col_json(ex)
    if db.scalar(select(func.count()).select_from(M.Collection).where(M.Collection.owner_id == u.id)) >= MAX_COLLECTIONS: raise HTTPException(409, "Too many collections")
    c = M.Collection(id=b.id or M.nid("col"), owner_id=u.id, name=b.name.strip()); db.add(c); db.commit(); return col_json(c)

class ItemIn(BaseModel): postId: str = Field(min_length=1, max_length=40)
@router.post("/collections/{cid}/items")
def add_item(cid: str, b: ItemIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = db.get(M.Collection, cid)
    if not c or not can_edit(db, c, u): raise HTTPException(404, "Collection not found")
    from .routes_feed import viewable_post
    viewable_post(db, b.postId, u)
    if b.postId not in (c.items or []): c.items = [b.postId, *(c.items or [])][:500]
    db.commit(); return col_json(c, db, u)

@router.delete("/collections/{cid}/items/{pid}")
def remove_item(cid: str, pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = db.get(M.Collection, cid)
    if not c or not can_edit(db, c, u): raise HTTPException(404, "Collection not found")
    c.items = [x for x in (c.items or []) if x != pid]; db.commit(); return col_json(c, db, u)

# ---------- UX lane 1 (vibeloop8): rename, reorder, move between collections, private or shared (switch stackTools, OFF) ----------
# Kept where the data already is: the name on the collection row; the person's order in kv col_order/<user id>; private in kv col_meta/<collection id>.
from .config_resolver import BASE as _BASE  # noqa: E402
from .feature_registry import META as _META  # noqa: E402
_BASE["features"].setdefault("stackTools", False); _META["stackTools"] = ("glow", "vibeloop8", "normal", [])

def _tools(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, "stackTools")
def _need_tools(db: Session, u: M.User):
    if not _tools(db, u): raise HTTPException(404, "Not available")
def _order(db: Session, u: M.User) -> list[str]:
    x = db.get(M.KV, ("col_order", u.id)); return [i for i in ((x.value or {}) if x else {}).get("ids") or [] if isinstance(i, str)]
def _private(db: Session, cid: str) -> bool:
    x = db.get(M.KV, ("col_meta", cid)); return bool(((x.value or {}) if x else {}).get("private"))
def _privates(db: Session, cids: list[str]) -> set[str]:
    if not cids: return set()
    return {k.key for k in db.scalars(select(M.KV).where(M.KV.ns == "col_meta", M.KV.key.in_(cids))) if (k.value or {}).get("private")}

class ColEdit(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=40); private: bool | None = None

@router.patch("/collections/{cid}")
def edit_collection(cid: str, b: ColEdit, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Only its owner. Private takes every friend off it (they are not told, as when the owner removes one)."""
    _need_tools(db, u); c = db.get(M.Collection, cid)
    if not c or c.owner_id != u.id: raise HTTPException(404, "Collection not found")
    if b.name is not None:
        name = " ".join(b.name.split())
        if not name: raise HTTPException(422, "Give the collection a name")
        c.name = name
    if b.private is not None:
        from .kvutil import kv_put
        kv_put(db, "col_meta", cid, {"private": b.private})
        if b.private and members_of(db, cid): _set_members(db, cid, [])
    db.commit(); return {**col_json(c, db, u), "private": _private(db, cid)}

class OrderIn(BaseModel): order: list[str] = Field(max_length=MAX_COLLECTIONS + 200)

@router.patch("/collections")
def order_collections(b: OrderIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The person's own order of the collections they see (their own and those shared with them). Unknown ids are left out."""
    _need_tools(db, u)
    from .kvutil import kv_put
    seen = {c.id for c in db.scalars(select(M.Collection).where(M.Collection.owner_id == u.id))}
    x = db.get(M.KV, ("col_shared", u.id)); seen |= set(((x.value or {}) if x else {}).get("cols") or [])
    ids = list(dict.fromkeys(i for i in b.order if i in seen)); kv_put(db, "col_order", u.id, {"ids": ids}); db.commit()
    return {"order": ids}

@router.get("/collections/{cid}/posts")
def collection_posts(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """What is in it, as the person may see it (the same rule as the list), newest saved first."""
    _need_tools(db, u); c = db.get(M.Collection, cid)
    if not c or not can_edit(db, c, u): raise HTTPException(404, "Collection not found")
    from .routes_ranking import _visible
    ids = col_json(c, db, u)["items"]
    rows = {p.id: p for p in db.scalars(select(M.Post).where(M.Post.id.in_(ids or [""]), M.Post.hidden == False))}  # noqa: E712
    ok = {p.id for p in _visible(db, u, list(rows.values()))}
    return {"id": c.id, "posts": posts_json(db, [rows[i] for i in ids if i in ok][:200], u)}

class MoveIn(BaseModel): to: str = Field(min_length=1, max_length=40)

@router.post("/collections/{cid}/items/{pid}/move")
def move_item(cid: str, pid: str, b: MoveIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Out of one collection and into another, both ones this person may change. Already there: it only leaves the first."""
    _need_tools(db, u); a, t = db.get(M.Collection, cid), db.get(M.Collection, b.to)
    if not a or not can_edit(db, a, u) or not t or not can_edit(db, t, u): raise HTTPException(404, "Collection not found")
    if cid == b.to: raise HTTPException(422, "Pick another collection")
    if pid not in (a.items or []): raise HTTPException(404, "This post is not in the collection")
    from .routes_feed import viewable_post
    viewable_post(db, pid, u)
    if pid not in (t.items or []): t.items = [pid, *(t.items or [])][:500]
    a.items = [x for x in (a.items or []) if x != pid]; db.commit()
    return {"from": col_json(a, db, u), "to": col_json(t, db, u)}

# ---------- Love Trail ----------
@router.get("/me/likes")
def my_likes(cursor: int = Query(0, ge=0), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_feed import can_see, my_circles
    from .routes_v6 import hidden_private
    circles, hid = my_circles(db, u), hidden_private(db, u)   # away people: away_sql in the query and can_see below
    q = (select(M.PostReaction, M.Post).join(M.Post, M.Post.id == M.PostReaction.post_id)
         .where(M.PostReaction.user_id == u.id, M.Post.hidden == False).order_by(M.PostReaction.at.desc(), M.Post.at.desc(), M.Post.id))  # noqa: E712
    q = q.where(__import__("app.leaving", fromlist=["away_sql"]).away_sql(M.Post.author_id, u.id))
    # away_sql covers blocked, leaving and deactivated; leaving.gone_for also keeps out a suspended or erased author (staff suspension
    # leaves the posts in place), so their liked posts don't come back here either
    q = q.join(M.User, M.User.id == M.Post.author_id).where(M.User.suspended == False, M.User.settings["deletedAt"].as_string().is_(None))  # noqa: E712
    page, off, more = [], cursor, False
    while True:  # skip posts I may not see, keep pages full; the cursor counts rows looked at
        rows = db.execute(q.offset(off).limit(41)).all(); hid.load(p.author_id for _, p in rows)
        for r, p in rows:
            if not can_see(db, p, u, circles, hid): off += 1; continue
            if len(page) == 20: more = True; break
            page.append((r, p)); off += 1
        if more or len(rows) < 41: break
    items = [{**pj, "myReact": r.key, "reactedAt": r.at} for (r, p), pj in zip(page, posts_json(db, [p for _, p in page], u))]
    return {"items": items, "nextCursor": off if more else None}
