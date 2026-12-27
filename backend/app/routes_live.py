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
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import String, Text, BigInteger, ForeignKey, Index, case, delete, func, or_, select
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as M
from .models import now_ms, nid
from .security import current_user, audit
from .ratelimit import write_limit
from .perms import perm
from . import hood_rooms as HR

router = APIRouter()
MOD = perm("moderation")
TOKEN_TTL = 10 * 60      # checked only when connecting; the media server renews it for connected people. Short: somebody who was removed could come back with theirs until it ends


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
    if not cfg: raise HTTPException(503, "Live isn't available yet")
    return cfg

AUDIO_PREFIX = "liveaudio_"   # SOC-098: an audio room is a live whose room name has this prefix (no new column)
MEDIA_NS = "lk_room"          # several media servers (27 Dec): room -> the one it lives on

def media_urls(cfg: dict) -> list[str]:
    """The media servers staff entered: `urls` (comma-separated or a list) when there are several, else the one `url`."""
    raw = cfg.get("urls") or ""
    parts = [u.strip() for u in (raw.split(",") if isinstance(raw, str) else raw) if isinstance(u, str) and u.strip()]
    return parts or [cfg["url"]]

def media_url(db: Session, cfg: dict, room: str) -> str:
    """Several API hosts, several media servers: a room lives on ONE media server. The first token pins the room to a server (kv, shared
    by every host; the same hash on every host, so two hosts pinning at once agree), every later token, kick and close follow the pin,
    whichever host answers. A pinned server that staff removed from the list: the room is pinned again (people there join afresh)."""
    urls = media_urls(cfg)
    if len(urls) == 1: return urls[0]
    row = db.get(M.KV, (MEDIA_NS, room)); got = (row.value or {}).get("url") if row else None
    if got in urls: return got
    import hashlib
    from .kvutil import kv_put
    pick = urls[int(hashlib.sha256(room.encode()).hexdigest(), 16) % len(urls)]
    kv_put(db, MEDIA_NS, room, {"url": pick, "at": M.now_ms()}); return pick

def at(cfg: dict, url: str | None) -> dict:
    """The config as seen from the room's own media server (close_room / remove_participant keep their old form: cfg, room)."""
    return {**cfg, "url": url} if url else cfg

def forget_media(db: Session, room: str) -> None:
    """The room is closed: its pin goes (a new room of the same name may land elsewhere)."""
    db.execute(delete(M.KV).where(M.KV.ns == MEDIA_NS, M.KV.key == room))

def room_token(cfg: dict, room: str, identity: str, name: str, publish: bool, admin: bool = False, ttl: int = TOKEN_TTL,
               sources: list[str] | None = None) -> str:
    """One signer for every media-server token (Glow Live, audio rooms, group call rooms). `sources` limits what a
    publisher may send (LiveKit canPublishSources: camera, microphone, screen_share, screen_share_audio)."""
    now = int(time.time())
    grant = {"room": room, "roomJoin": True, "canSubscribe": True, "canPublish": publish, "canPublishData": True}
    if publish and room.startswith(AUDIO_PREFIX): grant["canPublishSources"] = ["microphone"]   # SOC-098 audio room: no camera
    if publish and sources is not None:
        bad = set(sources) - {"camera", "microphone", "screen_share", "screen_share_audio"}
        if bad: raise ValueError(f"unknown media sources {sorted(bad)}")
        allowed = set(grant.get("canPublishSources") or sources)
        grant["canPublishSources"] = [x for x in sources if x in allowed]   # an audio room never gains a camera
    if admin: grant = {"room": room, "roomAdmin": True, "roomCreate": True}
    return jwt.encode({"iss": cfg["apiKey"], "sub": identity, "name": name, "nbf": now, "exp": now + ttl, "video": grant}, cfg["apiSecret"], "HS256")

def _http_base(url: str) -> str:
    """Our own media server may sit on the private network; never this machine or the metadata address (R162)."""
    from .safe_links import outbound_problem
    if outbound_problem(url, private_ok=True): raise __import__("httpx").HTTPError("LiveKit URL points at this machine or the metadata address")
    return url.replace("wss://", "https://").replace("ws://", "http://").rstrip("/")

def close_room(cfg: dict, room: str) -> bool:
    """RoomService.DeleteRoom on the media server: everyone is disconnected. Returns False if the server didn't answer. cfg: at(cfg, media_url(...)) with several servers."""
    import httpx
    try:
        r = httpx.post(f"{_http_base(cfg['url'])}/twirp/livekit.RoomService/DeleteRoom", json={"room": room}, timeout=5,
                       headers={"Authorization": f"Bearer {room_token(cfg, room, 'vibeloop-api', 'LoopVib', False, admin=True, ttl=60)}"})
        return r.status_code < 300
    except httpx.HTTPError:
        return False

def _live_json(v: M.LiveEvent, host: M.User | None = None) -> dict:
    return {"id": v.id, "title": v.title, "hostId": v.author_id, **({"host": {"handle": host.handle, "name": host.name}} if host else {}),
            "status": v.status, "audience": v.audience, "startedAt": v.started_at, "endedAt": v.ended_at, "peakViewers": v.peak_viewers, "at": v.at,
            "mode": "audio" if (v.room or "").startswith(AUDIO_PREFIX) else "video"}

