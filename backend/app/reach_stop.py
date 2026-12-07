"""Vibe Reach emergency stop (payments spec §8, EM-16-044): one press halts paid ads, promotions and
campaign notifications together. Audited, idempotent, no approval needed to STOP.

  POST /admin/reach/stop     {reason}  → kills promotions, pauses running ad campaigns, holds notification sends
  POST /admin/reach/resume             → owner, or two people: un-pauses only the ad campaigns this stop paused and releases sends;
                                         promotions stay killed until /admin/promotions/unkill (second person)
  GET  /admin/reach/stop               → current state
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from . import models_ads as A
from . import ad_hold as HOLD
from . import promo_settings as PS
from .perms import perm
from .security import audit

router = APIRouter(tags=["reach"])
KEY = ("reach", "stop")


def state(db: Session) -> dict:
    r = db.get(M.KV, KEY); return r.value if r else {"stopped": False}


def stopped(db: Session) -> bool: return bool(state(db).get("stopped"))


def _save(db: Session, v: dict) -> None:
    r = db.get(M.KV, KEY)
    if r: r.value = v
    else: db.add(M.KV(ns=KEY[0], key=KEY[1], value=v))


class StopIn(BaseModel):
    reason: str = Field(min_length=3, max_length=300)


@router.get("/admin/reach/stop")
def get_stop(a: M.User = Depends(perm()), db: Session = Depends(get_db)): return state(db)


@router.post("/admin/reach/stop")
def stop(b: StopIn, a: M.User = Depends(perm()), db: Session = Depends(get_db)):
    PS._kill_perm(db, a)
    s = state(db)
    if s.get("stopped"): return s
    ps = PS.settings(db)
    if not ps["killedAt"]: ps["killedAt"] = M.now_ms(); PS._save(db, ps)
    paused = []
    for c in db.scalars(select(A.Campaign).where(A.Campaign.status == "active").order_by(A.Campaign.id).with_for_update()).all():
        HOLD.pause(db, c, "reach"); paused.append(c.id)
    s = {"stopped": True, "at": M.now_ms(), "by": a.handle, "reason": b.reason, "pausedCampaigns": paused}
    _save(db, s); audit(db, a.handle, "reach.stop", f"{b.reason} · paused {len(paused)}"[:300]); db.commit()
    return s


@router.post("/admin/reach/resume")
def resume(a: M.User = Depends(perm()), db: Session = Depends(get_db)):
    PS._kill_perm(db, a)
    s = state(db)
    if not s.get("stopped"): raise HTTPException(409, "Reach is not stopped")
    from . import makerchecker as MC
    if not MC._executing.get() and (g := MC.stop_off(db, a, "reach.resume", {"at": s.get("at")}, "resume Vibe Reach after the emergency stop")): return g
    n = 0
    for c in db.scalars(select(A.Campaign).where(A.Campaign.id.in_(s.get("pausedCampaigns") or []), A.Campaign.status == "paused").order_by(A.Campaign.id).with_for_update().execution_options(populate_existing=True)).all():
        if HOLD.kept(db, c.id).get("by") not in (None, "reach"): continue      # paused by somebody else since: theirs
        if HOLD.off(db, c.advertiser_id): HOLD.pause(db, c, "suspension"); continue
        c.status = "pending" if HOLD.kept(db, c.id).get("from") == "pending" else "active"; HOLD.forget(db, c); n += 1      # staff changed its words meanwhile: reviewed first
    _save(db, {"stopped": False, "resumedAt": M.now_ms(), "by": a.handle, "last": s})
    audit(db, a.handle, "reach.resume", f"resumed {n}; promotions stay killed until unkill"); db.commit()
    return {"stopped": False, "resumedCampaigns": n, "promotionsKilled": bool(PS.settings(db)["killedAt"])}


def _resume(db: Session, p: dict, ap: M.User):
    """Only the stop the first person saw: a later one isn't ended by an older approval."""
    if state(db).get("at") != p.get("at"): raise HTTPException(409, "Reach was stopped again meanwhile. Ask anew")
    return resume(ap, db)
from . import makerchecker as _MC  # noqa: E402
_MC.register("reach.resume")(_resume)
