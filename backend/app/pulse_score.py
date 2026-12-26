"""Pulse Score and Trust Horizon (41 decisions #36, owner GO 12 Dec: "admin-tuned, OFF"; audit row 35). No spec existed, so this is the
smallest honest form of the two names, built only from numbers the app already keeps. Both are OFF by default and change nothing until an
admin turns them on.

Pulse Score (features.pulseScore): a 0-100 number per post from its engagement quality (the same formula as ranking.features), how many
viewers watched to the end, and its freshness. The admin sets the three weights. The score puts a post in a distribution STAGE
(seed → circle → wider → open, thresholds and factors admin-set); in For You and Trending the ranking score is multiplied by the stage's
factor (0.5-1.5), so a post earns wider reach in steps. A new account (admin-set days) is capped at an admin-set stage. Staff may FREEZE
a post: it stays at the first stage until unfrozen. The author sees their own post's score and stage, never anyone's safety signals.

Trust Horizon (features.trustHorizon): a 0-100 RISK number for an account, for security staff only: 100 minus the person's own trust score
(trust_score.score: age, verification, standing) plus open reports on their posts in the last 30 days (admin-set points each, capped).
At or above the admin's freeze level, that account's posts are held at the first stage while both switches are on. It is never shown to the
person or to anyone else, never sent to advertisers, and never removes or hides a post by itself.
  GET  /posts/{pid}/pulse                    the author's own post: {score, stage, frozen, parts}
  GET/PUT /admin/pulse/config                weights, stages, new-account cap, freeze level (config perm, audited)
  GET  /admin/pulse/posts/{pid}              score, parts, stage, freeze record
  POST /admin/pulse/posts/{pid}/freeze       {frozen, reason}
  GET  /admin/trust-horizon/{uid}            risk, band and parts (security perm, audited)"""
import math
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .perms import perm
from .security import audit, current_user

BASE["features"].setdefault("pulseScore", False); META["pulseScore"] = ("core", "vibeloop10", "normal", [])
BASE["features"].setdefault("trustHorizon", False); META["trustHorizon"] = ("security", "vibeloop10", "high", [])
router = APIRouter(tags=["pulse"])
NS = "pulse"
DAY = 86_400_000
DEFAULTS = {"weights": {"engagement": 50, "completion": 30, "freshness": 20}, "halfLifeHours": 24,
            "stages": [{"name": "seed", "minScore": 0, "factor": 0.8}, {"name": "circle", "minScore": 25, "factor": 0.95},
                       {"name": "wider", "minScore": 50, "factor": 1.05}, {"name": "open", "minScore": 75, "factor": 1.2}],
            "newAccountDays": 7, "newAccountMaxStage": "circle", "reportPoints": 5, "reportCap": 30, "freezeRisk": 80}


def config(db: Session) -> dict:
    r = db.get(M.KV, (NS, "config")); v = (r.value if r else None) or {}
    out = {**DEFAULTS, **{k: v[k] for k in v if k in DEFAULTS}}; out["weights"] = {**DEFAULTS["weights"], **(v.get("weights") or {})}; return out

def pulse(p: M.Post, eng: dict, completion: float, now: int, cfg: dict) -> dict:
    """{score 0-100, parts}. Engagement quality is ranking.features' own formula, so the two never disagree."""
    q = eng.get("reactions", 0) + 3 * eng.get("comments", 0) + 4 * eng.get("saves", 0) + 4 * (p.shares or 0)
    e = min(1.0, math.log1p(q) / math.log1p(max(10, (p.views or 0) / 4 + 10)))
    fresh = 0.5 ** (max(0.0, (now - p.at) / 3_600_000) / max(1, cfg["halfLifeHours"]))
    w = cfg["weights"]; total = sum(w.values()) or 1
    parts = {"engagement": round(100 * e), "completion": round(100 * min(1.0, max(0.0, completion))), "freshness": round(100 * fresh)}
    return {"score": max(0, min(100, round(sum(w[k] * parts[k] for k in w) / total))), "parts": parts}

def stage_of(score: int, cfg: dict, *, new_account: bool = False, frozen: bool = False) -> dict:
    st = sorted(cfg["stages"], key=lambda s: s["minScore"]); i = max((n for n, s in enumerate(st) if score >= s["minScore"]), default=0)
    if new_account: i = min(i, next((n for n, s in enumerate(st) if s["name"] == cfg["newAccountMaxStage"]), i))
    if frozen: i = 0
    return st[i]

