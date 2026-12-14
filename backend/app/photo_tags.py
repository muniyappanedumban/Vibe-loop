"""R72 slice 3 (vibeloop7): tag people on a photo, APPROVE BEFORE SHOWING (owner decision via the coordinator). features.photoTags, OFF.

  POST   /posts/{pid}/tags {userId, x, y}        the Drop's author tags someone at a spot (x, y from 0 to 1). The person gets a notice.
  GET    /posts/{pid}/tags                       approved tags; the author and the tagged person also see their own pending ones
  POST   /posts/{pid}/tags/{uid}/approve         only the tagged person: from then on everybody who can see the Drop sees the tag
  DELETE /posts/{pid}/tags/{uid}                 the tagged person (any time, also after approving) or the author takes it off. When the
                                                 tagged person does, a "declined" marker stays (never shown, only they can clear it with a second
                                                 DELETE) and the author can't tag them on that Drop again. One notice per Drop and person, ever.
Only between people adult.may_meet allows (an under-18 and an adult only as friends). Rate-limited as a post.
  GET    /me/tags/pending                        tags waiting for my answer
Nobody else sees a tag before its person said yes. A blocked pair can't tag each other, and a tag between people who blocked
each other later is not shown. KV ns "phototag", key "<postId>:<taggedId>", value {by, x, y, status, at}: erased with the
tagged person (erase_extra.BY_PERSON, the key holds their id), with the Drop's author (BY_POST: the tags of their Drops),
and given in the tagged person's download (export_kv)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user
from .ratelimit import write_limit

router = APIRouter()
NS, MAX = "phototag", 20


def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "photoTags"): raise HTTPException(403, "Photo tags are turned off")


def _tags(db: Session, pid: str) -> list[M.KV]:
    return list(db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.startswith(pid + ":"))))


def _json(db: Session, r: M.KV) -> dict:
    uid = r.key.split(":", 1)[1]; t = db.get(M.User, uid); v = r.value or {}
    return {"userId": uid, "handle": t.handle if t else None, "name": t.name if t else None, "x": v.get("x"), "y": v.get("y"), "status": v.get("status"), "at": v.get("at")}


class TagIn(BaseModel):
    userId: str = Field(min_length=1, max_length=40); x: float = Field(ge=0, le=1); y: float = Field(ge=0, le=1)


@router.post("/posts/{pid}/tags")
def add_tag(pid: str, b: TagIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    _on(db, u)
    from .leaving import blocked_between, gone_for
    p = db.get(M.Post, pid[:40])
    if not p or p.hidden or p.author_id != u.id: raise HTTPException(404, "Post not found")
    if not (p.media_url or p.media): raise HTTPException(400, "Only photos can have people tagged")
    t = db.get(M.User, b.userId)
    if not t or gone_for(u, t) or t.id == u.id: raise HTTPException(404, "Person not found")
    from .adult import may_meet
    if blocked_between(db, u.id, t.id) or not may_meet(db, u, t): raise HTTPException(400, "You can't tag this person")
    rows = _tags(db, p.id)
    rows = [x for x in rows if (x.value or {}).get("status") != "declined"]
    if len(rows) >= MAX and not any(r.key == f"{p.id}:{t.id}" for r in rows): raise HTTPException(409, f"Up to {MAX} people per photo")
    r = db.get(M.KV, (NS, f"{p.id}:{t.id}"))
    if r and (r.value or {}).get("status") == "declined": raise HTTPException(400, "You can't tag this person")   # they said no or took it off: not again on this Drop
    from .comment_rules import may_tag
    if not r and not may_tag(db, t, u): raise HTTPException(400, "You can't tag this person")      # their own "who can tag me"
    if r: r.value = {**(r.value or {}), "x": b.x, "y": b.y}   # moving it keeps their answer
    else:
        r = M.KV(ns=NS, key=f"{p.id}:{t.id}", value={"by": u.id, "x": b.x, "y": b.y, "status": "pending", "at": M.now_ms(), "told": True}); db.add(r)
        told = db.get(M.KV, ("phototold", f"{p.id}:{t.id}"))      # one notice per Drop and person, ever
        if not told: db.add(M.KV(ns="phototold", key=f"{p.id}:{t.id}", value={"at": M.now_ms()}))
        if not told: db.add(M.Notice(user_id=t.id, kind="system", title=f"{u.name} wants to tag you in a photo"[:200], body="It shows only if you approve it.", route="PostDetail", params={"id": p.id, "tagAsk": True}))
    db.commit(); return _json(db, r)


@router.get("/posts/{pid}/tags")
def list_tags(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    from .routes_feed import viewable_post
    from .leaving import blocked_between
    p = viewable_post(db, pid[:40], u); out = []
    for r in _tags(db, p.id):
        uid = r.key.split(":", 1)[1]; st = (r.value or {}).get("status")
        if st == "declined": continue      # a marker only: never shown
        if (st != "approved" or p.audience == "chosen") and u.id not in (p.author_id, uid): continue      # chosen people: only the author sees who else is in it
        if uid != u.id and blocked_between(db, u.id, uid): continue
        if blocked_between(db, p.author_id, uid): continue
        out.append(_json(db, r))
    return {"items": out}


@router.post("/posts/{pid}/tags/{uid}/approve")
def approve(pid: str, uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    r = db.get(M.KV, (NS, f"{pid[:40]}:{uid[:40]}"))
    if not r or uid != u.id or (r.value or {}).get("status") == "declined": raise HTTPException(404, "Tag not found")
    from .leaving import gone_for
    p = db.get(M.Post, pid[:40]); by = db.get(M.User, str((r.value or {}).get("by") or ""))
    if not p or p.hidden or gone_for(u, by) or gone_for(u, db.get(M.User, p.author_id)): raise HTTPException(404, "Tag not found")      # the tagger or author is leaving or gone
    r.value = {**(r.value or {}), "status": "approved"}; db.commit(); return _json(db, r)


@router.delete("/posts/{pid}/tags/{uid}")
def remove(pid: str, uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    r = db.get(M.KV, (NS, f"{pid[:40]}:{uid[:40]}")); p = db.get(M.Post, pid[:40])
    if not r or (u.id != uid and (not p or p.author_id != u.id)): raise HTTPException(404, "Tag not found")
    if u.id == uid:     # the tagged person declines or takes it off: a "declined" marker stays (never shown), so the author can't tag them on this Drop again
        if (r.value or {}).get("status") == "declined": db.delete(r)     # only they clear their own marker
        else: r.value = {"status": "declined", "at": M.now_ms()}
    elif (r.value or {}).get("status") == "declined": raise HTTPException(404, "Tag not found")
    else: db.delete(r)
    db.commit(); return {"removed": True}      # works with the switch off too: taking yourself off is never blocked


@router.get("/me/tags/pending")
def pending(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    rows = [r for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.endswith(":" + u.id))) if (r.value or {}).get("status") == "pending"]
    from .leaving import Leaving
    lv = Leaving(db, but=u.id); lv.load({str((r.value or {}).get("by") or "") for r in rows})      # one query for the people in hand
    rows = [r for r in rows if str((r.value or {}).get("by") or "") not in lv]
    return {"items": [{"postId": r.key.split(":", 1)[0], **_json(db, r)} for r in rows]}


def drop_post(db: Session, pid: str):
    """A Drop is deleted: its tags and notice markers go with it (the tagged people's "declined" markers too)."""
    for ns in (NS, "phototold"):
        for r in db.scalars(select(M.KV).where(M.KV.ns == ns, M.KV.key.startswith(pid + ":"))): db.delete(r)
