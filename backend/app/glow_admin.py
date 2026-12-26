"""Glow gaps batch 4 (tab vibeloop7): staff tools. Each switch OFF.

  features.rankingSimulator  L1543 POST /admin/ranking/simulate {weights, users?}: the For You top of a sample of people under today's ranking and
                             under the proposed weights, side by side as counts (how many of the top stay, how many authors). Nothing is saved and
                             nobody is named. perm config.
  features.creatorCosts      L1559 GET /admin/costs/creators?month=: what each creator uses (stored bytes, files, Drops, video Drops) and their share
                             of all stored bytes. Usage only: no rupees are guessed (costs.py holds the bills). perm finance.read.
  features.productExperiments L1754 product experiments: staff draft, start and stop one; a person's variant is a hash of (key, person), so nothing
                             is stored per person (nothing to erase or export). KV "experiments" key = experiment key.
      GET/PUT /admin/experiments    DELETE /admin/experiments/{key}    GET /me/experiments  {key: variant} for running ones."""
import hashlib
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .perms import perm
from .security import current_user, audit
from .config_resolver import BASE
from .feature_registry import META

router = APIRouter(tags=["glow-admin"])
SWITCHES = ("rankingSimulator", "creatorCosts", "productExperiments")
for _k in SWITCHES:
    BASE["features"].setdefault(_k, False); META[_k] = ("admin", "vibeloop7", "normal", [])
EXP = "experiments"
TOP = 20

def _on(db: Session, u: M.User | None, k: str):
    from .realtime import feature
    if feature(db, u, k) is not True: raise HTTPException(404, "Not found")

# ---------- Ranking simulator ----------
class SimIn(BaseModel):
    weights: dict[str, float] = Field(max_length=40); users: int = Field(default=20, ge=1, le=50)

def top_for(db: Session, u: M.User, cfg: dict) -> list[str]:
    """The first TOP of For You for this person under cfg: the same signals and caps as /feed/v2, without boosts, learned weights or logging."""
    from . import ranking as RK
    from .routes_ranking import _base, _visible
    ctx = RK.user_context(db, u, cfg); t0 = M.now_ms()
    cands = db.scalars(_base(db, u).where(M.Post.at > t0 - cfg["windowDays"] * 86_400_000).order_by(M.Post.at.desc(), M.Post.id).limit(int(cfg["candidateLimit"]))).all()
    cands = _visible(db, u, cands, ctx); ids = [p.id for p in cands]
    eng = RK.engagement_counts(db, ids, cfg, cands); comp = RK.completion_rates(db, ids)
    cands = [p for p in cands if p.author_id == u.id or eng[p.id]["reports"] < cfg["safetyReportThreshold"]]
    RK.attach_states(db, cands, ctx)
    scored = sorted(((RK.score(RK.features(p, ctx, eng, comp, t0, cfg), cfg, ctx), p) for p in cands), key=lambda x: (-x[0], -x[1].at, x[1].id))
    return [p.id for p in RK.diversify(RK.with_discovery([p for _, p in scored], ctx, cfg), cfg)][:TOP]

