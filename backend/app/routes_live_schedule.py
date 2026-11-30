"""Scheduled live (ONE LIST 1016): a host announces a live for later; people tap "Remind me" (the existing Edge kind
"remind"); at the time the host starts it from the same row. Uses the existing live_events row (status "scheduled",
room None — the model already allows it), no new table. Admin switch features.scheduledLive (default OFF); the screens.Live
switch of routes_live still applies. Same rules as going live now: adults only, not restricted, Glow only."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .models import now_ms, nid
from .security import current_user, audit
from .ratelimit import write_limit
from . import routes_live as L

router = APIRouter(tags=["live"])
MAX_PENDING = 5
MIN_AHEAD_MS = 5 * 60_000; MAX_AHEAD_MS = 30 * 86_400_000; START_EARLY_MS = 15 * 60_000

def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "scheduledLive"): raise HTTPException(403, "Scheduled lives are turned off")

class ScheduleIn(BaseModel):
    title: str = Field(min_length=3, max_length=120); at: int = Field(gt=0)
    audience: Literal["everyone", "followers"] = "everyone"

def _json(db: Session, v: M.LiveEvent, u: M.User) -> dict:
    n = db.scalar(select(func.count()).select_from(M.Edge).where(M.Edge.kind == "remind", M.Edge.target == v.id)) or 0
    return {**L._live_json(v), "reminders": n, "remindMe": bool(db.get(M.Edge, (u.id, "remind", v.id))), "mine": v.author_id == u.id}

@router.post("/live/scheduled")
def schedule(b: ScheduleIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    _on(db, u)
    if (u.profile or {}).get("teen"): raise HTTPException(403, "Going live is for adults")
    from .routes_trust import assert_not_restricted
    assert_not_restricted(u)
    now = now_ms()
    if b.at < now + MIN_AHEAD_MS or b.at > now + MAX_AHEAD_MS: raise HTTPException(400, "Pick a time from 5 minutes to 30 days from now")
    n = db.scalar(select(func.count()).select_from(M.LiveEvent).where(M.LiveEvent.author_id == u.id, M.LiveEvent.status == "scheduled")) or 0
    if n >= MAX_PENDING: raise HTTPException(409, f"You can have up to {MAX_PENDING} upcoming lives")
    # room stays None until it starts (the host picks video or audio when starting)
    v = M.LiveEvent(id=nid("lv"), author_id=u.id, title=b.title.strip(), at=b.at, hue=(u.hue or 200), status="scheduled", audience=b.audience)
    db.add(v); db.flush(); audit(db, u.handle, "live.schedule", v.id); db.commit()
    return _json(db, v, u)

@router.get("/live/scheduled")
def upcoming(limit: int = Query(30, ge=1, le=100), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    rows = db.scalars(select(M.LiveEvent).where(M.LiveEvent.status == "scheduled", M.LiveEvent.at > now_ms() - START_EARLY_MS).order_by(M.LiveEvent.at).limit(limit)).all()
    out = []
    for v in rows:
        try: L._may_watch(db, v, u)   # blocks both ways, followers-only, removed
        except HTTPException: continue
        out.append(_json(db, v, u))
    return out

def _mine(db: Session, lid: str, u: M.User) -> M.LiveEvent:
    v = db.get(M.LiveEvent, lid)
    if not v or v.status != "scheduled" or v.author_id != u.id: raise HTTPException(404, "Live not found")
    return v

@router.post("/live/scheduled/{lid}/start")
def start_scheduled(lid: str, mode: Literal["video", "audio"] = "video", u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    _on(db, u); v = _mine(db, lid, u)
    if now_ms() < v.at - START_EARLY_MS: raise HTTPException(409, "You can start up to 15 minutes before the time you announced")
    from .routes_trust import assert_not_restricted
    assert_not_restricted(u); cfg = L._server(db)
    if db.scalar(select(M.LiveEvent.id).where(M.LiveEvent.author_id == u.id, M.LiveEvent.status == "live")): raise HTTPException(409, "You're already live")
    v.status = "live"; v.started_at = now_ms(); v.room = f"{L.AUDIO_PREFIX if mode == 'audio' else 'live_'}{v.id}"
    audit(db, u.handle, "live.start", v.id); db.commit()
    return {**L._live_json(v), "url": cfg["url"], "token": L.room_token(cfg, v.room, u.id, u.name, publish=True)}

@router.delete("/live/scheduled/{lid}")
def cancel(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); v = _mine(db, lid, u)
    v.status = "cancelled"; v.ended_at = now_ms()
    db.query(M.Edge).filter(M.Edge.kind == "remind", M.Edge.target == v.id).delete(synchronize_session=False)
    audit(db, u.handle, "live.cancel", v.id); db.commit(); return {"ok": True}

@router.post("/live/scheduled/{lid}/remind")
def remind(lid: str, on: bool = True, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    v = db.get(M.LiveEvent, lid)
    if not v or v.status != "scheduled": raise HTTPException(404, "Live not found")
    L._may_watch(db, v, u)
    e = db.get(M.Edge, (u.id, "remind", v.id))
    if on and not e: db.add(M.Edge(user_id=u.id, kind="remind", target=v.id))
    if not on and e: db.delete(e)
    db.commit(); return _json(db, v, u)