def _get(db: Session, lid: str, lock: bool = False) -> M.LiveEvent:
    v = db.get(M.LiveEvent, lid, with_for_update=lock, populate_existing=lock)
    if not v or not v.room: raise HTTPException(404, "Live not found")
    return v

def _may_watch(db: Session, v: M.LiveEvent, u: M.User):
    from .v2common import blocked_between
    from .leaving import gone_for
    if v.author_id != u.id and (blocked_between(db, u.id, v.author_id) or gone_for(u, db.get(M.User, v.author_id))): raise HTTPException(404, "Live not found")
    if v.audience == HR.HOOD and not HR.inside(db, v, u): raise HTTPException(404, "Live not found")
    if v.audience == "followers" and v.author_id != u.id and not db.get(M.Edge, (u.id, "follow", v.author_id)):
        raise HTTPException(403, "This live is for followers")
    if v.author_id != u.id and u.id in _mod(db, v.id).get("removed", []): raise HTTPException(403, "The host removed you from this live")

def _mod(db: Session, lid: str) -> dict:
    row = db.get(M.KV, ("live_mod", lid)); return dict(row.value or {}) if row else {}


HOST_GONE_MS = 3 * 60_000      # the host's app says every 15 s that it is there
HOST_SILENT_MS = 6 * 3600_000      # an older phone app never says it

def one_live(db: Session, u: M.User) -> None:
    from sqlalchemy import text
    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"), {"k": f"live:{u.id}"})      # a double tap starts one
    if db.scalar(select(M.LiveEvent.id).where(M.LiveEvent.author_id == u.id, M.LiveEvent.status == "live")): raise HTTPException(409, "You're already live. Open it from the list of lives to go on or to end it.")

def sweep(db: Session) -> int:
    """The host's phone died or lost the network: without this the live stayed "live" for ever, and the host could not start another."""
    n, now = 0, now_ms()
    for lid in db.scalars(select(M.LiveEvent.id).where(M.LiveEvent.status == "live", M.LiveEvent.room.is_not(None), M.LiveEvent.started_at < now - HOST_GONE_MS).order_by(M.LiveEvent.started_at).limit(2000)).all():
        b = db.get(M.KV, ("live_beat", lid))
        if b and int((b.value or {}).get("at") or 0) >= now - HOST_GONE_MS: continue
        if not b and db.get(M.LiveEvent, lid).started_at > now - HOST_SILENT_MS: continue
        v = _get(db, lid, lock=True); ours = v.status == "live"
        if ours:
            _finish(db, v, "ended"); n += 1; audit(db, "system", "live.host_gone", lid)
            db.add(M.Notice(user_id=v.author_id, kind="live", title="Your live has ended", body="The connection to your phone was lost for a few minutes.", route="LiveRoom", params={"id": lid}))
        db.commit()
        if ours: _close(db, v.room)
    return n

class StartIn(BaseModel):
    title: str = Field(min_length=3, max_length=120); audience: Literal["everyone", "followers"] = "everyone"
    mode: Literal["video", "audio"] = "video"   # SOC-098 Audio Room: voice only, the host's token can't publish camera
    townId: str | None = Field(default=None, max_length=40)      # an audio room for this Hood's members (hood_rooms.py)

