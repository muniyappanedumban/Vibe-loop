"""R167-15 VibeFlow (tab vibeloop7): a guided discovery journey, one step per Glow interest the person chose (interests.chosen_names), each step a few
Drops through the feed's own gates (routes_ranking._base + _visible: blocks, audiences, age rules, not-interested, held and hidden posts) and
ranked by the feed's own ranking.py (features + score; user_context reads the person's Feed Dial). No ranking of its own.
Cost: at most per x 8 candidates a step, filtered on the stored interest name (Post.interest as the catalogue writes it, no lower()); the
picked ids are cached per person for 60 s (app.cache), and are checked for visibility again on every call.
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


def _picked(db: Session, u: M.User, per: int) -> list[dict]:
    from . import ranking as RK
    from .interests import mine, name
    from .routes_ranking import _base, _visible
    cfg = RK.get_config(db); ctx = RK.user_context(db, u, cfg); now = M.now_ms(); out = []
    for _, i in sorted(mine(db, u, "glow"), key=lambda x: name(x[1]).lower())[:STEPS]:
        label = name(i)
        q = _base(db, u).where(M.Post.interest == label).order_by(M.Post.at.desc(), M.Post.id).limit(per * 8)
        ps = _visible(db, u, db.scalars(q).all(), ctx); ids = [p.id for p in ps]
        eng, comp = RK.engagement_counts(db, ids), RK.completion_rates(db, ids)
        ps = [p for p in ps if eng[p.id]["reports"] < cfg["safetyReportThreshold"]]; RK.attach_states(db, ps, ctx)
        ranked = sorted(ps, key=lambda p: (-RK.score(RK.features(p, ctx, eng, comp, now, cfg), cfg, ctx), -p.at, p.id))
        out.append({"id": label.lower(), "title": label, "ids": [p.id for p in ranked[:per]]})
    return out


@router.get("/vibe-flow")
def flow(per: int = Query(PER, ge=1, le=10), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    from .cache import cache
    from .routes_ranking import _visible
    from .serial import posts_json
    from sqlalchemy import select
    picked = cache.get_or_set(f"vibeflow:{u.id}:{per}", 60, lambda: _picked(db, u, per)); done = set(_done(db, u.id))
    want = [i for s in picked for i in s["ids"]]
    rows = {p.id: p for p in _visible(db, u, list(db.scalars(select(M.Post).where(M.Post.id.in_(want or [""])))))}
    return {"steps": [{"id": s["id"], "title": s["title"], "done": s["id"] in done, "items": posts_json(db, [rows[i] for i in s["ids"] if i in rows], u)} for s in picked]}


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
