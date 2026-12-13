"""Item 30 Creator Bridge (features.creatorBridge, OFF): one Drop made by several creators together. The author invites up to
MAX people; each is asked and their name shows on the Drop only after they accept. Anyone can take themselves off at any time,
and the author can take someone off. Blocks and people who are leaving are never shown. Money splits stay with the Store's
existing collab split (ledger); nothing here pays anyone.
  PUT  /posts/{pid}/bridge {handles}   author: the full list (new names are asked, missing ones are taken off)
  GET  /posts/{pid}/bridge             accepted creators (everyone who can see the Drop); the author also sees who is still asked
  GET  /me/bridge-requests             Drops I'm asked onto
  POST /bridge-requests/{pid} {accept} yes / no;  DELETE /posts/{pid}/bridge/me  take myself off
kv "bridge"/<post id> {"by", "people": {uid: {"s": pending|accepted, "at"}}};  kv "bridge_in"/<uid> {post id: at} (my open asks)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user, audit

router = APIRouter(tags=["creator-bridge"])
MAX = 5

def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "creatorBridge"): raise HTTPException(403, "Creator Bridge is switched off")

def _kv(db: Session, ns: str, key: str, lock: bool = False) -> M.KV | None:
    return db.get(M.KV, (ns, key), with_for_update=lock, populate_existing=lock)

def _put(db: Session, ns: str, key: str, value: dict):
    r = _kv(db, ns, key)
    if value:
        if r: r.value = value
        else: db.add(M.KV(ns=ns, key=key, value=value))
    elif r: db.delete(r)

def _inbox(db: Session, uid: str, pid: str, add: bool):
    r = _kv(db, "bridge_in", uid, True); d = dict((r.value if r else None) or {})
    if add: d[pid] = M.now_ms()
    else: d.pop(pid, None)
    _put(db, "bridge_in", uid, d)

def _post(db: Session, pid: str) -> M.Post:
    p = db.get(M.Post, pid[:40])
    if not p or p.hidden: raise HTTPException(404, "Post not found")
    return p

def _people(db: Session, u: M.User, ids: list) -> dict:
    from .leaving import Blocked, hidden_from
    blocked = Blocked(db, u.id).load(set(ids)); out = {}
    for x in db.scalars(select(M.User).where(M.User.id.in_(ids or [""]))):
        if x.id == u.id or (x.id not in blocked and not x.suspended and not hidden_from(u, x) and not (x.settings or {}).get("deletedAt")):
            out[x.id] = {"id": x.id, "handle": x.handle, "name": x.name, "hue": x.hue, "avatar": getattr(x, "avatar", None)}
    return out

class BridgeIn(BaseModel): handles: list[str] = Field(default_factory=list, max_length=MAX)

@router.put("/posts/{pid}/bridge")
def set_bridge(pid: str, b: BridgeIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); p = _post(db, pid)
    if p.author_id != u.id: raise HTTPException(403, "Only the Drop's author can do this")
    if p.audience == "chosen": raise HTTPException(400, "A Drop for chosen people can't have collaborators")
    if p.audience == "quiet": raise HTTPException(400, "An Only-me Drop can't have collaborators")
    from .v2common import blocked_between
    want: dict[str, M.User] = {}
    for h in b.handles:
        t = db.scalar(select(M.User).where(M.User.handle == ("@" + h.strip().lstrip("@")).lower()))
        if not t or t.suspended or blocked_between(db, u.id, t.id): raise HTTPException(404, f"{h} not found")
        if t.id == u.id: raise HTTPException(400, "You're already the author")
        want[t.id] = t
    r = _kv(db, "bridge", p.id, True); v = dict((r.value if r else None) or {"by": u.id, "people": {}}); people = dict(v.get("people") or {})
    from .social_notify import activity
    for uid in [x for x in people if x not in want]: people.pop(uid); _inbox(db, uid, p.id, False)
    for uid, t in want.items():
        if uid not in people:
            people[uid] = {"s": "pending", "at": M.now_ms()}; _inbox(db, uid, p.id, True)
            activity(db, uid, u, "collab", "asked you to be a creator on their Drop", "CollabRequests", {"id": p.id}, p.text or "")
    _put(db, "bridge", p.id, {"by": u.id, "people": people} if people else {})
    audit(db, u.handle, "bridge.set", f"{p.id} {len(people)}"); db.commit()
    return get_bridge(p.id, u, db)

@router.get("/posts/{pid}/bridge")
def get_bridge(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); p = _post(db, pid)
    from .routes_feed import can_see
    if p.author_id != u.id and not can_see(db, p, u): raise HTTPException(404, "Post not found")
    people = ((_kv(db, "bridge", p.id) or M.KV(value={})).value or {}).get("people") or {}
    shown = _people(db, u, list(people))
    mine = p.author_id == u.id
    return {"creators": [shown[i] for i, x in people.items() if x.get("s") == "accepted" and i in shown],
            **({"asked": [shown[i] for i, x in people.items() if x.get("s") == "pending" and i in shown], "max": MAX} if mine else {})}

@router.get("/me/bridge-requests")
def my_requests(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    # open while the switch is off: a person must always be able to see and say no to what would name them
    asks = ((_kv(db, "bridge_in", u.id) or M.KV(value={})).value or {})
    out = []
    for pid, at in sorted(asks.items(), key=lambda x: -x[1])[:100]:
        p = db.get(M.Post, pid)
        if not p or p.hidden: continue
        a = _people(db, u, [p.author_id]).get(p.author_id)
        if a: out.append({"postId": p.id, "text": __import__("app.serial", fromlist=["post_label"]).post_label(p, 200), "at": at, "from": a})
    return out

class DecideIn(BaseModel): accept: bool

def _me_off(db: Session, p: M.Post, u: M.User, status: str | None):
    r = _kv(db, "bridge", p.id, True); v = dict((r.value if r else None) or {}); people = dict(v.get("people") or {})
    if u.id not in people: raise HTTPException(404, "Request not found")
    if status: people[u.id] = {"s": status, "at": M.now_ms()}
    else: people.pop(u.id)
    _put(db, "bridge", p.id, {**v, "people": people} if people else {}); _inbox(db, u.id, p.id, False)

@router.post("/bridge-requests/{pid}")
def decide(pid: str, b: DecideIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if b.accept: _on(db, u)       # saying no always works
    p = _post(db, pid)
    _me_off(db, p, u, "accepted" if b.accept else None)
    audit(db, u.handle, "bridge.decide", f"{p.id} {'yes' if b.accept else 'no'}"); db.commit(); return {"status": "accepted" if b.accept else "declined"}

@router.delete("/posts/{pid}/bridge/me")
def leave(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.get(M.Post, pid[:40])
    if not p: raise HTTPException(404, "Post not found")
    _me_off(db, p, u, None); audit(db, u.handle, "bridge.leave", p.id); db.commit(); return {"ok": True}