def frozen_ids(db: Session, ids: list[str]) -> set[str]:
    return {r.key[7:] for r in db.scalars(select(M.KV).where(M.KV.ns == NS, M.KV.key.in_([f"frozen:{i}" for i in ids] or [""])))}

def horizon(db: Session, u: M.User, cfg: dict | None = None) -> dict:
    """Risk 0-100 for an account, from kept numbers only. For security staff; never for the person or the public."""
    return horizons(db, [u], cfg or config(db))[u.id]

def horizons(db: Session, people: list[M.User], cfg: dict) -> dict[str, dict]:
    """horizon() for many accounts, in a few questions however many they are."""
    from .db import among
    from .trust_score import scores
    trust = scores(db, people); P = M.Post
    open_ = dict(db.execute(select(P.author_id, func.count()).join(M.Report, M.Report.target == P.id).where(among(P.author_id, [u.id for u in people]),
        M.Report.status == "open", M.Report.at >= M.now_ms() - 30 * DAY).group_by(P.author_id)).all())
    return {u.id: _horizon(trust[u.id], open_.get(u.id, 0), cfg) for u in people}

def _horizon(t: dict, reports: int, cfg: dict) -> dict:
    extra = min(int(cfg["reportCap"]), int(cfg["reportPoints"]) * reports); risk = max(0, min(100, 100 - t["score"] + extra))
    return {"risk": risk, "band": "high" if risk >= 67 else "watch" if risk >= 34 else "low", "parts": {"trustScore": t["score"], "trust": t["parts"], "openReports30d": reports, "reportPoints": extra},
            "holdsPosts": risk >= int(cfg["freezeRisk"])}

def _held_authors(db: Session, author_ids: set[str], cfg: dict, viewer: M.User | None) -> set[str]:
    from .cache import cache
    from .realtime import feature
    if feature(db, viewer, "trustHorizon") is not True: return set()
    def work(ids):
        from .db import among
        h = horizons(db, list(db.scalars(select(M.User).where(among(M.User.id, ids)))), cfg); return {i: bool(i in h and h[i]["holdsPosts"]) for i in ids}
    return {i for i, held in cache.many({i: f"pulse:held:{i}" for i in author_ids}, 600, work).items() if held}

def apply(db: Session, viewer: M.User, scored: list, eng: dict, comp: dict, now: int) -> list:
    """For You / Trending: each (rankingScore, post) is multiplied by its stage's factor. Unchanged while features.pulseScore is off."""
    from .realtime import feature
    if not scored or feature(db, viewer, "pulseScore") is not True: return scored
    cfg = config(db); posts = [p for _, p in scored]; fz = frozen_ids(db, [p.id for p in posts])
    born = dict(db.execute(select(M.User.id, M.User.created_at).where(M.User.id.in_({p.author_id for p in posts}))).all())
    held = _held_authors(db, set(born), cfg, viewer); out = []
    for s, p in scored:
        sc = pulse(p, eng.get(p.id, {}), comp.get(p.id, 0.0), now, cfg)["score"]
        st = stage_of(sc, cfg, new_account=(now - (born.get(p.author_id) or 0)) < cfg["newAccountDays"] * DAY, frozen=p.id in fz or p.author_id in held)
        out.append((s * max(0.5, min(1.5, float(st["factor"]))), p))
    return out

def _one(db: Session, p: M.Post, viewer: M.User) -> dict:
    from . import ranking as RK
    cfg = config(db); now = M.now_ms(); eng = RK.engagement_counts(db, [p.id]); comp = RK.completion_rates(db, [p.id])
    a = db.get(M.User, p.author_id); fz = db.get(M.KV, (NS, f"frozen:{p.id}")); sc = pulse(p, eng.get(p.id, {}), comp.get(p.id, 0.0), now, cfg)
    new = bool(a) and (now - (a.created_at or 0)) < cfg["newAccountDays"] * DAY; held = bool(a) and a.id in _held_authors(db, {a.id}, cfg, viewer)
    return {**sc, "stage": stage_of(sc["score"], cfg, new_account=new, frozen=bool(fz) or held)["name"], "frozen": bool(fz) or held, "newAccountCap": new, "freeze": (fz.value if fz else None), "heldByAccount": held}


