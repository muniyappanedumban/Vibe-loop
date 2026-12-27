"""Scheduled live (ONE LIST 1016): a host announces a live for later; people tap "Remind me" (the existing Edge kind
"remind"); at the time the host starts it from the same row. Uses the existing live_events row (status "scheduled",
room None — the model already allows it), no new table. Admin switch features.scheduledLive (default OFF); the screens.Live
switch of routes_live still applies. Same rules as going live now: adults only, not restricted, Glow only."""
import logging
from typing import Literal
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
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
GRACE_MS = 2 * 3600_000   # SL2: a schedule not started within 2 h of its time has passed (doesn't count, can't start)
alive = lambda now: M.LiveEvent.at >= now - GRACE_MS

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
    from .adult import need_adult; need_adult(u, "Going live is for adults")
    from .routes_trust import assert_not_restricted
    assert_not_restricted(u)
    now = now_ms()
    if b.at < now + MIN_AHEAD_MS or b.at > now + MAX_AHEAD_MS: raise HTTPException(400, "Pick a time from 5 minutes to 30 days from now")
    n = db.scalar(select(func.count()).select_from(M.LiveEvent).where(M.LiveEvent.author_id == u.id, M.LiveEvent.status == "scheduled", alive(now))) or 0
    from .user_app import setting
    mx = setting(db, "limits.liveScheduledMax", u); mx = MAX_PENDING if mx is None else int(mx)   # R96: admin value
    if n >= mx: raise HTTPException(409, f"You can have up to {mx} upcoming lives")
    # room stays None until it starts (the host picks video or audio when starting)
    v = M.LiveEvent(id=nid("lv"), author_id=u.id, title=b.title.strip(), at=b.at, hue=(u.hue or 200), status="scheduled", audience=b.audience)
    db.add(v); db.flush(); audit(db, u.handle, "live.schedule", v.id); db.commit()
    return _json(db, v, u)

