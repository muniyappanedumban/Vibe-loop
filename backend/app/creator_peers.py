"""Creators like me (RAJI platform row M10, 16 Dec). creatorPeers, OFF.

GET /me/similar-creators: my last 30 days next to the middle value of creators with the same main interest and about as many followers. A group of fewer than the admin's number
(never under 20) is not shown at all, the size is rounded down to tens, and no name, list, highest or lowest value is ever given. Adults only.
PUT /me/similar-creators {on}: off = I am not counted from the next count on, and I don't see it. GET/PUT /admin/similar-creators {min}.
KV "peer_group"/"<interest>|<band>" {n, mid, at}: the middle values only, counted again after a day. KV "peer_me"/<uid> {on}: their choice."""
from statistics import median
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_put
from .perms import perm
from .security import audit, current_user

router = APIRouter(tags=["creator-peers"])
SWITCH, GROUP, ME, DAY, LEAST, SCAN = "creatorPeers", "peer_group", "peer_me", 86_400_000, 20, 20_000
BASE["features"].setdefault(SWITCH, False); META[SWITCH] = ("glow", "vibeloop3", "normal", [])
BANDS = ((0, 1_000), (1_000, 10_000), (10_000, 100_000), (100_000, None))


def _need(db: Session, u: M.User):
    from .adult import is_known_adult
    from .realtime import feature
    if feature(db, u, "creatorPeers") is not True: raise HTTPException(404, "Not available")
    if not is_known_adult(u): raise HTTPException(403, "This is for adult accounts")

def _in(db: Session, uid: str) -> bool:
    r = db.get(M.KV, (ME, uid)); return not (r and r.value.get("on") is False)

def least(db: Session) -> int:
    r = db.get(M.KV, (GROUP, "settings")); return max(LEAST, int((r.value if r else {}).get("min") or LEAST))

def _open(since: int): return (M.Post.hidden == False, M.Post.publish_at.is_(None), M.Post.audience == "public", M.Post.at >= since)  # noqa: E712

def _followers(db: Session, ids: list[str]) -> dict:
    return dict(db.execute(select(M.Edge.target, func.count()).where(M.Edge.kind == "follow", M.Edge.target.in_(ids)).group_by(M.Edge.target)).all()) if ids else {}

def _band(n: int) -> int: return next(i for i, (a, b) in enumerate(BANDS) if b is None or n < b)

def _mine(db: Session, u: M.User, since: int) -> tuple[str | None, dict]:
    rows = db.execute(select(func.lower(M.Post.interest), func.count(), func.sum(M.Post.views)).where(M.Post.author_id == u.id, *_open(since)).group_by(func.lower(M.Post.interest))).all()
    if not rows: return None, {"drops": 0, "views": 0}
    n, v = sum(r[1] for r in rows), int(sum(r[2] or 0 for r in rows)); return max(rows, key=lambda r: (r[1], r[0]))[0], {"drops": n, "views": round(v / n)}

def count_group(db: Session, interest: str, band: int) -> dict:
    """The middle values of everyone in this group. Reads the newest SCAN Drops of the interest at most, so a big subject never walks the whole table."""
    from .adult import is_known_adult
    since = M.now_ms() - 30 * DAY
    new = select(M.Post.author_id.label("a"), M.Post.views.label("v")).where(func.lower(M.Post.interest) == interest, *_open(since)).order_by(M.Post.at.desc()).limit(SCAN).subquery()
    rows = {a: (n, int(v or 0)) for a, n, v in db.execute(select(new.c.a, func.count(), func.sum(new.c.v)).group_by(new.c.a))}; f = _followers(db, list(rows))
    ids = [a for a in rows if _band(f.get(a, 0)) == band]; out = {r.key for r in db.scalars(select(M.KV).where(M.KV.ns == ME, M.KV.key.in_(ids))) if r.value.get("on") is False} if ids else set()
    ok = [x.id for x in (db.scalars(select(M.User).where(M.User.id.in_(ids))) if ids else ()) if x.id not in out and not x.suspended and is_known_adult(x)]
    g = {"n": len(ok), "at": M.now_ms(), "mid": {"drops": round(median(rows[a][0] for a in ok)), "views": round(median(rows[a][1] / rows[a][0] for a in ok))} if len(ok) >= LEAST else None}
    kv_put(db, GROUP, f"{interest}|{band}", g); return g

@router.get("/me/similar-creators")
def similar(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u)
    if not _in(db, u.id): return {"on": False}
    interest, me = _mine(db, u, M.now_ms() - 30 * DAY)
    if not interest: return {"on": True, "why": "no_drops", "me": me}
    band = _band(_followers(db, [u.id]).get(u.id, 0)); r = db.get(M.KV, (GROUP, f"{interest}|{band}")); g = r.value if r else None
    if not g or g["at"] < M.now_ms() - DAY: g = count_group(db, interest, band); db.commit()
    base = {"on": True, "me": me, "interest": interest, "followersFrom": BANDS[band][0], "followersTo": BANDS[band][1]}
    if g["n"] < least(db) or not g["mid"]: return {**base, "why": "small_group"}
    return {**base, "group": {"atLeast": g["n"] // 10 * 10, "mid": g["mid"], "at": g["at"]}}

class OnIn(BaseModel): on: bool

@router.put("/me/similar-creators")
def choose(b: OnIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _need(db, u); kv_put(db, ME, u.id, {"on": b.on}); db.commit(); return {"on": b.on}

class MinIn(BaseModel): min: int = Field(ge=LEAST, le=100_000); reason: str = Field(min_length=5, max_length=300)

@router.get("/admin/similar-creators")
def admin_get(a: M.User = Depends(perm("config.read")), db: Session = Depends(get_db)): return {"min": least(db), "lowest": LEAST}

@router.put("/admin/similar-creators")
def admin_put(b: MinIn, a: M.User = Depends(perm("config.write")), db: Session = Depends(get_db)):
    kv_put(db, GROUP, "settings", {"min": b.min}); audit(db, a.handle, "creator_peers.min", f"{b.min}: {b.reason}"[:400]); db.commit(); return {"min": least(db), "lowest": LEAST}
