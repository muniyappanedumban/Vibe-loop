"""What goes out to many people, by day (owner audit 20 Dec). features.commsCalendar, OFF. Read only, on top of what exists:
announcements (sent), LoopVib promotions (their start and end) and makerchecker "publish" requests still waiting for a second person.
Nothing is sent or approved here: approving stays on the Approvals page. GET /admin/comms-calendar?start=<ms>&days=1..92 (content read)."""
import time
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .perms import perm

BASE["features"].setdefault("commsCalendar", False); META["commsCalendar"] = ("core", "vibeloop10", "low", [])
router = APIRouter(); DAY = 86_400_000


@router.get("/admin/comms-calendar")
def calendar(start: int | None = Query(None, ge=0), days: int = Query(31, ge=1, le=92), db: Session = Depends(get_db), _=Depends(perm("content.read"))):
    from .realtime import feature
    if not feature(db, None, "commsCalendar"): raise HTTPException(404, "Not available")
    a = start if start is not None else int(time.time() * 1000) - 7 * DAY; b = a + days * DAY; out = []
    for n in db.scalars(select(M.Announcement).where(M.Announcement.at >= a, M.Announcement.at < b).order_by(M.Announcement.at).limit(300)):
        out.append({"kind": "announcement", "id": n.id, "title": n.title, "at": n.at, "audience": n.audience, "state": "sent", "href": "#/announcements"})
    for p in db.scalars(select(M.Promo).where(or_(M.Promo.start_at.is_(None), M.Promo.start_at < b), or_(M.Promo.end_at.is_(None), M.Promo.end_at >= a)).order_by(M.Promo.start_at).limit(300)):
        out.append({"kind": "promo", "id": p.id, "title": p.title, "at": p.start_at or p.at, "until": p.end_at, "state": "on" if p.active else "paused", "href": "#/promos?edit=" + p.id})
    from .makerchecker import ApprovalRequest as R
    for r in db.scalars(select(R).where(and_(R.action == "publish", R.status == "pending", R.at < b)).order_by(R.at).limit(300)):
        out.append({"kind": "waiting", "id": r.id, "title": r.summary or r.target, "at": r.at, "state": "waiting for a second person", "href": "#/approvals"})
    out.sort(key=lambda x: x["at"]); return {"start": a, "days": days, "items": out}
