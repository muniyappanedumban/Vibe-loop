"""ADMIN-6 regional trends (no new tables). Computed from unique daily views (post_views) by the viewer's state
(User.state) and country (profile.country), over a window of 1–168 hours. Only public, visible, published posts count.
  GET /trends/regional?state=&hours=        signed-in users: top hashtags + sounds for a state (defaults to your own),
                                            with admin pins first and blocked tags removed
  GET /admin/trends/regional?state=&country=&hours=   analytics perm: tags, sounds, top posts, viewer counts
  GET/PUT /admin/trends/curation            content perm, audited: {pinned: [{tag, states?: [code], until?: ms}], blocked: [tag]}
k-anonymity: an item is listed only when at least MIN_VIEWERS distinct people in that region viewed it."""
import datetime as dt
import re
from collections import Counter, defaultdict
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from .india_states import codes, hit
from . import models as M
from .models_signals import PostView
from .security import audit, current_user
from .perms import perm

router = APIRouter()
ANA = perm("analytics"); CONTENT = perm("content")
MIN_VIEWERS = 3
TAG = re.compile(r"^[\wऀ-෿]{1,40}$")


def norm(t: str) -> str: return t.strip().lstrip("#").lower()[:40]

def curation(db: Session) -> dict:
    r = db.get(M.KV, ("trends", "curation")); v = (r.value if r else None) or {}
    return {"pinned": v.get("pinned") or [], "blocked": v.get("blocked") or []}

def compute(db: Session, hours: int, state: str | None, country: str | None, limit: int = 20) -> dict:
    now = M.now_ms(); since = now - hours * 3_600_000
    # PostView.day is a UTC day here, and an India day once F-DAY (vibeloop5 be5ef8c9) lands: ask for both, last_at does the exact cut
    ist = dt.timezone(dt.timedelta(hours=5, minutes=30))
    days = {dt.datetime.fromtimestamp((since + i * 86_400_000) / 1000, tz).strftime("%Y-%m-%d") for i in range(hours // 24 + 2) for tz in (dt.timezone.utc, ist)}
    q = (select(PostView.post_id, PostView.viewer_id, M.User.state, M.User.profile)
         .join(M.User, M.User.id == PostView.viewer_id).where(PostView.day.in_(days), PostView.last_at >= since))
    if state: q = q.where(M.User.state.in_(codes(state)))
    viewers = defaultdict(set)
    for pid, vid, st, prof in db.execute(q).all():
        if country and ((prof or {}).get("country") or "").upper() != country.upper(): continue
        viewers[pid].add(vid)
    if not viewers: return {"viewers": 0, "tags": [], "sounds": [], "posts": []}
    from .private_account import private_rows
    from .leaving import Leaving
    cand = list(db.scalars(select(M.Post).where(M.Post.id.in_(list(viewers)), M.Post.hidden == False, M.Post.publish_at.is_(None), M.Post.audience == "public")))  # noqa: E712
    authors = {p.author_id for p in cand}       # what a private or leaving person tags or plays is not for everybody: asked about these authors only
    priv = set(db.scalars(select(M.User.id).where(M.User.id.in_(authors or {""}), private_rows()))) | Leaving(db).among(authors)
    posts = {p.id: p for p in cand if p.author_id not in priv}
    tag_v, sound_v = defaultdict(set), defaultdict(set)
    for pid, vs in viewers.items():
        p = posts.get(pid)
        if not p: continue
        for t in {norm(x) for x in (p.tags or []) if isinstance(x, str) and not x.strip().startswith("@")}:
            if t: tag_v[t] |= vs
        if p.sound: sound_v[p.sound] |= vs
    top = lambda d: [{"key": k, "viewers": len(v)} for k, v in sorted(d.items(), key=lambda kv: (-len(kv[1]), kv[0])) if len(v) >= MIN_VIEWERS][:limit]  # noqa: E731
    pv = [{"postId": pid, "viewers": len(vs), "authorId": posts[pid].author_id} for pid, vs in viewers.items() if pid in posts and len(vs) >= MIN_VIEWERS]
    pv.sort(key=lambda x: (-x["viewers"], x["postId"]))
    return {"viewers": len(set().union(*viewers.values())), "tags": top(tag_v), "sounds": top(sound_v), "posts": pv[:limit]}

def curated(db: Session, tags: list[dict], state: str | None) -> list[dict]:
    c = curation(db); now = M.now_ms(); blocked = {norm(x) for x in c["blocked"]}
    pins = [{"key": norm(p["tag"]), "viewers": None, "pinned": True} for p in c["pinned"]
            if (not p.get("until") or p["until"] > now) and (not p.get("states") or hit(state, p["states"]))]
    seen = {p["key"] for p in pins}
    return [p for p in pins if p["key"] not in blocked] + [t for t in tags if t["key"] not in blocked and t["key"] not in seen]

@router.get("/trends/regional")
def public_trends(state: str | None = Query(None, pattern=r"^[A-Za-z]{2,4}$"), hours: int = Query(24, ge=1, le=168),
                  u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import section_on; section_on(db, u, "discover")      # search stays: it is its own route
    st = (state or u.state or "").upper() or None
    r = compute(db, hours, st, None, 20)
    out = {"state": st, "hours": hours, "tags": curated(db, r["tags"], st)[:20], "sounds": r["sounds"][:10]}
    if not st: out["note"] = "Set your state in your profile for local trends"
    return out

@router.get("/admin/trends/regional")
def admin_trends(state: str | None = Query(None, pattern=r"^[A-Za-z]{2,4}$"), country: str | None = Query(None, pattern=r"^[A-Za-z]{2}$"),
                 hours: int = Query(24, ge=1, le=168), a: M.User = Depends(ANA), db: Session = Depends(get_db)):
    r = compute(db, hours, state, country, 50)
    return {"state": state, "country": country, "hours": hours, **r, "curated": curated(db, r["tags"], state)[:50], "minViewers": MIN_VIEWERS}

class Pin(BaseModel):
    tag: str = Field(min_length=1, max_length=41); states: list[__import__('app.india_types', fromlist=['INState']).INState] | None = Field(default=None, max_length=40); until: int | None = Field(default=None, ge=0)
class CurationIn(BaseModel):
    pinned: list[Pin] = Field(default_factory=list, max_length=20); blocked: list[str] = Field(default_factory=list, max_length=500)

@router.get("/admin/trends/curation")
def get_curation(a: M.User = Depends(CONTENT), db: Session = Depends(get_db)): return curation(db)

@router.put("/admin/trends/curation")
def put_curation(b: CurationIn, a: M.User = Depends(CONTENT), db: Session = Depends(get_db)):
    for t in [p.tag for p in b.pinned] + b.blocked:
        if not TAG.match(norm(t)): raise HTTPException(400, f"Bad hashtag: {t!r}")
    for p in b.pinned:
        if p.states and any(not re.match(r"^[A-Z]{2,4}$", s) for s in p.states): raise HTTPException(400, "states are codes like TN")
    v = {"pinned": [{"tag": norm(p.tag), **({"states": p.states} if p.states else {}), **({"until": p.until} if p.until else {})} for p in b.pinned],
         "blocked": sorted({norm(t) for t in b.blocked})}
    db.merge(M.KV(ns="trends", key="curation", value=v))
    audit(db, a.handle, "trends.curation", f"pinned {[p['tag'] for p in v['pinned']]} blocked {len(v['blocked'])}"[:300]); db.commit()
    return v
