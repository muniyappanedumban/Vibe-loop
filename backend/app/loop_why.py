"""AI-area gap L1627: after a low Loop Score, plain reasons the creator can act on. Rules on the reactions only (score.py), no model and nothing sent out.
GET /loops/{lid}/why: the Loop's owner only, while features.loopWhy is on (OFF). Never names who reacted; counts only."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .score import MIN_REACTIONS, counted, loop_score, low_effort
from .security import current_user

BASE["features"].setdefault("loopWhy", False); META["loopWhy"] = ("glow", "vibeloop4", "normal", [])
router = APIRouter()


def reasons(loop, reactions, version=None) -> dict:
    sc = loop_score(loop, reactions, version); rs = counted(loop, reactions, version)
    every = [r for r in reactions if version is None or r.version == version]
    n = len(rs); skip = sum(r.kind == "skip" for r in rs); work = sum(r.kind == "work" for r in rs); short = sum(low_effort(r.text) for r in every)
    end = loop.opened_at + loop.window_hours * 3600_000; late = sum(r.at > end for r in every)
    out = []
    if n < MIN_REACTIONS: out.append(f"Only {n} reaction{'s' if n != 1 else ''} counted; a score needs {MIN_REACTIONS}. Invite more members or keep the Loop open longer.")
    if n and skip / n >= 0.3: out.append(f"{skip} of {n} people chose Skip. The opening may not hold attention: try a stronger first seconds.")
    if n and work / n >= 0.3: out.append(f"{work} of {n} said it needs work. Read their notes: they say what to change.")
    if short: out.append(f"{short} reaction{'s' if short != 1 else ''} had too few words to count. Ask members to say why.")
    if late: out.append(f"{late} reaction{'s' if late != 1 else ''} came after the Loop closed and didn't count.")
    if sc is not None and sc < loop.min_score and not out: out.append(f"The score {sc} is under the release mark {loop.min_score}, with no single reason standing out. Try version B or a shorter cut.")
    return {"score": sc, "minScore": loop.min_score, "counted": n, "reasons": out}


@router.get("/loops/{lid}/why")
def why(lid: str, version: str | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .realtime import feature
    if not feature(db, u, "loopWhy"): raise HTTPException(404, "Not available")
    l = db.get(M.Loop, lid[:40])
    if not l or l.owner_id != u.id: raise HTTPException(404, "Loop not found")      # the creator's own Loop only
    if version is not None and version not in ("A", "B"): raise HTTPException(422, "version is A or B")
    return reasons(l, db.scalars(select(M.Reaction).where(M.Reaction.loop_id == l.id)).all(), version)