@router.post("/live")
def start(b: StartIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .v2common import publishing_open; publishing_open(db)
    _on(db, u)
    from .adult import need_adult; need_adult(u, "Going live is for adults")
    from .routes_trust import assert_not_restricted
    assert_not_restricted(u)
    if b.townId: HR.may_start(db, u, b.townId); b.mode = "audio"
    cfg = _server(db)
    one_live(db, u)
    v = M.LiveEvent(id=nid("lv"), author_id=u.id, title=b.title.strip(), at=now_ms(), hue=(u.hue or 200), status="live", audience=HR.HOOD if b.townId else b.audience, started_at=now_ms())
    v.room = f"{AUDIO_PREFIX if b.mode == 'audio' else 'live_'}{v.id}"; db.add(v)
    if b.townId: db.add(M.KV(ns=HR.NS, key=v.id, value={"town": b.townId}))
    db.flush(); audit(db, u.handle, "live.start", v.id); db.commit()
    return {**_live_json(v), "url": media_url(db, cfg, v.room), "token": room_token(cfg, v.room, u.id, u.name, publish=True)}

@router.get("/live")
def live_now(limit: int = Query(30, ge=1, le=100), town: str | None = Query(default=None, max_length=40), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    which = M.LiveEvent.id.in_(HR.running(town)) if town else M.LiveEvent.audience != HR.HOOD      # a Hood's rooms are listed in the Hood only
    rows = db.scalars(select(M.LiveEvent).where(M.LiveEvent.status == "live", which).order_by(M.LiveEvent.started_at.desc()).limit(limit)).all()
    hosts = {h.id: h for h in db.scalars(select(M.User).where(M.User.id.in_([v.author_id for v in rows] or [""])))}
    out = []
    for v in rows:
        try: _may_watch(db, v, u)
        except HTTPException: continue
        out.append(_live_json(v, hosts.get(v.author_id)))
    return out

class JoinIn(BaseModel): viewers: int | None = Field(default=None, ge=0, le=10_000_000)

@router.post("/live/{lid}/join")
def join(lid: str, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); v = _get(db, lid)
    if v.status != "live": raise HTTPException(410, "This live has ended")
    _may_watch(db, v, u)
    from .live_tickets import need_ticket; need_ticket(db, v, u, _mod(db, v.id).get("guests", []))      # L1659 a ticketed live
    from .view_quality import live_beat; from .ratelimit import client_ip; live_beat(db, v, u, _mod(db, v.id).get("guests", []), client_ip(req))      # the app asks again every 30 s; qualifiedViews (OFF)
    cfg = _server(db)
    return {**_live_json(v, db.get(M.User, v.author_id)), "url": media_url(db, cfg, v.room), "token": room_token(cfg, v.room, u.id, u.name, publish=(u.id == v.author_id or u.id in _mod(db, v.id).get("guests", []))),
            "guest": u.id in _mod(db, v.id).get("guests", [])}

@router.post("/live/{lid}/viewers")
def report_viewers(lid: str, b: JoinIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The host's app reports the participant count it sees; only the peak is kept (an operational number, not a payout basis)."""
    _on(db, u); v = _get(db, lid)
    if v.author_id != u.id: raise HTTPException(403, "Only the host can report viewers")
    if b.viewers is not None and b.viewers > (v.peak_viewers or 0): v.peak_viewers = b.viewers
    if v.status == "live":
        from .kvutil import kv_put
        kv_put(db, "live_beat", v.id, {"at": now_ms()})
    db.commit(); return {"peakViewers": v.peak_viewers, "status": v.status}      # the host hears here that staff stopped it

class CommentIn(BaseModel): text: str = Field(min_length=1, max_length=300)

@router.post("/live/{lid}/comments")
def comment(lid: str, b: CommentIn, u: M.User = Depends(write_limit("comment")), db: Session = Depends(get_db)):
    from .v2common import publishing_open; publishing_open(db)
    _on(db, u); v = _get(db, lid)
    if v.status != "live": raise HTTPException(410, "This live has ended")
    _may_watch(db, v, u)
    from .routes_trust import assert_not_restricted
    assert_not_restricted(u)
    low = b.text.lower()
    if u.id != v.author_id and any(w in low for w in _mod(db, v.id).get("words", [])): raise HTTPException(400, "This comment uses a word the host has filtered")
    if (wait := int(_mod(db, v.id).get("slow") or 0)) and not _can_moderate(db, v, u):      # features.liveHearts (OFF): the host slowed the comments down
        last = db.scalar(select(LiveComment.at).where(LiveComment.live_id == v.id, LiveComment.user_id == u.id).order_by(LiveComment.at.desc()).limit(1))
        if last and (more := wait * 1000 - (now_ms() - last)) > 0: raise HTTPException(429, f"Slow mode: write again in {-(-more // 1000)} s")
    c = LiveComment(live_id=v.id, user_id=u.id, text=b.text.strip()); db.add(c); db.commit()
    return {"id": c.id, "text": c.text, "by": u.handle, "at": c.at, "mine": True}

_PUSHY = __import__("re").compile(r"https?://|www\.|\b(?:buy|get|free|cheap)\s+(?:\w+\s+)?(?:views|likes|followers|subs(?:cribers)?|coins)\b|\bfollow\s+(?:me|back|4\s*follow|for\s*follow)\b|\b(?:dm|message)\s+me\s+(?:for|to)\b", 2)

def _spam(db: Session, lid: str, rows: list, after: int) -> set:
    """Comments that push something, and the same words again and again from one person (counted over the last five minutes too)."""
    out, seen = set(), {}
    if rows and after:
        for uid, text in db.execute(select(LiveComment.user_id, LiveComment.text).where(LiveComment.live_id == lid, LiveComment.at <= after, LiveComment.at > after - 300_000, LiveComment.user_id.in_({c.user_id for c, _ in rows}))):
            k = (uid, " ".join(text.lower().split())); seen[k] = seen.get(k, 0) + 1
    for c, _ in rows:
        words = " ".join(c.text.lower().split()); k = (c.user_id, words); seen[k] = seen.get(k, 0) + 1
        if _PUSHY.search(words) or seen[k] > 2: out.add(c.id)
    return out

@router.get("/live/{lid}/comments")
def comments(lid: str, after: int = Query(0, ge=0), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); v = _get(db, lid); _may_watch(db, v, u)
    rows = db.execute(select(LiveComment, M.User.handle).join(M.User, M.User.id == LiveComment.user_id)
                      .where(LiveComment.live_id == v.id, LiveComment.at > after).order_by(LiveComment.at).limit(200)).all()
    from .leaving import Leaving
    from .v2common import blocked_between
    away = Leaving(db, but=u.id).load(c.user_id for c, _ in rows); spam = _spam(db, v.id, rows, after) if _mod(db, v.id).get("clean") else set()      # who wrote it still sees it
    rows = [(c, h) for c, h in rows if c.id not in spam or c.user_id == u.id]
    return [{"id": c.id, "text": c.text, "by": h, "at": c.at, "mine": c.user_id == u.id} for c, h in rows if c.user_id not in away and not blocked_between(db, u.id, c.user_id)]

def _finish(db: Session, v: M.LiveEvent, status: str) -> None:
    """The caller saves, then closes the room (_close)."""
    v.status = status; v.ended_at = now_ms()
    if beat := db.get(M.KV, ("live_beat", v.id)): db.delete(beat)
    if v.audience == HR.HOOD and (r := db.get(M.KV, (HR.NS, v.id))): db.delete(r)

def _close(db: Session, room: str) -> bool:
    """After it is saved: nothing is held while the media server answers."""
    from .routes_integrations import get_config
    cfg = get_config(db, "livekit"); url = media_url(db, cfg, room) if cfg else None; forget_media(db, room); db.commit()
    return close_room(at(cfg, url), room) if cfg else False

def drop_person(db: Session, room: str, uid: str) -> None:
    """After it is saved, like _close."""
    cfg = _server(db); url = media_url(db, cfg, room); db.commit(); remove_participant(at(cfg, url), room, uid)

@router.post("/live/{lid}/end")
def end(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); v = _get(db, lid, lock=True)      # a stop by staff at the same moment stays a stop
    if v.author_id != u.id and not HR.staff(db, v, u.id): raise HTTPException(403, "Only the host can end this live")
    if v.status != "live": return _live_json(v)
    _finish(db, v, "ended"); audit(db, u.handle, "live.end", v.id); db.commit(); closed = _close(db, v.room)
    return {**_live_json(v), "roomClosed": closed}

class StopIn(BaseModel): reason: str = Field(min_length=5, max_length=300)

@router.post("/admin/live/{lid}/stop")
def emergency_stop(lid: str, b: StopIn, a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    """Moderator emergency stop: ends the broadcast and closes the media room; the host is told why."""
    v = _get(db, lid, lock=True)
    if v.status != "live": raise HTTPException(409, "This live isn't running")
    _finish(db, v, "stopped")
    db.add(M.Notice(user_id=v.author_id, kind="safety", title="Your live was stopped", body=b.reason.strip(), route="AccountStanding"))
    audit(db, a.handle, "live.stop", f"{v.id} {b.reason[:120]}"); db.commit(); closed = _close(db, v.room)
    return {**_live_json(v), "roomClosed": closed}

@router.get("/admin/live")
def admin_live(status: Literal["live", "ended", "stopped"] = "live", a: M.User = Depends(MOD), db: Session = Depends(get_db)):
    reported = select(M.Ticket.id).where(M.Ticket.target_type == "user", M.Ticket.target_id == M.LiveEvent.author_id, M.Ticket.status.not_in(("closed", "actioned"))).exists()
    flagged = select(M.SpamFlag.id).where(M.SpamFlag.user_id == M.LiveEvent.author_id, M.SpamFlag.status == "open").exists()
    first = [case((or_(reported, flagged), 0), else_=1)] if status == "live" else []  # with more than 200 running, a reported host is never cut off
    rows = db.scalars(select(M.LiveEvent).where(M.LiveEvent.status == status, M.LiveEvent.room.is_not(None)).order_by(*first, M.LiveEvent.at.desc()).limit(200)).all()
    ids = [v.author_id for v in rows]; hosts = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(ids)))}
    if status != "live": return [_live_json(v, hosts.get(v.author_id)) for v in rows]
    why = _look_first(db, hosts)
    return sorted(({**_live_json(v, hosts.get(v.author_id)), "reasons": why.get(v.author_id, [])} for v in rows), key=lambda x: (-len(x["reasons"]), -x["peakViewers"]))

def _look_first(db: Session, hosts: dict[str, M.User]) -> dict[str, list[str]]:
    """R71: why staff should look at somebody's stream before the others. Plain facts, no hidden score, and nothing is stopped by them."""
    from .routes_trust import st
    t, ids = now_ms(), list(hosts); week = 7 * 86_400_000
    def count(col, *where): return dict(db.execute(select(col, func.count()).where(col.in_(ids), *where).group_by(col)).all())
    reports = count(M.Ticket.target_id, M.Ticket.target_type == "user", M.Ticket.status.not_in(("closed", "actioned")))
    spam = count(M.SpamFlag.user_id, M.SpamFlag.status == "open"); before = count(M.LiveEvent.author_id, M.LiveEvent.status == "stopped")
    return {i: [w for w, yes in ((f"{reports.get(i)} open reports about the host", reports.get(i)), (f"stopped by staff before ({before.get(i)})", before.get(i)), ("open spam or fraud flag", spam.get(i)),
                                 ("account is under 7 days old", t - (u.created_at or 0) < week), ("account is restricted", (st(u).get("restrictedUntil") or 0) > t)) if yes] for i, u in hosts.items()}


# ---------- EM-13-078 live reactions ----------
# Viewers tap one of a fixed set; the server keeps running totals per live (one row, atomic upsert) and limits each
# person to REACT_LIMIT taps per REACT_WINDOW s so a stream can't be flooded. The app animates taps locally and
# polls totals; the host's room sees them over the media server's data channel. No per-tap rows are stored.
REACTIONS = ("heart", "fire", "laugh", "clap", "wow")
REACT_LIMIT, REACT_WINDOW = 20, 10

class ReactIn(BaseModel):
    key: Literal[REACTIONS]  # type: ignore[valid-type]
    n: int = Field(default=1, ge=1, le=20)      # features.liveHearts (OFF): fast taps are sent together, at most every two seconds

@router.post("/live/{lid}/reactions")
def react(lid: str, b: ReactIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .ratelimit import limiter, _deny
    from .realtime import feature
    from sqlalchemy.dialects.postgresql import insert
    v = _get(db, lid)
    if v.status != "live": raise HTTPException(410, "This live has ended")
    _may_watch(db, v, u)
    n = b.n if b.n > 1 and feature(db, u, "liveHearts") else 1
    if (r := limiter.hit(f"live:react{'s' if n > 1 else ''}:{lid}:{u.id}", 6 if n > 1 else REACT_LIMIT, REACT_WINDOW)): _deny(r)
    db.execute(insert(M.KV).values(ns="live_react", key=lid, value={}).on_conflict_do_nothing())
    row = db.execute(select(M.KV).where(M.KV.ns == "live_react", M.KV.key == lid).with_for_update()).scalar_one()
    totals = dict(row.value or {}); totals[b.key] = int(totals.get(b.key, 0)) + n; row.value = totals; db.commit()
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
    if v.audience == HR.HOOD: raise HTTPException(409, "A Hood's room can't be replayed")      # a replay is seen outside the Hood
    if v.status == "stopped": raise HTTPException(409, "This live was stopped by moderators, so it can't be replayed")
    if v.status != "ended": raise HTTPException(409, "End the live first")
    if (row := db.get(M.KV, ("live_replay", lid))): return {"postId": row.value["postId"]}
    mf = db.get(M.MediaFile, b.mediaUrl.split("/")[-1].split(".")[0])
    if not mf or mf.owner_id != u.id or mf.kind != "video": raise HTTPException(400, "Upload your recording of the live as a video first")
    p = create_post(PostIn(id=f"rp_{lid}"[:40], kind="motion", text=f"Live replay · {v.title}", mediaUrl=b.mediaUrl, audience="public" if v.audience == "everyone" else "circle"), u, db)
    from .kvutil import kv_put
    kv_put(db, "live_replay", lid, {"postId": p["id"]}); db.commit()      # tapped twice: the same post
    return {"postId": p["id"]}

@router.get("/live/{lid}/replay")
def get_replay(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    v = _get(db, lid); _may_watch(db, v, u)
    row = db.get(M.KV, ("live_replay", lid)); return {"postId": row.value["postId"] if row else None}


# ---------- SOC-095 live questions + SOC-096 live vote ----------
# Kept in one KV row per live (atomic upsert + row lock, like reactions); no new tables. Ended lives keep them read-only.
Q_MAX, Q_LIMIT, Q_WINDOW = 200, 3, 60

def _state(db: Session, ns: str, lid: str) -> M.KV:
    from sqlalchemy.dialects.postgresql import insert
    db.execute(insert(M.KV).values(ns=ns, key=lid, value={}).on_conflict_do_nothing())
    return db.execute(select(M.KV).where(M.KV.ns == ns, M.KV.key == lid).with_for_update()).scalar_one()

def _live_only(v: M.LiveEvent):
    if v.status != "live": raise HTTPException(410, "This live has ended")

def _q_blocked(items: list, uid: str, db: Session) -> set:
    """Askers with a block between them and this viewer, either way (owner, 29 Nov 2026). One query for the list."""
    ids = {q["by"] for q in items if not q.get("hidden")} - {uid}
    if not ids: return set()
    return {b if a == uid else a for a, b in db.execute(select(M.Edge.user_id, M.Edge.target).where(M.Edge.kind == "block",
            ((M.Edge.user_id == uid) & M.Edge.target.in_(ids)) | ((M.Edge.target == uid) & M.Edge.user_id.in_(ids))))}

def _q_out(items: list, uid: str, db: Session | None = None, mod: bool = False) -> list:
    """No raw user ids go out: each question carries the asker's public handle/name (or nothing if they're gone)."""
    from .leaving import Leaving
    away = Leaving(db, but=uid).load(q.get("by") for q in items) if db is not None else set()
    shown = [q for q in items if not q.get("hidden") and q.get("by") not in away]
    off = _q_blocked(shown, uid, db) if db is not None else set()
    if not mod: shown = [q for q in shown if q["by"] not in off]   # the host and live moderators keep the text, to moderate it, but no name
    people = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(({q["by"] for q in shown} - off) or {""})))} if db is not None else {}
    who = lambda i: ({"handle": people[i].handle, "name": people[i].name} if i in people else None)
    rows = [{"id": q["id"], "text": q["text"], "author": who(q["by"]), "votes": len(q["up"]), "mine": q["by"] == uid, "upvoted": uid in q["up"],
             "answered": q["answered"], "at": q["at"]} for q in shown]
    return sorted(rows, key=lambda q: (q["answered"], -q["votes"], q["at"]))

