"""R167-03 VibeSync (owner's innovation list, phase 1): people doing the same thing now. One list across the shared-session modules of
"open Glow sessions that start soon", matched first to the kinds of activity this person joined before. Nothing new is stored.
Included (tab vibeloop9 agreed, 5 Dec): companionMatch, tripCircles, lifeSync (Glow side), skillSwap, eventPulse, focusRooms, learnLive,
volunteerNow. Left out: paid work, selling, paid services, the emergency tool, queues and chat tools.
Rules are the modules' own: each module's switch for this person (loop_sessions.need), known adults only, Hush sessions never
(only by invitation), hosts in a block either way or leaving never shown, organisations-only modules as they are.
Switch: features.vibeSync (OFF) through feature_center.may, so the admin's targeting and the person's own "off" both apply."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import current_user

BASE["features"].setdefault("vibeSync", False); META["vibeSync"] = ("glow", "vibeloop4", "normal", [])
router = APIRouter()
MODULES = ("companionMatch", "tripCircles", "lifeSync", "skillSwap", "eventPulse", "focusRooms", "learnLive", "volunteerNow")


@router.get("/vibesync/now")
def now(within: int = Query(120, ge=10, le=24 * 60), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """within: minutes from now. At most 30 sessions, the ones matching what this person joined before first, then the soonest."""
    from .feature_center import may
    from .leaving import away_sql
    from .loop_sessions import LoopSession, LoopSessionPerson, hidden_from, need, show
    if not may(db, u, "vibeSync"): raise HTTPException(404, "Not available")
    from .adult import is_known_adult
    if not is_known_adult(u): return {"items": [], "modules": []}      # matching with strangers: known adults only (as sessions)
    open_ = []
    for m in MODULES:
        try: need(db, u, m, "glow"); open_.append(m)
        except HTTPException: continue      # that module is off for this person (or they're under 18): it simply isn't in the list
    if not open_: return {"items": [], "modules": []}
    t = M.now_ms()
    rows = list(db.scalars(select(LoopSession).where(LoopSession.module.in_(open_), LoopSession.side == "glow", LoopSession.status == "open",
                                                     LoopSession.starts_at > t, LoopSession.starts_at <= t + within * 60_000, LoopSession.host_id != u.id,
                                                     away_sql(LoopSession.host_id, u.id)).order_by(LoopSession.starts_at).limit(200)))
    gone = hidden_from(db, u, {s.host_id for s in rows}); rows = [s for s in rows if s.host_id not in gone]
    liked = set(db.execute(select(LoopSession.module, LoopSession.kind).join(LoopSessionPerson, LoopSessionPerson.session_id == LoopSession.id)
                           .where(LoopSessionPerson.user_id == u.id, LoopSessionPerson.status == "accepted").limit(200)).all())
    rows.sort(key=lambda s: (0 if (s.module, s.kind) in liked else 1 if any(s.module == m for m, _ in liked) else 2, s.starts_at)); rows = rows[:30]
    ps: dict = {}
    for p in db.scalars(select(LoopSessionPerson).where(LoopSessionPerson.session_id.in_([s.id for s in rows])).order_by(LoopSessionPerson.at)) if rows else (): ps.setdefault(p.session_id, []).append(p)
    return {"items": [{**show(db, s, u, ps.get(s.id, [])), "module": s.module, "match": "same" if (s.module, s.kind) in liked else None} for s in rows], "modules": open_}
