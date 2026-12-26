"""Choose what happens next (features.loopPaths, OFF; "Branching Loops" of the plan of 25 Nov): under a post the creator puts a few choices, each opens another
post of their own.  KV postpath/<post id> = {by, items: [{words, postId}]}: goes with the post and with the person.

  GET/PUT /posts/{pid}/choices {items}     the creator's own; an empty list takes them away
  POST    /posts/{pid}/choices/pick {postId}      a viewer chose: counted once for each person (features.pathStats, OFF; owner yes 26 Dec, engine 26)
  GET     /posts/{pid}/choices/map         the creator's whole story as a tree, with how many people chose each way; numbers only, never who
A viewer gets them with the post (serial.preload_posts), only the ones they may open themselves now."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import write_limit
from .security import current_user

BASE["features"].setdefault("loopPaths", False); META.setdefault("loopPaths", ("glow", "vibeloop8", "normal", []))
NS = "postpath"; router = APIRouter(tags=["posts"])

class Choice(BaseModel): words: str = Field(min_length=1, max_length=40); postId: str = Field(max_length=40)
class ChoicesIn(BaseModel): items: list[Choice] = Field(max_length=20)

def _mine(db: Session, u: M.User, pid: str) -> M.Post:
    from .realtime import feature
    if not feature(db, u, "loopPaths"): raise HTTPException(404, "Not available")
    p = db.get(M.Post, pid[:40])
    if not p or p.hidden or p.author_id != u.id: raise HTTPException(404, "Post not found")
    return p

def _out(db: Session, pid: str) -> dict:
    from .user_app import limit
    r = db.get(M.KV, (NS, pid)); return {"items": (r.value or {}).get("items") or [] if r else [], "max": limit(db, "limits.loopPathsMax", 3, 1, 10)}

PICK = "postpathpick"      # KV {post}:{person} {to, at}: the way somebody chose the first time
class PickIn(BaseModel): postId: str = Field(max_length=40)

def _picked(db: Session, pids: list[str]) -> dict[str, dict[str, int]]:
    """{post: {the post that was chosen: how many people}}."""
    from sqlalchemy import func
    out: dict = {}; to = M.KV.value["to"].as_string()
    for pid in pids: out[pid] = {k: int(n) for k, n in db.execute(select(to, func.count()).where(M.KV.ns == PICK, M.KV.key.startswith(f"{pid}:", autoescape=True)).group_by(to))}
    return out

@router.post("/posts/{pid}/choices/pick")
def pick(pid: str, b: PickIn, u: M.User = Depends(write_limit("react")), db: Session = Depends(get_db)):
    from .kvutil import insert_once
    from .realtime import feature
    from .routes_feed import viewable_post
    if not feature(db, u, "loopPaths") or not feature(db, u, "pathStats"): raise HTTPException(404, "Not available")
    p = viewable_post(db, pid[:40], u); r = db.get(M.KV, (NS, p.id))
    if not r or b.postId not in {c["postId"] for c in r.value.get("items") or []}: raise HTTPException(404, "Not found")
    if p.author_id != u.id: insert_once(db, M.KV, ns=PICK, key=f"{p.id}:{u.id}", value={"to": b.postId, "at": M.now_ms()}); db.commit()
    return {"ok": True}

@router.get("/posts/{pid}/choices/map")
def story_map(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    p = _mine(db, u, pid)
    if not feature(db, u, "pathStats"): raise HTTPException(404, "Not available")
    seen, rows, level = {p.id}, [{"id": p.id, "words": "", "from": None, "depth": 0}], [p.id]
    for depth in range(1, 9):      # a story that comes back to an earlier post doesn't go round for ever
        kv = {r.key: (r.value or {}).get("items") or [] for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_(level)))}; nxt = []
        for a in level:
            for c in kv.get(a, []):
                rows.append({"id": c["postId"], "words": c["words"], "from": a, "depth": depth, **({"back": True} if c["postId"] in seen else {})})
                if c["postId"] not in seen: seen.add(c["postId"]); nxt.append(c["postId"])
        level = nxt
        if not level or len(rows) > 60: break
    posts = {x.id: x for x in db.scalars(select(M.Post).where(M.Post.id.in_(seen), M.Post.author_id == u.id))}; got = _picked(db, [i for i in seen if any(r["from"] == i for r in rows)])
    return {"items": [{**r, "title": " ".join((posts[r["id"]].text or "").split())[:60] if r["id"] in posts else "", "gone": r["id"] not in posts or posts[r["id"]].hidden, "people": got.get(r["from"], {}).get(r["id"], 0) if r["from"] else None} for r in rows[:60]]}

@router.get("/posts/{pid}/choices")
def read(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _out(db, _mine(db, u, pid).id)

@router.put("/posts/{pid}/choices")
def put(pid: str, b: ChoicesIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    p = _mine(db, u, pid); most = _out(db, p.id)["max"]
    if len(b.items) > most: raise HTTPException(400, f"Up to {most} choices")
    if len({c.postId for c in b.items}) != len(b.items) or any(c.postId == p.id for c in b.items): raise HTTPException(400, "Each choice opens another post, and each post once")
    own = set(db.scalars(select(M.Post.id).where(M.Post.id.in_([c.postId for c in b.items]), M.Post.author_id == u.id, M.Post.hidden == False))) if b.items else set()  # noqa: E712
    if any(c.postId not in own for c in b.items): raise HTTPException(400, "Choose your own posts")
    from .safety_rules import check
    items = [{"words": c.words.strip(), "postId": c.postId} for c in b.items]
    if any(not c["words"] for c in items): raise HTTPException(400, "Write the words of each choice")
    for c in items: check(db, u, "glow", c["words"], [], "post")
    r = db.get(M.KV, (NS, p.id))
    if not items:
        if r: db.delete(r)
    else: db.merge(M.KV(ns=NS, key=p.id, value={"by": u.id, "items": items}))
    db.commit(); return _out(db, p.id)

def choices(db: Session, ids: list[str], me: M.User | None) -> dict[str, list[dict]]:
    """{post id: choices this viewer can open}. One read for a page; nothing more while no post has any."""
    from .realtime import feature
    if not ids or me is None or not feature(db, me, "loopPaths"): return {}
    rows = {k.key: (k.value or {}).get("items") or [] for k in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_(ids)))}
    if not rows: return {}
    from .routes_feed import viewable_posts
    ok = viewable_posts(db, {c["postId"] for v in rows.values() for c in v}, me)
    return {p: w for p, v in rows.items() if (w := [c for c in v if c["postId"] in ok])}
