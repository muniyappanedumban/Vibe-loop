"""L274 experiments with holdouts (tab vibeloop9), on top of the existing rollouts (feature_registry: pct cohort by sha256(salt:key:user)).
A rollout can carry a holdout (0-50 %): people in it never get the feature, even when the rollout reaches 100 %, so staff can compare.

  PUT /admin/features/experiments/{key}/holdout {holdout: 0-50, reason}   config permission, audited; a DRAFT of the rollout: it takes effect
                                     only when another staff member publishes it (/admin/features/rollouts/{key}/submit, /publish), under the money and protection guards
  GET /admin/features/experiments/{key}?days=14                             analytics: days active per person, holdout vs the rest

The readout: people active in the window (active_days, at most SAMPLE of them, newest first), split into holdout / in the rollout / neither,
and the average number of active days in each group. Groups smaller than MIN_GROUP show no number (too few to hide anybody, too few to
mean anything). Nothing per person goes out. A comparison, never proof of cause: the note says so."""
import datetime as dt
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .perms import perm
from .security import audit

router = APIRouter()
STAFF, ANA = perm("config"), perm("analytics")
SAMPLE, MIN_GROUP = 20_000, 50


@router.put("/admin/features/experiments/{key}/holdout")
def set_holdout(key: str, b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    from . import feature_registry as FR
    key = FR._key(key)
    if key in FR.NEVER_LIFTED: raise HTTPException(400, "This feature is protected and has no holdout")
    h = b.get("holdout")
    if not isinstance(h, int) or isinstance(h, bool) or not 0 <= h <= 50: raise HTTPException(422, "holdout must be a whole number 0-50")
    reason = FR._reason(b)
    from .settings_guard import money_key, protect_key
    money_key(db, a, key); protect_key(db, a, key)      # the same guards as a rollout change: it takes the feature away from up to half
    rs = FR.rollouts_locked(db); cur = dict(rs.get(key) or {})
    if not cur.get("salt"): raise HTTPException(409, "Start a rollout for this feature first; the holdout uses its cohort salt")
    if cur.get("state") == "review": raise HTTPException(409, "A change is waiting for review; approve or withdraw it first")
    pend = dict(cur.get("pending") or {}); pend.setdefault("pct", cur.get("pct", 0))
    cur["pending"] = {**pend, "holdout": h, "by": a.id, "reason": reason, "at": FR._now()}      # waits: submit, then a SECOND staff member publishes
    if cur.get("state") not in ("published", "paused"): cur["state"] = "draft"
    rs[key] = cur; FR._put(db, "featureRollouts", rs)
    audit(db, a.id, "feature.experiment.holdout.draft", f"{key} holdout {h}% ({reason})"); db.commit()
    return {"key": key, "pending": cur["pending"], "holdout": cur.get("holdout") or 0, "state": cur.get("state")}


@router.get("/admin/features/experiments/{key}")
def readout(key: str, days: int = Query(14, ge=1, le=90), a: M.User = Depends(ANA), db: Session = Depends(get_db)):
    from . import feature_registry as FR
    from .activity import ActiveDay
    key = FR._key(key); r = FR.rollouts(db).get(key) or {}
    if not r.get("salt"): raise HTTPException(404, "No rollout for this feature")
    since = (dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))) - dt.timedelta(days=days)).strftime("%Y-%m-%d")
    rows = db.execute(select(ActiveDay.user_id, func.count()).where(ActiveDay.day >= since).group_by(ActiveDay.user_id)
                      .order_by(func.max(ActiveDay.day).desc()).limit(SAMPLE)).all()
    groups = {"holdout": [], "rollout": [], "neither": []}
    for uid, n in rows:
        g = "holdout" if FR.held_out(r, key, uid) else "rollout" if FR._in(r, key, uid) else "neither"
        groups[g].append(n)
    out = {g: {"people": len(v) if len(v) >= MIN_GROUP else None, "avgActiveDays": round(sum(v) / len(v), 2) if len(v) >= MIN_GROUP else None} for g, v in groups.items()}
    return {"key": key, "days": days, "pct": r.get("pct"), "holdout": r.get("holdout") or 0, "sampled": len(rows), "groups": out,
            "note": "A comparison of how often people came back, not proof that the feature caused it."}
