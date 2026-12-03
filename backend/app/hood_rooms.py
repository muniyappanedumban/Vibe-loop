"""Audio rooms inside a Hood (audit A/H22; features.hoodRooms, OFF). An ordinary audio live (routes_live) with audience "hood": only members of that Hood see or join it.
Its Hood's owner, admins and moderators may end it and moderate it. Who leaves, is removed, or whose Hood is suspended is taken out of the room."""
from fastapi import HTTPException
from sqlalchemy import event, select
from sqlalchemy.orm import Session, object_session
from . import models as M
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("hoodRooms", False); META["hoodRooms"] = ("hush", "vibeloop2", "normal", [])
NS, HOOD = "hood_room", "hood"      # KV key: the live's id · LiveEvent.audience
STAFF = ("owner", "admin", "moderator")

def member(db: Session, tid: str | None, uid: str) -> M.TownMember | None:
    t = db.get(M.Town, tid) if tid else None
    return db.get(M.TownMember, (tid, uid)) if t and not t.suspended else None

def town_of(db: Session, lid: str) -> str | None:
    r = db.get(M.KV, (NS, lid)); return (r.value or {}).get("town") if r else None

def may_start(db: Session, u: M.User, tid: str):
    from .realtime import feature
    if not feature(db, u, "hoodRooms"): raise HTTPException(403, "Hood rooms aren't available")
    if not member(db, tid, u.id): raise HTTPException(404, "Hood not found")

def inside(db: Session, v: M.LiveEvent, uid: str) -> bool: return member(db, town_of(db, v.id), uid) is not None      # no Hood stored: nobody

def staff(db: Session, v: M.LiveEvent, uid: str) -> bool:
    m = member(db, town_of(db, v.id), uid) if v.audience == HOOD else None
    return m is not None and m.role in STAFF

def ids(tid: str): return select(M.KV.key).where(M.KV.ns == NS, M.KV.value["town"].as_string() == tid)

def clear(tid: str, uid: str | None = None):
    """After it is saved. uid: this person is no longer a member; None: the Hood is suspended."""
    from .db import SessionLocal
    from .routes_integrations import get_config
    from .routes_live import _finish, remove_participant
    with SessionLocal() as db:
        if uid and member(db, tid, uid): return      # back already
        for v in db.scalars(select(M.LiveEvent).where(M.LiveEvent.status == "live", M.LiveEvent.id.in_(ids(tid)))).all():
            if uid in (None, v.author_id): _finish(db, v, "ended")
            elif cfg := get_config(db, "livekit"): remove_participant(cfg, v.room, uid)
        db.commit()

@event.listens_for(Session, "before_flush")
def _left(session, ctx, instances):
    """Every way out of a Hood: leaving, kicked, banned, removed by staff."""
    from .session_end import after_commit
    for m in session.deleted:
        if isinstance(m, M.TownMember): after_commit(session, clear, m.town_id, m.user_id)

@event.listens_for(M.Town.suspended, "set")
def _suspended(t, value, old, initiator):
    if value and (s := object_session(t)):
        from .session_end import after_commit
        after_commit(s, clear, t.id)
