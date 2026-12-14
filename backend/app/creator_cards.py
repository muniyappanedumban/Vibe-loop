"""L1538 (vibeloop6, OFF): two read-only creator cards built only from what the app already stores; no scores, nothing invented.
  GET /people/{handle}/collab-map   features.collabMap: the creators this person has made Drops with (Creator Bridge, accepted
                                    only), most Drops together first; only Drops the viewer may see; blocked/away people left out.
  GET /people/{handle}/trust-card   features.creatorTrustCard: verified badge, the month they joined, public Drops, accepted collabs.
Community Spark (the third name in L1538) has no description from the owner yet, so it is not built."""
from collections import Counter
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .security import current_user

router = APIRouter(tags=["creator-cards"])

def _on(db: Session, u: M.User, key: str):
    from .realtime import feature
    if not feature(db, u, key): raise HTTPException(403, "This is switched off")

def _person(db: Session, u: M.User, handle: str) -> M.User:
    from .creator_bridge import _people
    t = db.scalar(select(M.User).where(M.User.handle == ("@" + handle.strip().lstrip("@")).lower()))
    if not t or t.id not in _people(db, u, [t.id]): raise HTTPException(404, "Not found")
    return t

def _together(db: Session, u: M.User, t: M.User) -> Counter:
    """Accepted Creator Bridge Drops that t made or joined, counted per other creator, only Drops u may see."""
    from .glow_visible import Viewer
    v = Viewer(db, u); n: Counter = Counter()
    rows = db.scalars(select(M.KV).where(M.KV.ns == "bridge")).all()
    pids = [r.key for r in rows]; posts = {p.id: p for p in db.scalars(select(M.Post).where(M.Post.id.in_(pids or [""])))}
    for r in rows:
        val = r.value or {}; acc = [x for x, s in (val.get("people") or {}).items() if (s or {}).get("s") == "accepted"]
        crew = set(acc) | {val.get("by")}
        if t.id not in crew or not acc or not v.post(posts.get(r.key)): continue
        for x in crew - {t.id}: n[x] += 1
    return n

@router.get("/people/{handle}/collab-map")
def collab_map(handle: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "collabMap"); t = _person(db, u, handle)
    from .creator_bridge import _people
    n = _together(db, u, t); ppl = _people(db, u, list(n))
    return {"items": [{**ppl[x], "drops": c} for x, c in n.most_common(50) if x in ppl]}

@router.get("/people/{handle}/trust-card")
def trust_card(handle: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u, "creatorTrustCard"); t = _person(db, u, handle)
    drops = db.scalar(select(func.count()).select_from(M.Post).where(M.Post.author_id == t.id, M.Post.hidden.is_not(True), M.Post.audience == "public")) or 0
    import time
    return {"verified": bool(t.verified), "joined": time.strftime("%Y-%m", time.gmtime((t.created_at or 0) / 1000)),
            "publicDrops": int(drops), "collabs": sum(_together(db, u, t).values())}
