"""ENT-6 / #97 Glow Live on a self-hosted LiveKit-class SFU (owner decision EM-13-076: open-source, our own AWS).

The API never carries video. It decides who may broadcast or watch, signs short-lived room tokens for the media server,
keeps the live list, comments and peak viewers, and lets the host or a moderator end a broadcast (emergency stop closes
the room on the media server too). It extends the existing `live_events` table (upcoming lives) instead of a new one.

- Hosts: adults, not restricted, Glow only. Audience: everyone or followers. Blocked people can't join or comment.
- Tokens: HS256 JWT in LiveKit's access-token format (iss = API key, sub = identity, video grant), 2 h max.
- Media server keys live in Admin → Plugs → "livekit" (url, apiKey, apiSecret). Without them the API says so (503);
  it never pretends a broadcast is live.
- Switch: the existing screens.Live (middleware, off by default) — no second switch.
Replay: the host posts their own recording of an ended live as a Flick (no server recording). Not here yet: gifts during a live."""
import time
from typing import Literal
import jwt
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import String, Text, BigInteger, ForeignKey, Index, select
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .models import now_ms, nid
from .security import current_user, audit
from .ratelimit import write_limit
from .perms import perm

router = APIRouter()
MOD = perm("moderation")
TOKEN_TTL = 2 * 3600


