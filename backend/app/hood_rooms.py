"""Audio rooms inside a Hood (audit A/H22; features.hoodRooms, OFF). An ordinary audio live (routes_live) with audience "hood": only members of that Hood see or join it.
Its Hood's owner, admins and moderators may end it and moderate it. Who leaves, is removed, or whose Hood is suspended is taken out of the room."""
import logging
from fastapi import HTTPException
from sqlalchemy import and_, event, select
from sqlalchemy.orm import Session, object_session
from . import models as M
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("hoodRooms", False); META["hoodRooms"] = ("hush", "vibeloop2", "normal", [])
NS, HOOD = "hood_room", "hood"      # KV key: the live's id · LiveEvent.audience
log = logging.getLogger("vibeloop.hood_rooms")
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

def inside(db: Session, v: M.LiveEvent, u: M.User) -> bool:
    """Switched OFF: nobody, also in a running room (emergency stop). No Hood stored: nobody."""
    from .realtime import feature
    return feature(db, u, "hoodRooms") is True and member(db, town_of(db, v.id), u.id) is not None

def staff(db: Session, v: M.LiveEvent, uid: str) -> bool:
    m = member(db, town_of(db, v.id), uid) if v.audience == HOOD else None
    return m is not None and m.role in STAFF

def running(tid: str):
    """This Hood's rooms. Starts from what is live, so it stays fast."""
    return select(M.LiveEvent.id).join(M.KV, and_(M.KV.ns == NS, M.KV.key == M.LiveEvent.id)).where(M.LiveEvent.status == "live", M.LiveEvent.audience == HOOD, M.KV.value["town"].as_string() == tid)

def clear(rooms: list[str], tid: str, uid: str | None = None):
    """After it is saved. uid: this person is no longer a member; None: the Hood is suspended."""
    from .db import SessionLocal
    from .routes_integrations import get_config
    from . import routes_live as L
    try:
        close, out = [], []
        with SessionLocal() as db:
            if uid and member(db, tid, uid): return      # back already
            cfg = get_config(db, "livekit")
            for v in db.scalars(select(M.LiveEvent).where(M.LiveEvent.id.in_(rooms), M.LiveEvent.status == "live")).all():
                where = L.media_url(db, cfg, v.room) if cfg else None      # the room's own media server, whichever host this is
                if uid in (None, v.author_id): L._finish(db, v, "ended"); close.append((v.room, where)); L.forget_media(db, v.room)
                else: out.append((v.room, where))
            db.commit()
        for r, where in close if cfg else []: L.close_room(L.at(cfg, where), r)      # no database connection is held while the media server answers
        for r, where in out if cfg else []: L.remove_participant(L.at(cfg, where), r, uid)
    except Exception: log.exception("still in a Hood's room: person %s, Hood %s", uid or "everybody", tid)

def _later(session, tid: str, uid: str | None = None):
    from .session_end import after_commit
    if rooms := list(session.connection().execute(running(tid)).scalars()): after_commit(session, clear, rooms, tid, uid)      # usually none: one small query, no second connection

@event.listens_for(Session, "before_flush")
def _left(session, ctx, instances):
    """Every way out of a Hood: leaving, kicked, banned, removed by staff."""
    for m in session.deleted:
        if isinstance(m, M.TownMember): _later(session, m.town_id, m.user_id)

@event.listens_for(M.Town.suspended, "set")
def _suspended(t, value, old, initiator):
    if value and (s := object_session(t)): _later(s, t.id)
