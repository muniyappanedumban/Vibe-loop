"""L744 Private Share Link (features.privateShareLinks, OFF): the author of a post shares it by a link with limits.
  POST   /posts/{pid}/private-links {hours 1..168, maxViews? 1..1000}  -> {token, until, maxViews}   (author only, up to 20 live links a post)
  GET    /posts/{pid}/private-links                                    -> the author's live links (no tokens, only their ends)
  DELETE /posts/{pid}/private-links/{end}                              take one back (end = the last 6 characters of the token)
  GET    /private-links/{token}                                        a signed-in person opens it -> the post
Opening needs: a live link (not taken back, before `until`, under maxViews), a post that is still up and an author who isn't suspended,
no block either way, and adult.may_meet (an under-18 and an adult who aren't friends: no). Every refusal is the same 404.
Tokens are kept only as a SHA-256 (KV ns "plink", key "<post id>:<hash>", index "post:<post id>"), so the database never holds a working
link. Each opening is counted. Erased with the post (erase_extra BY_POST) and with the person (BY_OWNER by); in the person's download (export_kv).
The post's other rules hold through routes_feed.can_see(skip_audience=True): scheduled, author leaving or being deleted, staff removal."""
import hashlib, secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .ratelimit import write_limit
from .security import current_user

BASE["features"].setdefault("privateShareLinks", False); META["privateShareLinks"] = ("glow", "vibeloop9", "privacy", [])
router = APIRouter()
NS, MOST = "plink", 20
GONE = HTTPException(404, "This link doesn't work")


def _h(token: str) -> str: return hashlib.sha256(token.encode()).hexdigest()


def _on(db, u):
    from .realtime import feature
    if not feature(db, u, "privateShareLinks"): raise HTTPException(404, "Not available")


def _mine(db, u, pid) -> M.Post:
    p = db.get(M.Post, pid[:40])
    if not p or p.hidden or p.author_id != u.id: raise HTTPException(404, "Post not found")
    return p


class LinkIn(BaseModel): hours: int = Field(ge=1, le=168); maxViews: int | None = Field(default=None, ge=1, le=1000)


@router.post("/posts/{pid}/private-links")
def make(pid: str, b: LinkIn, u: M.User = Depends(write_limit("private_link")), db: Session = Depends(get_db)):
    _on(db, u); p = _mine(db, u, pid); now = M.now_ms()
    if p.audience == "chosen": raise HTTPException(409, "This Drop is for chosen people only. Add people to its list instead")
    idx = kv_lock(db, NS, "post:" + p.id, [])
    live = [x for x in (idx.value or []) if x["until"] > now and (r := db.get(M.KV, (NS, f"{p.id}:{x['h']}"))) and not (r.value or {}).get("off")]
    if len(live) >= MOST: raise HTTPException(409, f"Up to {MOST} live links a post")
    token = secrets.token_urlsafe(24); h = _h(token); until = now + b.hours * 3_600_000
    db.add(M.KV(ns=NS, key=f"{p.id}:{h}", value={"pid": p.id, "by": u.id, "until": until, "max": b.maxViews, "n": 0}))
    idx.value = [*live, {"h": h, "end": token[-6:], "until": until, "max": b.maxViews}]; db.commit()
    return {"token": token, "until": until, "maxViews": b.maxViews}


@router.get("/posts/{pid}/private-links")
def mine(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); p = _mine(db, u, pid); now = M.now_ms(); out = []
    for x in ((db.get(M.KV, (NS, "post:" + p.id)) or M.KV(value=[])).value or []):
        r = db.get(M.KV, (NS, f"{p.id}:{x['h']}")); v = (r.value if r else None) or {}
        if x["until"] > now and not v.get("off"): out.append({"end": x["end"], "until": x["until"], "maxViews": x["max"], "views": v.get("n", 0)})
    return {"links": out}


@router.delete("/posts/{pid}/private-links/{end}")
def take_back(pid: str, end: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); p = _mine(db, u, pid)
    for x in ((db.get(M.KV, (NS, "post:" + p.id)) or M.KV(value=[])).value or []):
        if x["end"] == end[:6] and (r := kv_lock(db, NS, f"{p.id}:{x['h']}", {})).value: r.value = {**r.value, "off": True}
    db.commit(); return {"ok": True}


@router.get("/private-links/{token}")
def open_link(token: str, u: M.User = Depends(write_limit("private_link")), db: Session = Depends(get_db)):
    from .adult import may_meet
    from .serial import post_json
    from .v2common import blocked_between
    _on(db, u)
    if not 10 <= len(token) <= 64: raise GONE
    key = db.scalar(select(M.KV.key).where(M.KV.ns == NS, M.KV.key.like(f"%:{_h(token)}")))
    r = db.get(M.KV, (NS, key), with_for_update=True) if key else None; v = (r.value if r else None) or {}
    if not v or v.get("off") or v["until"] <= M.now_ms() or (v.get("max") and v.get("n", 0) >= v["max"]): raise GONE
    from .leaving import Blocked
    from .routes_feed import can_see
    p = db.get(M.Post, v["pid"]); a = db.get(M.User, v["by"])
    if not p or p.hidden or not a or a.suspended or p.author_id != a.id: raise GONE
    if u.id != a.id and (not can_see(db, p, u, skip_audience=True) or a.id in Blocked(db, u.id) or blocked_between(db, u.id, a.id) or not may_meet(db, u, a)): raise GONE
    if u.id != a.id: r.value = {**v, "n": v.get("n", 0) + 1}
    db.commit(); return {"post": post_json(db, p, u), "until": v["until"]}