class LiveComment(Base):
    __tablename__ = "live_comments"
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=lambda: nid("lc"))
    live_id: Mapped[str] = mapped_column(ForeignKey("live_events.id", ondelete="CASCADE"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    text: Mapped[str] = mapped_column(Text); at: Mapped[int] = mapped_column(BigInteger, default=now_ms)
    __table_args__ = (Index("ix_live_comments_live_at", "live_id", "at"),)


def _on(db: Session, u: M.User):
    """The existing screens.Live switch (middleware SCREEN_AREAS) already refuses /live/* when off; nothing more here."""

def _server(db: Session) -> dict:
    from .routes_integrations import get_config
    cfg = get_config(db, "livekit")
    if not cfg: raise HTTPException(503, "Live needs the media server, which isn't set up yet")
    return cfg

def room_token(cfg: dict, room: str, identity: str, name: str, publish: bool, admin: bool = False, ttl: int = TOKEN_TTL) -> str:
    now = int(time.time())
    grant = {"room": room, "roomJoin": True, "canSubscribe": True, "canPublish": publish, "canPublishData": True}
    if admin: grant = {"room": room, "roomAdmin": True, "roomCreate": True}
    return jwt.encode({"iss": cfg["apiKey"], "sub": identity, "name": name, "nbf": now, "exp": now + ttl, "video": grant}, cfg["apiSecret"], "HS256")

def _http_base(url: str) -> str: return url.replace("wss://", "https://").replace("ws://", "http://").rstrip("/")

def close_room(cfg: dict, room: str) -> bool:
    """RoomService.DeleteRoom on the media server: everyone is disconnected. Returns False if the server didn't answer."""
    import httpx
    try:
        r = httpx.post(f"{_http_base(cfg['url'])}/twirp/livekit.RoomService/DeleteRoom", json={"room": room}, timeout=5,
                       headers={"Authorization": f"Bearer {room_token(cfg, room, 'vibeloop-api', 'VibeLoop', False, admin=True, ttl=60)}"})
        return r.status_code < 300
    except httpx.HTTPError:
        return False

def _live_json(v: M.LiveEvent, host: M.User | None = None) -> dict:
    return {"id": v.id, "title": v.title, "hostId": v.author_id, **({"host": {"handle": host.handle, "name": host.name}} if host else {}),
            "status": v.status, "audience": v.audience, "startedAt": v.started_at, "endedAt": v.ended_at, "peakViewers": v.peak_viewers, "at": v.at}

def _get(db: Session, lid: str) -> M.LiveEvent:
    v = db.get(M.LiveEvent, lid)
    if not v or not v.room: raise HTTPException(404, "Live not found")
    return v

def _may_watch(db: Session, v: M.LiveEvent, u: M.User):
    from .v2common import blocked_between
    if v.author_id != u.id and blocked_between(db, u.id, v.author_id): raise HTTPException(404, "Live not found")
    if v.audience == "followers" and v.author_id != u.id and not db.get(M.Edge, (u.id, "follow", v.author_id)):
        raise HTTPException(403, "This live is for followers")


class StartIn(BaseModel):
    title: str = Field(min_length=3, max_length=120); audience: Literal["everyone", "followers"] = "everyone"

@router.post("/live")
def start(b: StartIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    _on(db, u)
    if (u.profile or {}).get("teen"): raise HTTPException(403, "Going live is for adults")
    from .routes_trust import assert_not_restricted
    assert_not_restricted(u); cfg = _server(db)
    if db.scalar(select(M.LiveEvent.id).where(M.LiveEvent.author_id == u.id, M.LiveEvent.status == "live")): raise HTTPException(409, "You're already live")
    v = M.LiveEvent(id=nid("lv"), author_id=u.id, title=b.title.strip(), at=now_ms(), hue=(u.hue or 200), status="live", audience=b.audience, started_at=now_ms())
    v.room = f"live_{v.id}"; db.add(v); db.flush(); audit(db, u.handle, "live.start", v.id); db.commit()
    return {**_live_json(v), "url": cfg["url"], "token": room_token(cfg, v.room, u.id, u.name, publish=True)}

@router.get("/live")
def live_now(limit: int = Query(30, ge=1, le=100), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    rows = db.scalars(select(M.LiveEvent).where(M.LiveEvent.status == "live").order_by(M.LiveEvent.started_at.desc()).limit(limit)).all()
    hosts = {h.id: h for h in db.scalars(select(M.User).where(M.User.id.in_([v.author_id for v in rows] or [""])))}
    out = []
    for v in rows:
        try: _may_watch(db, v, u)
        except HTTPException: continue
        out.append(_live_json(v, hosts.get(v.author_id)))
    return out

class JoinIn(BaseModel): viewers: int | None = Field(default=None, ge=0, le=10_000_000)

@router.post("/live/{lid}/join")
def join(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); v = _get(db, lid)
    if v.status != "live": raise HTTPException(410, "This live has ended")
    _may_watch(db, v, u); cfg = _server(db)
    return {**_live_json(v, db.get(M.User, v.author_id)), "url": cfg["url"], "token": room_token(cfg, v.room, u.id, u.name, publish=(u.id == v.author_id))}

@router.post("/live/{lid}/viewers")
def report_viewers(lid: str, b: JoinIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The host's app reports the participant count it sees; only the peak is kept (an operational number, not a payout basis)."""
    _on(db, u); v = _get(db, lid)
    if v.author_id != u.id: raise HTTPException(403, "Only the host can report viewers")
    if b.viewers is not None and b.viewers > (v.peak_viewers or 0): v.peak_viewers = b.viewers; db.commit()
    return {"peakViewers": v.peak_viewers}

class CommentIn(BaseModel): text: str = Field(min_length=1, max_length=300)

@router.post("/live/{lid}/comments")
def comment(lid: str, b: CommentIn, u: M.User = Depends(write_limit("comment")), db: Session = Depends(get_db)):
    _on(db, u); v = _get(db, lid)
    if v.status != "live": raise HTTPException(410, "This live has ended")
    _may_watch(db, v, u)
    from .routes_trust import assert_not_restricted
    assert_not_restricted(u)
    c = LiveComment(live_id=v.id, user_id=u.id, text=b.text.strip()); db.add(c); db.commit()
    return {"id": c.id, "text": c.text, "by": u.handle, "at": c.at}

@router.get("/live/{lid}/comments")
def comments(lid: str, after: int = Query(0, ge=0), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); v = _get(db, lid); _may_watch(db, v, u)
    rows = db.execute(select(LiveComment, M.User.handle).join(M.User, M.User.id == LiveComment.user_id)
                      .where(LiveComment.live_id == v.id, LiveComment.at > after).order_by(LiveComment.at).limit(200)).all()
    from .v2common import blocked_between
    return [{"id": c.id, "text": c.text, "by": h, "at": c.at} for c, h in rows if not blocked_between(db, u.id, c.user_id)]

def _finish(db: Session, v: M.LiveEvent, status: str) -> bool:
    v.status = status; v.ended_at = now_ms()
    from .routes_integrations import get_config
    cfg = get_config(db, "livekit")
    return close_room(cfg, v.room) if cfg else False

@router.post("/live/{lid}/end")
def end(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); v = _get(db, lid)
    if v.author_id != u.id: raise HTTPException(403, "Only the host can end this live")
    if v.status != "live": return _live_json(v)
    closed = _finish(db, v, "ended"); audit(db, u.handle, "live.end", v.id); db.commit()
    return {**_live_json(v), "roomClosed": closed}

class StopIn(BaseModel): reason: str = Field(min_length=5, max_length=300)

@router.post("/admin/live/{lid}/stop")
def emergency_stop(lid: str, b: StopIn, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    """Moderator emergency stop: ends the broadcast and closes the media room; the host is told why."""
    v = _get(db, lid)
    if v.status != "live": raise HTTPException(409, "This live isn't running")
    closed = _finish(db, v, "stopped")
    db.add(M.Notice(user_id=v.author_id, kind="safety", title="Your live was stopped", body=b.reason.strip(), route="Account"))
    audit(db, a.handle, "live.stop", f"{v.id} {b.reason[:120]}"); db.commit()
    return {**_live_json(v), "roomClosed": closed}

@router.get("/admin/live")
def admin_live(status: Literal["live", "ended", "stopped"] = "live", a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    rows = db.scalars(select(M.LiveEvent).where(M.LiveEvent.status == status, M.LiveEvent.room.is_not(None)).order_by(M.LiveEvent.at.desc()).limit(200))
    return [_live_json(v) for v in rows]


# ---------- EM-13-078 live reactions ----------
# Viewers tap one of a fixed set; the server keeps running totals per live (one row, atomic upsert) and limits each
# person to REACT_LIMIT taps per REACT_WINDOW s so a stream can't be flooded. The app animates taps locally and
# polls totals; the host's room sees them over the media server's data channel. No per-tap rows are stored.
REACTIONS = ("heart", "fire", "laugh", "clap", "wow")
REACT_LIMIT, REACT_WINDOW = 20, 10

class ReactIn(BaseModel): key: Literal[REACTIONS]  # type: ignore[valid-type]

@router.post("/live/{lid}/reactions")
def react(lid: str, b: ReactIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .ratelimit import limiter, _deny
    from sqlalchemy.dialects.postgresql import insert
    v = _get(db, lid)
    if v.status != "live": raise HTTPException(410, "This live has ended")
    _may_watch(db, v, u)
    if (r := limiter.hit(f"live:react:{lid}:{u.id}", REACT_LIMIT, REACT_WINDOW)): _deny(r)
    db.execute(insert(M.KV).values(ns="live_react", key=lid, value={}).on_conflict_do_nothing())
    row = db.execute(select(M.KV).where(M.KV.ns == "live_react", M.KV.key == lid).with_for_update()).scalar_one()
    totals = dict(row.value or {}); totals[b.key] = int(totals.get(b.key, 0)) + 1; row.value = totals; db.commit()
    return {"totals": {k: int(totals.get(k, 0)) for k in REACTIONS}}

@router.get("/live/{lid}/reactions")
def reaction_totals(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    v = _get(db, lid); _may_watch(db, v, u)
    row = db.get(M.KV, ("live_react", lid)); t = (row.value if row else None) or {}
    return {"totals": {k: int(t.get(k, 0)) for k in REACTIONS}}


# ---------- EM-13-085 live replay ----------
# The server does not record lives (no egress: viewers were never told a recording is made). The host may publish their
# own recording of an ended live as a Flick: their uploaded video, through the normal Drop checks (length limit, lens,
# restrictions, render). A live the moderators stopped can't get a replay. Followers-only lives replay to the circle.
class ReplayIn(BaseModel): mediaUrl: str = Field(max_length=120, pattern=r"^/media/[\w.-]+$")

@router.post("/live/{lid}/replay")
def publish_replay(lid: str, b: ReplayIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .main import PostIn, create_post
    v = _get(db, lid)
    if v.author_id != u.id: raise HTTPException(403, "Only the host can post a replay")
    if v.status == "stopped": raise HTTPException(409, "This live was stopped by moderators, so it can't be replayed")
    if v.status != "ended": raise HTTPException(409, "End the live first")
    if (row := db.get(M.KV, ("live_replay", lid))): return {"postId": row.value["postId"]}
    mf = db.get(M.MediaFile, b.mediaUrl.split("/")[-1].split(".")[0])
    if not mf or mf.owner_id != u.id or mf.kind != "video": raise HTTPException(400, "Upload your recording of the live as a video first")
    p = create_post(PostIn(kind="motion", text=f"Live replay · {v.title}", mediaUrl=b.mediaUrl, audience="public" if v.audience == "everyone" else "circle"), u, db)
    db.add(M.KV(ns="live_replay", key=lid, value={"postId": p["id"]})); db.commit()
    return {"postId": p["id"]}

@router.get("/live/{lid}/replay")
def get_replay(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    v = _get(db, lid); _may_watch(db, v, u)
    row = db.get(M.KV, ("live_replay", lid)); return {"postId": row.value["postId"] if row else None}