@router.post("/admin/ranking/simulate")
def simulate(b: SimIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    _on(db, a, "rankingSimulator")
    from . import ranking as RK
    try: patch = RK.validate({"weights": b.weights})
    except ValueError as e: raise HTTPException(422, str(e))
    now = RK.get_config(db); new = {**now, "weights": {**now["weights"], **patch["weights"]}}
    since = M.now_ms() - 7 * 86_400_000
    people = list(db.scalars(select(M.User).where(M.User.suspended == False, M.User.last_seen_at >= since).order_by(M.User.id).limit(b.users)))  # noqa: E712
    kept, moved, authors_now, authors_new = [], 0, set(), set()
    for u in people:
        x, y = top_for(db, u, now), top_for(db, u, new)
        if not x and not y: continue
        kept.append(len(set(x) & set(y)) / max(1, len(x))); moved += sum(1 for i, p in enumerate(y) if i >= len(x) or x[i] != p)
        by = dict(db.execute(select(M.Post.id, M.Post.author_id).where(M.Post.id.in_(set(x) | set(y)))).all())
        authors_now |= {by[i] for i in x if i in by}; authors_new |= {by[i] for i in y if i in by}
    audit(db, a.handle, "ranking.simulate", ",".join(f"{k}={v}" for k, v in patch["weights"].items())[:300]); db.commit()
    return {"people": len(kept), "top": TOP, "keptShare": round(sum(kept) / len(kept), 3) if kept else None, "placesChanged": moved,
            "authorsNow": len(authors_now), "authorsAfter": len(authors_new), "weights": new["weights"], "saved": False}

# ---------- Cost and usage per creator ----------
@router.get("/admin/costs/creators")
def creator_costs(month: str = Query(..., pattern=r"^20\d\d-(0[1-9]|1[0-2])$"), limit: int = Query(50, ge=1, le=200), a: M.User = Depends(perm("finance.read")), db: Session = Depends(get_db)):
    _on(db, a, "creatorCosts")
    import datetime as dt
    ist = dt.timezone(dt.timedelta(hours=5, minutes=30)); y, m = map(int, month.split("-"))
    start = int(dt.datetime(y, m, 1, tzinfo=ist).timestamp() * 1000); end = int(dt.datetime(y + (m == 12), m % 12 + 1, 1, tzinfo=ist).timestamp() * 1000)
    F = M.MediaFile; total = db.scalar(select(func.coalesce(func.sum(F.size), 0))) or 0
    rows = db.execute(select(F.owner_id, func.sum(F.size), func.count()).group_by(F.owner_id).order_by(func.sum(F.size).desc(), F.owner_id).limit(limit)).all()
    ids = [r[0] for r in rows]
    P = M.Post; inm = (P.at >= start, P.at < end, P.author_id.in_(ids))
    drops = dict(db.execute(select(P.author_id, func.count()).where(*inm).group_by(P.author_id)).all()) if ids else {}
    videos = dict(db.execute(select(P.author_id, func.count()).where(*inm, (P.kind == "motion") | (P.media_kind == "video")).group_by(P.author_id)).all()) if ids else {}
    added = dict(db.execute(select(F.owner_id, func.coalesce(func.sum(F.size), 0)).where(F.owner_id.in_(ids), F.at >= start, F.at < end).group_by(F.owner_id)).all()) if ids else {}
    who = {u.id: u.handle for u in db.scalars(select(M.User).where(M.User.id.in_(ids)))} if ids else {}
    audit(db, a.handle, "costs.creators", month); db.commit()
    return {"month": month, "storedBytes": int(total), "note": "Usage only. Bills are on the Costs page; no rupee amount is guessed per creator.",
            "items": [{"userId": i, "handle": who.get(i), "storedBytes": int(s), "share": round(int(s) / total, 4) if total else 0, "files": n,
                       "addedBytes": int(added.get(i, 0)), "drops": drops.get(i, 0), "videoDrops": videos.get(i, 0)} for i, s, n in rows]}

# ---------- Product experiments ----------
class ExpIn(BaseModel):
    key: str = Field(pattern=r"^[a-z0-9_-]{2,40}$"); name: str = Field(min_length=2, max_length=80); variants: list[str] = Field(min_length=2, max_length=5)
    percent: int = Field(default=10, ge=1, le=100); status: Literal["draft", "running", "stopped"] = "draft"; note: str = Field(default="", max_length=500)

def variant(key: str, uid: str, variants: list[str], percent: int) -> str | None:
    """Stable: the same person always gets the same answer for one experiment; percent of people take part."""
    h = int(hashlib.sha256(f"{key}:{uid}".encode()).hexdigest()[:8], 16)
    if h % 100 >= percent: return None
    return variants[(h // 100) % len(variants)]

@router.get("/admin/experiments")
def list_exps(a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    _on(db, a, "productExperiments"); return {"items": [{"key": r.key, **r.value} for r in db.scalars(select(M.KV).where(M.KV.ns == EXP).order_by(M.KV.key))]}

@router.put("/admin/experiments")
def put_exp(b: ExpIn, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    _on(db, a, "productExperiments")
    if len({v.strip() for v in b.variants}) != len(b.variants) or any(not v.strip() or len(v) > 30 for v in b.variants): raise HTTPException(422, "Variants: different names, up to 30 letters")
    old = db.get(M.KV, (EXP, b.key)); was = (old.value or {}).get("status") if old else None
    if was == "stopped" and b.status == "running": raise HTTPException(409, "A stopped experiment stays stopped: start a new one")
    v = {"name": b.name, "variants": b.variants, "percent": b.percent, "status": b.status, "note": b.note, "by": a.handle, "at": M.now_ms()}
    if b.status == "stopped": v["stoppedAt"] = M.now_ms()
    db.merge(M.KV(ns=EXP, key=b.key, value=v)); audit(db, a.handle, "experiment.save", f"{b.key} {b.status}"); db.commit(); return {"key": b.key, **v}

@router.delete("/admin/experiments/{key}")
def del_exp(key: str, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    _on(db, a, "productExperiments"); r = db.get(M.KV, (EXP, key[:40]))
    if not r: raise HTTPException(404, "Not found")
    if (r.value or {}).get("status") == "running": raise HTTPException(409, "Stop it first")
    db.delete(r); audit(db, a.handle, "experiment.delete", key[:40]); db.commit(); return {"ok": True}

@router.get("/me/experiments")
def my_exps(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if feature(db, u, "productExperiments") is not True: return {}
    out = {}
    for r in db.scalars(select(M.KV).where(M.KV.ns == EXP)):
        v = r.value or {}
        if v.get("status") == "running" and (x := variant(r.key, u.id, v.get("variants") or [], int(v.get("percent") or 0))): out[r.key] = x
    return out
