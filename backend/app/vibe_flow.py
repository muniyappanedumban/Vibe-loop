"""R167-15 VibeFlow (tab vibeloop7): a guided discovery journey, one step per Glow interest the person chose (interests.chosen_names), each step a few
Drops seen through the feed's own gates: routes_ranking._base + _visible (blocks, audiences, age rules, the person's not-interested, held and
hidden posts), newest first. No ranking of its own; using the feed's score (and so the Feed Dial) per step is an owner decision.
Storage: KV vibeflow <uid> {done: [step ids], at} (erased with the person, in their download).
features.vibeFlow (admin, strict OFF, targeting) and the person's own off (feature_center.may) on every call."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .security import current_user

router = APIRouter(tags=["vibeFlow"])
KEY, NS = "vibeFlow", "vibeflow"
STEPS, PER = 6, 5


def _gate(db: Session, u: M.User) -> None:
    from .feature_center import may
    if not may(db, u, KEY): raise HTTPException(404, "Not available")


def _done(db: Session, uid: str) -> list[str]:
    r = db.get(M.KV, (NS, uid)); return list(((r.value or {}) if r else {}).get("done") or [])


@router.get("/vibe-flow")
def flow(per: int = Query(PER, ge=1, le=10), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    from . import ranking as RK
    from .interests import chosen_names
    from .routes_ranking import _base, _visible
    from .serial import posts_json
    cfg = RK.get_config(db); ctx = RK.user_context(db, u, cfg); done = set(_done(db, u.id)); steps = []
    for name in sorted(chosen_names(db, u, "glow"))[:STEPS]:
        q = _base(db, u).where(func.lower(M.Post.interest) == name).order_by(M.Post.at.desc()).limit(int(cfg["candidateLimit"]))
        ps = _visible(db, u, db.scalars(q).all(), ctx)
        steps.append({"id": name, "title": name, "done": name in done, "items": posts_json(db, ps[:per], u)})
    return {"steps": steps}


@router.post("/vibe-flow/{step}/done")
def mark(step: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    from .interests import chosen_names
    if step not in chosen_names(db, u, "glow"): raise HTTPException(404, "No such step")
    from .kvutil import kv_lock
    r = kv_lock(db, NS, u.id); v = dict(r.value or {}); v["done"] = sorted(set(v.get("done") or []) | {step})[-50:]; v["at"] = M.now_ms(); r.value = v
    db.commit(); return {"done": v["done"]}


@router.delete("/vibe-flow")
def restart(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    if r := db.get(M.KV, (NS, u.id)): db.delete(r)
    db.commit(); return {"ok": True}
