"""Glow gaps batch 2 (tab vibeloop7): profile and text Drops. Each switch OFF.

  features.longThoughts   L1146 Long Thought: a thought Drop up to LONG characters (others stay at the caption limit). main.py create_post asks long_ok().
  features.thoughtChains  L1138 Thought Chain: the author links one of their thoughts after another (canvas.chainOf; no new storage: the canvas
                          goes with the Drop and is emptied at erasure, erase_extra.POST_EMPTY).
      PUT /posts/{pid}/chain {after: pid|null}     GET /posts/{pid}/chain   the chain, oldest first, only what the viewer may see
  features.profilePreview L1281 Profile Preview + L1081 Preview Grid
      GET /me/preview        my profile grid exactly as a signed-in stranger gets it (same route, a stranger as viewer)
      GET /me/grid-preview   my grid with what is scheduled placed where it will go (only for me)
  features.profileLayout  L67 profile layout: grid | list | featured (pinned Drops first). KV "profile_layout" key <uid>, erased with the
                          person (erase_extra BY_PERSON) and in their download (export_kv GIVEN).
      GET /users/{uid}/layout     PUT /me/profile-layout {layout}
  features.hideMetrics    L1676 hide views, shares or the comment count of one's Drops from everybody else (privacy.hideViews / hideShares /
                          hideCommentCount in /social-prefs; serial.metrics_hidden). Likes stay with F14 hideLikes."""
from typing import Literal
from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user
from .config_resolver import BASE
from .feature_registry import META
from .glow_limits import lim

router = APIRouter(tags=["glow-profile"])
SWITCHES = ("longThoughts", "thoughtChains", "profilePreview", "profileLayout", "hideMetrics")
for _k in SWITCHES:
    BASE["features"].setdefault(_k, False); META[_k] = ("glow", "vibeloop7", "normal", [])
LONG = 10_000

LAYOUT = "profile_layout"

def _feature(db: Session, u: M.User, k: str) -> bool:
    from .realtime import feature
    return feature(db, u, k) is True

def _on(db: Session, u: M.User, k: str):
    if not _feature(db, u, k): raise HTTPException(404, "Not found")

def long_ok(db: Session, u: M.User, kind: str, text: str, short: int = 2200) -> None:
    """Text over the normal caption length is only for a thought, and only while longThoughts is on."""
    if len(text or "") <= short: return
    if kind != "thought" or not _feature(db, u, "longThoughts"): raise HTTPException(422, f"A caption is at most {short} characters")
    if len(text) > LONG: raise HTTPException(422, f"A long thought is at most {LONG} characters")

# ---------- Thought Chain ----------
def _chain_of(p: M.Post) -> str | None: return (p.canvas or {}).get("chainOf") if isinstance(p.canvas, dict) else None

class ChainIn(BaseModel): after: str | None = Field(default=None, max_length=40)

@router.put("/posts/{pid}/chain")
def set_chain(pid: str, b: ChainIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "thoughtChains")
    p = db.get(M.Post, pid[:40])
    if not p or p.author_id != u.id or p.hidden: raise HTTPException(404, "Post not found")
    if p.kind != "thought": raise HTTPException(400, "Only thoughts can be chained")
    if b.after:
        a = db.get(M.Post, b.after)
        if not a or a.author_id != u.id or a.hidden or a.kind != "thought": raise HTTPException(400, "Chain it after one of your own thoughts")
        seen, x = {p.id}, a
        for _ in range(lim(db, u, "glowChainMax")):
            if x.id in seen: raise HTTPException(400, "That would make a circle")
            seen.add(x.id); nxt = _chain_of(x)
            if not nxt: break
            x = db.get(M.Post, nxt)
            if not x: break
        else: raise HTTPException(400, f"A chain has at most {lim(db, u, "glowChainMax")} thoughts")
    c = dict(p.canvas or {}) if isinstance(p.canvas, dict) else {}
    if b.after: c["chainOf"] = b.after
    else: c.pop("chainOf", None)
    p.canvas = c or None; db.commit()
    return {"id": p.id, "after": b.after}

@router.get("/posts/{pid}/chain")
def get_chain(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_feed import viewable_post, viewable_posts
    from .serial import posts_json
    _on(db, u, "thoughtChains"); p = viewable_post(db, pid[:40], u)
    root, seen = p, {p.id}
    for _ in range(lim(db, u, "glowChainMax")):                     # up to the first thought
        up = _chain_of(root); x = db.get(M.Post, up) if up else None
        if not x or x.id in seen or x.author_id != p.author_id: break
        root = x; seen.add(x.id)
    mine = [x for x in db.scalars(select(M.Post).where(M.Post.author_id == p.author_id, M.Post.kind == "thought", M.Post.hidden == False).order_by(M.Post.at).limit(2000))]  # noqa: E712
    after = {}
    for x in mine:
        if (c := _chain_of(x)): after.setdefault(c, []).append(x)
    out, cur = [root], root
    while len(out) < lim(db, u, "glowChainMax") and after.get(cur.id):
        cur = after[cur.id][0]
        if cur.id in {o.id for o in out}: break
        out.append(cur)
    ok = viewable_posts(db, [o.id for o in out], u)
    return {"items": posts_json(db, [o for o in out if o.id in ok], u)}

# ---------- Profile Preview / Preview Grid ----------
def stranger() -> M.User:
    """A signed-in person who follows nobody, is followed by nobody and is in nobody's circle. Never saved."""
    return M.User(id="usr__preview__", email="", name="", handle="@preview", state="", profile={}, settings={}, social={}, suspended=False, verified=False)

@router.get("/me/preview")
def preview(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "profilePreview")
    from .routes_feed import user_posts
    with db.no_autoflush:
        r = user_posts(u.id, 0, stranger(), db)
    return {"as": "stranger", **(r if isinstance(r, dict) else {"items": r})}

@router.get("/me/grid-preview")
def grid_preview(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "profilePreview")
    rows = list(db.scalars(select(M.Post).where(M.Post.author_id == u.id, M.Post.hidden == False).order_by(M.Post.at.desc()).limit(60)))  # noqa: E712
    key = lambda p: (p.pinned_at is not None, p.publish_at or p.at)   # noqa: E731  pinned first, then where each will stand once published
    return {"items": [{"id": p.id, "kind": p.kind, "mediaUrl": p.media_url, "hue": p.hue, "text": (p.text or "")[:80], "audience": p.audience,
                       "scheduled": p.publish_at is not None, "publishAt": p.publish_at, "pinned": p.pinned_at is not None} for p in sorted(rows, key=key, reverse=True)][:30]}

# ---------- Profile layout ----------
class LayoutIn(BaseModel): layout: Literal["grid", "list", "featured"]

@router.get("/users/{uid}/layout")
def get_layout(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _feature(db, u, "profileLayout"): return {"layout": "grid"}
    r = db.get(M.KV, (LAYOUT, u.id if uid == "me" else uid[:40]))
    v = (r.value or {}).get("layout") if r and isinstance(r.value, dict) else None
    return {"layout": v if v in ("grid", "list", "featured") else "grid"}

@router.put("/me/profile-layout")
def put_layout(b: LayoutIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "profileLayout")
    db.merge(M.KV(ns=LAYOUT, key=u.id, value={"layout": b.layout})); db.commit(); return {"layout": b.layout}