@router.get("/live/scheduled")
def upcoming(limit: int = Query(30, ge=1, le=100), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    # SL3: the visibility rules in SQL first (blocks both ways; followers-only only for followers or the host), so other
    # people's hidden rows can't use up the page; _may_watch still runs on each row (host-removed people)
    from .leaving import away_sql
    from sqlalchemy import or_
    follows = select(M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind == "follow")
    q = select(M.LiveEvent).where(M.LiveEvent.status == "scheduled", M.LiveEvent.at > now_ms() - START_EARLY_MS,
                                  or_(M.LiveEvent.audience == "everyone", M.LiveEvent.author_id == u.id, M.LiveEvent.author_id.in_(follows)))
    q = q.where(away_sql(M.LiveEvent.author_id, u.id))
    rows = db.scalars(q.order_by(M.LiveEvent.at).limit(limit)).all()
    counts = dict(db.execute(select(M.Edge.target, func.count()).where(M.Edge.kind == "remind", M.Edge.target.in_([v.id for v in rows] or [""])).group_by(M.Edge.target)).all())
    mine = set(db.scalars(select(M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind == "remind", M.Edge.target.in_([v.id for v in rows] or [""]))))
    out = []
    for v in rows:
        try: L._may_watch(db, v, u)   # blocks both ways, followers-only, removed
        except HTTPException: continue
        out.append({**L._live_json(v), "reminders": counts.get(v.id, 0), "remindMe": v.id in mine, "mine": v.author_id == u.id})
    return out

@router.get("/live/scheduled/{lid}")
def one(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """One announced live and how it stands, by the server's clock: planned, late (15 minutes after its time, for 2 h), live, missed (never started), over, off (taken back).
    Somebody who may not watch it hears the same as for a live that does not exist."""
    _on(db, u); v = db.get(M.LiveEvent, lid[:40]); no = HTTPException(404, "Live not found")
    if not v or v.status not in ("scheduled", "live", "ended", "cancelled"): raise no
    try: L._may_watch(db, v, u)
    except HTTPException: raise no from None
    now = now_ms(); state = {"live": "live", "ended": "over", "cancelled": "off"}.get(v.status) or ("planned" if now < v.at + START_EARLY_MS else "late" if now <= v.at + GRACE_MS else "missed")
    return {**_json(db, v, u), "state": state, "now": now}

def _mine(db: Session, lid: str, u: M.User, lock: bool = False) -> M.LiveEvent:
    v = db.get(M.LiveEvent, lid, with_for_update=lock)   # LOW: start locks the row, so a double tap can't mint two tokens
    if not v or v.status != "scheduled" or v.author_id != u.id: raise HTTPException(404, "Live not found")
    return v

TELL_AT_ONCE = 200

def tell_some(db: Session, lid: str) -> int:
    """A notice (and a push, by their own settings) for the next people who asked to be reminded. A reminder is used up with its notice, in one
    transaction: nobody hears it twice, and whatever is left after a crash is told by tell_due."""
    v = db.get(M.LiveEvent, lid, populate_existing=True)
    if not v or v.status != "live": db.rollback(); return 0
    rows = db.scalars(select(M.Edge).where(M.Edge.kind == "remind", M.Edge.target == lid).order_by(M.Edge.user_id).limit(TELL_AT_ONCE).with_for_update(skip_locked=True)).all()
    host = db.get(M.User, v.author_id); ids = [e.user_id for e in rows]
    from .leaving import Blocked; hide = Blocked(db, v.author_id).load(ids)
    for e in rows:
        if e.user_id not in hide and e.user_id != v.author_id:
            db.add(M.Notice(user_id=e.user_id, kind="live", title=f"{host.name} is live now", body=v.title[:200], route="LiveRoom", params={"id": v.id}))
        db.delete(e)
    db.commit(); return len(rows)

def _tell(lid: str) -> None:
    from .db import SessionLocal
    with SessionLocal() as db:
        while tell_some(db, lid): pass

def tell_due(db: Session) -> None:
    """Every half minute (routes_schedule): lives that began, with people not told yet."""
    asked = select(M.Edge.user_id).where(M.Edge.kind == "remind", M.Edge.target == M.LiveEvent.id).exists()
    for lid in db.scalars(select(M.LiveEvent.id).where(M.LiveEvent.status == "live", M.LiveEvent.started_at > now_ms() - 1800_000, asked).limit(50)).all():
        try:
            for _ in range(50):
                if not tell_some(db, lid): break
        except Exception: db.rollback(); logging.getLogger(__name__).exception("reminders of live %s", lid)      # the other lives go on

@router.post("/live/scheduled/{lid}/start")
def start_scheduled(lid: str, later: BackgroundTasks, mode: Literal["video", "audio"] = "video", u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    _on(db, u); v = _mine(db, lid, u, lock=True)
    if v.at < now_ms() - GRACE_MS: raise HTTPException(409, "This live's time has passed: announce it again")
    if now_ms() < v.at - START_EARLY_MS: raise HTTPException(409, "You can start up to 15 minutes before the time you announced")
    from .routes_trust import assert_not_restricted
    assert_not_restricted(u); cfg = L._server(db)
    L.one_live(db, u)
    v.status = "live"; v.started_at = now_ms(); v.room = f"{L.AUDIO_PREFIX if mode == 'audio' else 'live_'}{v.id}"
    audit(db, u.handle, "live.start", v.id); db.commit()
    later.add_task(_tell, v.id)      # SL1: everyone who asked to be reminded; after the answer, so the host never waits for a long list
    return {**L._live_json(v), "url": L.media_url(db, cfg, v.room), "token": L.room_token(cfg, v.room, u.id, u.name, publish=True)}

@router.delete("/live/scheduled/{lid}")
def cancel(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); v = _mine(db, lid, u)
    from .live_tickets import sold
    if sold(db, v.id): raise HTTPException(409, "Tickets are sold for this live: refund them before cancelling")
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
