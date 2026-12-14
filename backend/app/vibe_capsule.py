"""R167-08 VibeCapsule, the Glow part (tab vibeloop7). Split with tab vibeloop2: a capsule sent into a chat at a date IS chat_due's planned
messages (theirs, unchanged). Here only: a capsule to oneself and a capsule on one's own Drop. Both ARE Time Capsules (routes_addons: same
model, limits, upload check and features addons.glow.capsules); this module only keeps which Drop a capsule opens on:
KV capsule_drop "<post>:<capsule>:<owner>" {} (by Drop) and capsule_drop_of "<owner>:<capsule>" {post} (by owner); both erased with the
person and in their download (the capsule row goes with them by the database).
A Drop capsule shows its title and date while sealed and its text after, to whoever may see the Drop (feed.viewable_post) and may meet its
author (adult.may_meet). Media on a Drop capsule is refused: a private upload must not open to an audience. Place-based opening: not built (owner).
features.vibeCapsule (admin, strict OFF, targeting) and the person's own off (feature_center.may) on every call."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .routes_addons import CapsuleIn, capsule_create, capsule_json
from .security import current_user

router = APIRouter(tags=["vibeCapsule"])
KEY, NS, OF = "vibeCapsule", "capsule_drop", "capsule_drop_of"


def _gate(db: Session, u: M.User) -> None:
    from .feature_center import may
    if not may(db, u, KEY): raise HTTPException(404, "Not available")


class VibeCapsuleIn(CapsuleIn):
    postId: str | None = Field(default=None, max_length=40)


@router.get("/vibe-capsules")
def mine(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    on = {r.key.split(":")[1]: (r.value or {}).get("post") for r in db.scalars(select(M.KV).where(M.KV.ns == OF, M.KV.key.startswith(f"{u.id}:", autoescape=True)))}
    rows = db.scalars(select(M.Capsule).where(M.Capsule.owner_id == u.id).order_by(M.Capsule.unlock_at)).all()
    return {"items": [{**capsule_json(db, c, u), "postId": on.get(c.id)} for c in rows]}


@router.post("/vibe-capsules")
def make(b: VibeCapsuleIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    if b.postId:
        p = db.get(M.Post, b.postId)
        if p is None or p.author_id != u.id or p.hidden: raise HTTPException(404, "Drop not found")
        if b.mediaUrl: raise HTTPException(400, "A capsule on a Drop is words only")
    out = capsule_create(CapsuleIn(**b.model_dump(exclude={"postId"}, exclude_none=True) | {"audience": "me"}), u, db)
    if b.postId: db.add(M.KV(ns=NS, key=f"{b.postId}:{out['id']}:{u.id}", value={})); db.add(M.KV(ns=OF, key=f"{u.id}:{out['id']}", value={"post": b.postId})); db.commit()
    return {**out, "postId": b.postId}


@router.get("/posts/{pid}/vibe-capsules")
def on_drop(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    from .adult import may_meet
    from .routes_feed import viewable_post
    p = viewable_post(db, pid, u)
    if p.author_id != u.id and not may_meet(db, u, db.get(M.User, p.author_id)): raise HTTPException(404, "Post not found")
    ids = [k.split(":")[1] for k in db.scalars(select(M.KV.key).where(M.KV.ns == NS, M.KV.key.startswith(f"{p.id}:", autoescape=True), M.KV.key.endswith(f":{p.author_id}", autoescape=True)))]
    now = M.now_ms(); out = []
    for c in db.scalars(select(M.Capsule).where(M.Capsule.id.in_(ids or [""]), M.Capsule.owner_id == p.author_id).order_by(M.Capsule.unlock_at)):
        out.append({"id": c.id, "title": c.title, "unlockAt": c.unlock_at, "sealed": c.unlock_at > now, "text": None if c.unlock_at > now else c.text})
    return {"items": out}