@router.get("/posts/{pid}/pulse")
def my_pulse(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if feature(db, u, "pulseScore") is not True: raise HTTPException(404, "Not available")
    p = db.get(M.Post, pid)
    if not p or p.author_id != u.id: raise HTTPException(404, "Post not found")
    x = _one(db, p, u)
    return {"score": x["score"], "parts": x["parts"], "stage": x["stage"], "frozen": x["frozen"], "newAccountCap": x["newAccountCap"],
            "note": "A post earns wider reach in steps as people react, save, share and watch to the end. New accounts start with a smaller reach."}


CFG = perm("config"); SEC = perm("security")

def _admin_on(db: Session, a: M.User, key: str = "pulseScore"):
    from .realtime import feature
    if feature(db, a, key) is not True: raise HTTPException(404, "Not available")

class Stage(BaseModel): name: str = Field(pattern=r"^[a-z]{2,12}$"); minScore: int = Field(ge=0, le=100); factor: float = Field(ge=0.5, le=1.5)
class ConfigIn(BaseModel):
    weights: dict[str, int] | None = None; halfLifeHours: int | None = Field(default=None, ge=1, le=720); stages: list[Stage] | None = Field(default=None, min_length=2, max_length=6)
    newAccountDays: int | None = Field(default=None, ge=0, le=365); newAccountMaxStage: str | None = Field(default=None, max_length=12)
    reportPoints: int | None = Field(default=None, ge=0, le=50); reportCap: int | None = Field(default=None, ge=0, le=100); freezeRisk: int | None = Field(default=None, ge=1, le=100)

@router.get("/admin/pulse/config")
def get_config(a: M.User = Depends(CFG), db: Session = Depends(get_db)): return {**config(db), "defaults": DEFAULTS}

@router.put("/admin/pulse/config")
def put_config(b: ConfigIn, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    d = b.model_dump(exclude_none=True); cur = config(db)
    if "weights" in d and (set(d["weights"]) - set(DEFAULTS["weights"]) or any(not 0 <= n <= 100 for n in d["weights"].values())): raise HTTPException(422, "weights: engagement, completion, freshness; each 0-100")
    new = {**cur, **d, "weights": {**cur["weights"], **d.get("weights", {})}}
    if not sum(new["weights"].values()): raise HTTPException(422, "At least one weight must be above 0")
    names = [s["name"] for s in new["stages"]]
    if len(set(names)) != len(names) or min(s["minScore"] for s in new["stages"]) != 0: raise HTTPException(422, "Stage names must differ and one stage must start at 0")
    if new["newAccountMaxStage"] not in names: raise HTTPException(422, "newAccountMaxStage must be one of the stage names")
    row = kv_lock(db, NS, "config", {}); row.value = {k: new[k] for k in DEFAULTS}; audit(db, a.handle, "pulse.config", ",".join(sorted(d))); db.commit()
    return config(db)

@router.get("/admin/pulse/posts/{pid}")
def admin_post(pid: str, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    _admin_on(db, a); p = db.get(M.Post, pid)
    if not p: raise HTTPException(404, "Post not found")
    return {"postId": pid, **_one(db, p, a)}

class FreezeIn(BaseModel): frozen: bool; reason: str = Field(min_length=5, max_length=300)

@router.post("/admin/pulse/posts/{pid}/freeze")
def freeze(pid: str, b: FreezeIn, a: M.User = Depends(CFG), db: Session = Depends(get_db)):
    _admin_on(db, a)
    if not db.get(M.Post, pid): raise HTTPException(404, "Post not found")
    r = db.get(M.KV, (NS, f"frozen:{pid}"))
    if b.frozen: db.merge(M.KV(ns=NS, key=f"frozen:{pid}", value={"by": a.handle, "reason": b.reason, "at": M.now_ms()}))
    elif r: db.delete(r)
    audit(db, a.handle, "pulse.freeze" if b.frozen else "pulse.unfreeze", f"{pid} · {b.reason[:200]}"); db.commit()
    return {"postId": pid, "frozen": b.frozen}

@router.get("/admin/trust-horizon/{uid}")
def admin_horizon(uid: str, a: M.User = Depends(SEC), db: Session = Depends(get_db)):
    _admin_on(db, a, "trustHorizon"); x = db.get(M.User, uid)
    if not x: raise HTTPException(404, "No such person")
    audit(db, a.handle, "trust_horizon.read", uid); db.commit()
    return {"userId": uid, **horizon(db, x), "note": "For security staff only. Built from the account's age, verification, moderation standing and open reports. It never hides or removes anything by itself."}