class QuestionIn(BaseModel): text: str = Field(min_length=3, max_length=200)

@router.post("/live/{lid}/questions")
def ask(lid: str, b: QuestionIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .ratelimit import limiter, _deny
    v = _get(db, lid); _live_only(v); _may_watch(db, v, u)
    if v.author_id == u.id: raise HTTPException(400, "Hosts answer questions, they don't ask them")
    if (r := limiter.hit(f"live:q:{lid}:{u.id}", Q_LIMIT, Q_WINDOW)): _deny(r)
    row = _state(db, "live_q", lid); items = list((row.value or {}).get("items", []))
    if len(items) >= Q_MAX: raise HTTPException(409, "This live has all the questions it can take")
    items.append({"id": nid("lq"), "text": b.text.strip(), "by": u.id, "up": [], "answered": False, "at": now_ms()})
    row.value = {"items": items}; db.commit(); return _q_out(items, u.id, db, _can_moderate(db, v, u))

@router.get("/live/{lid}/questions")
def questions(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    v = _get(db, lid); _may_watch(db, v, u)
    row = db.get(M.KV, ("live_q", lid)); return _q_out(((row.value or {}).get("items", []) if row else []), u.id, db, _can_moderate(db, v, u))

def _q_edit(db: Session, lid: str, qid: str, fn):
    row = _state(db, "live_q", lid); items = [dict(q) for q in (row.value or {}).get("items", [])]
    q = next((q for q in items if q["id"] == qid and not q.get("hidden")), None)
    if not q: raise HTTPException(404, "Question not found")
    fn(q); row.value = {"items": items}; db.commit(); return items

@router.post("/live/{lid}/questions/{qid}/upvote")
def upvote(lid: str, qid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    v = _get(db, lid); _live_only(v); _may_watch(db, v, u); mod = _can_moderate(db, v, u)
    def f(q):
        if q["by"] == u.id: raise HTTPException(400, "You can't upvote your own question")
        if _q_blocked([q], u.id, db) and not mod: raise HTTPException(404, "Question not found")
        q["up"] = [x for x in q["up"] if x != u.id] if u.id in q["up"] else q["up"] + [u.id]   # tap again to undo
    return _q_out(_q_edit(db, lid, qid, f), u.id, db, mod)

class QMarkIn(BaseModel): action: Literal["answered", "hide"]

@router.post("/live/{lid}/questions/{qid}")
def mark_question(lid: str, qid: str, b: QMarkIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    v = _get(db, lid)
    if not _can_moderate(db, v, u): raise HTTPException(403, "Only the host or a live moderator can do this")
    def f(q):
        if b.action == "answered": q["answered"] = True
        else: q["hidden"] = True
    return _q_out(_q_edit(db, lid, qid, f), u.id, db, True)

class VoteOpenIn(BaseModel):
    question: str = Field(min_length=3, max_length=120); options: list[str] = Field(min_length=2, max_length=4)

def _vote_out(vt: dict | None, uid: str) -> dict | None:
    if not vt: return None
    counts = [0] * len(vt["options"])
    for i in vt["ballots"].values(): counts[i] += 1
    return {"id": vt["id"], "question": vt["question"], "options": [{"text": t, "votes": c} for t, c in zip(vt["options"], counts)],
            "open": vt["open"], "myChoice": vt["ballots"].get(uid), "total": len(vt["ballots"])}

@router.post("/live/{lid}/vote")
def open_vote(lid: str, b: VoteOpenIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    v = _get(db, lid); _live_only(v)
    if v.author_id != u.id: raise HTTPException(403, "Only the host can start a vote")
    opts = [o.strip() for o in b.options]
    if any(not o or len(o) > 60 for o in opts) or len(set(o.lower() for o in opts)) != len(opts): raise HTTPException(400, "Options must be 1–60 characters and different")
    row = _state(db, "live_vote", lid)
    vt = {"id": nid("lvv"), "question": b.question.strip(), "options": opts, "ballots": {}, "open": True}
    row.value = {"current": vt}; db.commit(); return _vote_out(vt, u.id)   # a new vote replaces the last one

class BallotIn(BaseModel): option: int = Field(ge=0, le=3)

@router.post("/live/{lid}/vote/{vid}")
def cast(lid: str, vid: str, b: BallotIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    v = _get(db, lid); _live_only(v); _may_watch(db, v, u)
    row = _state(db, "live_vote", lid); vt = dict((row.value or {}).get("current") or {})
    if vt.get("id") != vid: raise HTTPException(404, "This vote is over")
    if not vt["open"]: raise HTTPException(409, "Voting has closed")
    if b.option >= len(vt["options"]): raise HTTPException(400, "No such option")
    if u.id in vt["ballots"]: raise HTTPException(409, "You've already voted")
    vt["ballots"] = {**vt["ballots"], u.id: b.option}; row.value = {"current": vt}; db.commit(); return _vote_out(vt, u.id)

@router.post("/live/{lid}/vote/{vid}/close")
def close_vote(lid: str, vid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    v = _get(db, lid)
    if v.author_id != u.id: raise HTTPException(403, "Only the host can close a vote")
    row = _state(db, "live_vote", lid); vt = dict((row.value or {}).get("current") or {})
    if vt.get("id") != vid: raise HTTPException(404, "Vote not found")
    vt["open"] = False; row.value = {"current": vt}; db.commit(); return _vote_out(vt, u.id)

@router.get("/live/{lid}/vote")
def current_vote(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    v = _get(db, lid); _may_watch(db, v, u)
    row = db.get(M.KV, ("live_vote", lid)); return {"vote": _vote_out((row.value or {}).get("current") if row else None, u.id)}


# ---------- SOC-100 Live Shield + SOC-092 Live Together (guests) ----------
# Host-only controls in one KV row per live: removed viewers (can't watch, comment, react or ask again), up to MAX_GUESTS
# guests whose join token may publish (they re-join to go on stage), and a word filter on comments. The media server is
# asked to drop a removed person / an ex-guest at once; if it doesn't answer they still lose access when their token ends.
MAX_GUESTS, MAX_WORDS = 3, 50

def remove_participant(cfg: dict, room: str, identity: str) -> bool:
    import httpx
    try:
        r = httpx.post(f"{_http_base(cfg['url'])}/twirp/livekit.RoomService/RemoveParticipant", json={"room": room, "identity": identity}, timeout=5,
                       headers={"Authorization": f"Bearer {room_token(cfg, room, 'vibeloop-api', 'LoopVib', False, admin=True, ttl=60)}"})
        return r.status_code < 300
    except httpx.HTTPError:
        return False

def _can_moderate(db: Session, v: M.LiveEvent, u: M.User) -> bool:
    """EM-13-080: the host, or someone the host made a moderator of this live."""
    if v.audience == HR.HOOD and not HR.inside(db, v, u): return False      # out of the Hood: no powers in its room
    return v.author_id == u.id or u.id in _mod(db, v.id).get("mods", []) or HR.staff(db, v, u.id)

def _host_live(db: Session, lid: str, u: M.User, mods_ok: bool = False) -> M.LiveEvent:
    v = _get(db, lid)
    if not (v.author_id == u.id or (mods_ok and _can_moderate(db, v, u))): raise HTTPException(403, "Only the host can do this")
    if v.status != "live": raise HTTPException(410, "This live has ended")
    return v

def _person(db: Session, handle: str) -> M.User:
    p = db.scalar(select(M.User).where(M.User.handle == "@" + handle.lstrip("@").lower()))
    if not p: raise HTTPException(404, "No one with that @ID")
    return p

def _mod_out(db: Session, m: dict) -> dict:
    ids = set(m.get("removed", [])) | set(m.get("guests", [])) | set(m.get("mods", []))
    people = {x.id: x.handle for x in db.scalars(select(M.User).where(M.User.id.in_(ids or {""})))}
    return {"removed": [people[i] for i in m.get("removed", []) if i in people], "guests": [people[i] for i in m.get("guests", []) if i in people],
            "mods": [people[i] for i in m.get("mods", []) if i in people], "words": m.get("words", []), "slow": int(m.get("slow") or 0), "clean": bool(m.get("clean"))}

class HandleIn(BaseModel): handle: str = Field(min_length=2, max_length=40)

@router.post("/live/{lid}/remove")
def remove_viewer(lid: str, b: HandleIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    v = _host_live(db, lid, u, mods_ok=True); p = _person(db, b.handle)
    if p.id == u.id: raise HTTPException(400, "You can't remove yourself")
    if p.id == v.author_id or (u.id != v.author_id and p.id in _mod(db, lid).get("mods", [])): raise HTTPException(403, "Moderators can't remove the host or another moderator")
    row = _state(db, "live_mod", lid); m = dict(row.value or {})
    m["removed"] = sorted(set(m.get("removed", [])) | {p.id}); m["guests"] = [g for g in m.get("guests", []) if g != p.id]
    m["mods"] = [x for x in m.get("mods", []) if x != p.id]   # a removed person stops being a moderator too
    row.value = m; audit(db, u.handle, "live.remove", f"{lid}:{p.id}"); db.commit()
    drop_person(db, v.room, p.id)
    return _mod_out(db, m)

@router.post("/live/{lid}/unremove")
def unremove_viewer(lid: str, b: HandleIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _host_live(db, lid, u, mods_ok=True); p = _person(db, b.handle)
    row = _state(db, "live_mod", lid); m = dict(row.value or {}); m["removed"] = [x for x in m.get("removed", []) if x != p.id]
    row.value = m; db.commit(); return _mod_out(db, m)

class GuestIn(HandleIn): on: bool = True

@router.post("/live/{lid}/guests")
def set_guest(lid: str, b: GuestIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    v = _host_live(db, lid, u); p = _person(db, b.handle)
    if p.id == u.id: raise HTTPException(400, "You're already the host")
    row = _state(db, "live_mod", lid); m = dict(row.value or {}); guests = list(m.get("guests", []))
    if b.on:
        if p.id in m.get("removed", []): raise HTTPException(409, "Let them back in first")
        from .adult import need_adult; need_adult(p, "Guests on a live must be adults", "them")
        from .v2common import blocked_between
        from .leaving import gone_for
        if blocked_between(db, u.id, p.id) or gone_for(u, p): raise HTTPException(404, "No one with that @ID")
        if p.id not in guests:
            from .user_app import setting as _st
            _mg = _st(db, "limits.liveGuestsMax", u); _mg = MAX_GUESTS if _mg is None else int(_mg)   # R96: admin value
            if len(guests) >= _mg: raise HTTPException(409, f"A live can have at most {_mg} guests")
            guests.append(p.id)
    else:
        guests = [g for g in guests if g != p.id]
    m["guests"] = guests; row.value = m; audit(db, u.handle, "live.guest.on" if b.on else "live.guest.off", f"{lid}:{p.id}"); db.commit()
    if not b.on: drop_person(db, v.room, p.id)   # drops their publishing token; they can re-join as a viewer
    return _mod_out(db, m)

class WordsIn(BaseModel): words: list[str] = Field(max_length=MAX_WORDS)

@router.put("/live/{lid}/filter")
def set_filter(lid: str, b: WordsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _host_live(db, lid, u, mods_ok=True)
    words = sorted({w.strip().lower() for w in b.words if 2 <= len(w.strip()) <= 40})
    row = _state(db, "live_mod", lid); m = dict(row.value or {}); m["words"] = words; row.value = m; db.commit(); return _mod_out(db, m)

class CalmIn(BaseModel): slow: int = Field(ge=0, le=10); clean: bool = False

@router.put("/live/{lid}/calm")
def set_calm(lid: str, b: CalmIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The host or a moderator: seconds between two comments of one person (0 = no wait), and hiding pushy ones (features.liveHearts, OFF). Switching both off always works."""
    from .realtime import feature
    if (b.slow or b.clean) and not feature(db, u, "liveHearts"): raise HTTPException(404, "Not available")
    _host_live(db, lid, u, mods_ok=True); row = _state(db, "live_mod", lid); m = {**(row.value or {}), "slow": b.slow, "clean": b.clean}; row.value = m; db.commit(); return _mod_out(db, m)

@router.get("/live/{lid}/shield")
def shield(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    v = _get(db, lid)
    if not _can_moderate(db, v, u): raise HTTPException(403, "Only the host or a live moderator can see this")
    return _mod_out(db, _mod(db, lid))


# ---------- EM-13-080 live moderators ----------
# The host names up to MAX_MODS adults for this live. A moderator can remove / let back viewers (not the host or another
# moderator), edit the word filter, hide or answer questions and delete comments. Only the host assigns moderators,
# adds guests, runs votes or ends the live. Every moderator action is in the audit log.
MAX_MODS = 5

class ModIn(HandleIn): on: bool = True

@router.post("/live/{lid}/mods")
def set_mod(lid: str, b: ModIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _host_live(db, lid, u); p = _person(db, b.handle)
    if p.id == u.id: raise HTTPException(400, "You're already the host")
    row = _state(db, "live_mod", lid); m = dict(row.value or {}); mods = list(m.get("mods", []))
    if b.on:
        from .adult import need_adult; need_adult(p, "Moderators must be adults", "them")
        if p.id in m.get("removed", []): raise HTTPException(409, "Let them back in first")
        if p.id not in mods:
            if len(mods) >= MAX_MODS: raise HTTPException(409, f"A live can have at most {MAX_MODS} moderators")
            mods.append(p.id)
    else: mods = [x for x in mods if x != p.id]
    m["mods"] = mods; row.value = m; audit(db, u.handle, "live.mod.on" if b.on else "live.mod.off", f"{lid}:{p.id}"); db.commit()
    return _mod_out(db, m)

@router.delete("/live/{lid}/comments/{cid}")
def delete_comment(lid: str, cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    v = _get(db, lid); c = db.get(LiveComment, cid)
    if not c or c.live_id != lid: raise HTTPException(404, "Comment not found")
    if not (_can_moderate(db, v, u) or c.user_id == u.id): raise HTTPException(403, "Only the host, a moderator or the writer can delete this")
    db.delete(c); audit(db, u.handle, "live.comment.delete", f"{lid}:{cid}"); db.commit()
    return {"ok": True}


# ---------- EM-13-086 live analytics (host only) ----------
@router.get("/live/{lid}/analytics")
def analytics(lid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from sqlalchemy import func as F
    v = _get(db, lid)
    if v.author_id != u.id: raise HTTPException(403, "Only the host can see this")
    n_comments, n_commenters = db.execute(select(F.count(LiveComment.id), F.count(F.distinct(LiveComment.user_id))).where(LiveComment.live_id == lid)).one()
    kv = lambda ns: ((db.get(M.KV, (ns, lid)) or M.KV(value={})).value or {})
    reacts = kv("live_react"); qs = [q for q in kv("live_q").get("items", [])]; vote = kv("live_vote").get("current"); mod = kv("live_mod")
    replay = kv("live_replay").get("postId"); rp = db.get(M.Post, replay) if replay else None
    end = v.ended_at or now_ms()
    return {"status": v.status, "mode": "audio" if (v.room or "").startswith(AUDIO_PREFIX) else "video",
            "durationSec": max(0, (end - (v.started_at or end)) // 1000), "peakViewers": v.peak_viewers or 0,
            "comments": n_comments, "commenters": n_commenters,
            "reactions": {k: int(reacts.get(k, 0)) for k in REACTIONS}, "reactionsTotal": sum(int(reacts.get(k, 0)) for k in REACTIONS),
            "questions": {"asked": len(qs), "answered": sum(1 for q in qs if q.get("answered")), "upvotes": sum(len(q.get("up", [])) for q in qs)},
            "lastVote": ({"question": vote["question"], "ballots": len(vote["ballots"])} if vote else None),
            "removed": len(mod.get("removed", [])), "guests": len(mod.get("guests", [])), "moderators": len(mod.get("mods", [])),
            "replay": ({"postId": rp.id, "views": rp.views or 0} if rp else None)}
