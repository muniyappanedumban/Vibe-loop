"""Orbit Map (v7 §12 / §22.6): opt-in, time-limited location sharing between Hush friends.

Rules enforced here, not in the app:
- Only the owner starts a share. There is no "request someone's location". Viewers must be current friends (mutual
  by construction) and not blocked either way. The share ends by itself when that stops being true.
- Every share expires. TTL options come from admin limits.orbitTtl1Min/2Min/3Min (default 15 min, 1 h, 8 h; max 24 h).
- Nobody under 18, and nobody whose age isn't known, shares a location or is shown one; a share that exists ends (reason "minor").
- Precision is "approx" (~1.1 km) by default. "precise" (~11 m) only when the owner picks it, per share.
- Only the last position is kept, only while a share is active, and it is deleted when sharing ends. There is no
  history. Ended shares keep metadata only (who, when, why ended) for 30 days.
- Admin sees aggregate counts only (GET /admin/orbit/stats), never who shares with whom or where anyone is.
- Kill switch features.orbit (default OFF until privacy/safety sign-off). When off, no new shares, no location
  updates and no positions are served. Owners can still see and stop their shares.

  GET    /orbit/status                    my shares + friends sharing with me (positions only while enabled)
  POST   /orbit/shares {viewerIds, ttlMin, precision?, lat?, lng?}   start/replace shares
  PUT    /orbit/me/location {lat, lng}    update my position (only while sharing; at most every 10 s)
  DELETE /orbit/shares/{id}               owner: stop this share · viewer: hide it
  DELETE /orbit/shares                    owner: stop all sharing (position deleted)
  GET    /admin/orbit/stats               privacy.read: aggregate counts only
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from typing import Literal
from sqlalchemy import select, delete, func, or_
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M
from .models import now_ms
from .models_orbit import OrbitShare, OrbitPosition
from .security import current_user
from .ratelimit import write_limit
from .perms import perm
from .v2common import are_friends, blocked_between, user_json, chat_notice

router = APIRouter()
TTL_DEFAULT = [15, 60, 480]
MAX_VIEWERS_DEFAULT = 20
STALE_MS = 15 * 60_000
MIN_UPDATE_MS = 10_000
RETAIN_MS = 30 * 86_400_000
DIGITS = {"approx": 2, "precise": 4}


def _limits(db: Session, u: M.User) -> tuple[list[int], int]:
    from .config_resolver import resolve
    lim = resolve(db, u).get("limits") or {}
    ttl = []
    for k, dflt in zip(("orbitTtl1Min", "orbitTtl2Min", "orbitTtl3Min"), TTL_DEFAULT):   # numbers (Feature Dials); 0 = option off
        try: v = int(lim.get(k, dflt))
        except (TypeError, ValueError): v = dflt
        if 1 <= v <= 1440: ttl.append(v)
    ttl = sorted(set(ttl)) or TTL_DEFAULT
    try: mv = max(1, min(50, int(lim.get("orbitMaxViewers", MAX_VIEWERS_DEFAULT))))
    except (TypeError, ValueError): mv = MAX_VIEWERS_DEFAULT
    return ttl, mv


from .config_resolver import BASE as _BASE
_BASE["features"].setdefault("orbitPrecise", False)   # owner R32: precision is the admin's switch, not the person's; OFF = always approximate


def _precision(db: Session, u: M.User, asked: str) -> str:
    from .realtime import feature
    return asked if asked == "approx" or feature(db, u, "orbitPrecise") or _shows(db, u) == "Exact spot" else "approx"   # an older build asking "precise" gets approx


# ---------- friendMapAreas (social engines, OFF): an approximate share is an area of 100 to 900 m instead of about 1.1 km ----------
AREA_NS, AREA_KEY = "orbitarea", "since"      # one row for everybody: when areas began. A share that was started before keeps the area its owner saw then

def _shows(db: Session, u: M.User) -> str | None:
    """None: switched off. Else what the admin lets friends show: "Exact spot", "Area only" or "Nothing"."""
    from .realtime import feature
    if not feature(db, u, "friendMapAreas"): return None
    from .user_app import setting
    return str(setting(db, "defaults.social.mapShow", u) or "Area only")

def _area(db: Session, u: M.User) -> int | None:
    if _shows(db, u) is None: return None
    from .user_app import setting
    v = setting(db, "defaults.social.mapArea", u); return min(900, max(100, v)) if isinstance(v, int) and not isinstance(v, bool) else 350

def _area_since(db: Session) -> int:
    from .kvutil import insert_once
    ask = lambda: db.scalar(select(M.KV.value).where(M.KV.ns == AREA_NS, M.KV.key == AREA_KEY)); v = ask()
    if v is None: insert_once(db, M.KV, ns=AREA_NS, key=AREA_KEY, value={"at": now_ms()}); v = ask()
    return int((v or {}).get("at") or 0)

def snap(lat: float, lng: float, m: int) -> tuple[float, float]:
    """The middle of the square of about 1.1 x m that holds the place. The same as the phone's areaOf (lib/orbitPos.ts), and snapping twice changes nothing."""
    import math
    k = m * 1.1 / 111_320; a = round(round(lat / k) * k, 6); q = k / max(0.05, math.cos(math.radians(a))); return max(-90.0, min(90.0, a)), max(-180.0, min(180.0, round(round(lng / q) * q, 6)))


def _enabled(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, "orbit")


def _minor(u: M.User | None) -> bool:
    """Under 18, or nobody knows: the rule of ads and places (known_adult). Safe Arrival and help don't ask it."""
    from .adult import is_known_adult
    return u is None or not is_known_adult(u)

def _gone(u: M.User | None) -> bool:
    s = (u.settings or {}) if u else {}
    return u is None or u.suspended or bool(s.get("deleteAt") or s.get("deletedAt"))

NO_MINORS = "Location sharing is for adults"

def _end(s: OrbitShare, reason: str, at: int | None = None):
    s.ended_at = at or now_ms(); s.end_reason = reason


def _tidy(db: Session, uid: str):
    """End this user's shares that expired or whose friendship/block state changed; drop positions nobody may see."""
    t = now_ms(); owners = {uid}
    for s in db.scalars(select(OrbitShare).where(OrbitShare.ended_at.is_(None), or_(OrbitShare.owner_id == uid, OrbitShare.viewer_id == uid)).order_by(OrbitShare.id)):
        if s.expires_at <= t: _end(s, "expired", s.expires_at)
        elif blocked_between(db, s.owner_id, s.viewer_id): _end(s, "blocked", t)
        elif not are_friends(db, s.owner_id, s.viewer_id): _end(s, "unfriended", t)
        elif _gone(db.get(M.User, s.owner_id)) or _gone(db.get(M.User, s.viewer_id)): _end(s, "account", t)      # suspended, leaving or erased: at once, not at the share's end
        elif _minor(db.get(M.User, s.owner_id)) or _minor(db.get(M.User, s.viewer_id)): _end(s, "minor", t)      # also one that was started before
        else: continue
        owners.add(s.owner_id)
    db.flush()
    for o in sorted(owners): _drop_unshared(db, o)
    db.execute(delete(OrbitShare).where(OrbitShare.ended_at.is_not(None), OrbitShare.ended_at < t - RETAIN_MS,
                                        or_(OrbitShare.owner_id == uid, OrbitShare.viewer_id == uid)))


def end_for(db: Session, uid: str):
    """At a suspension and when somebody asks to leave: their shares, both ways, end in the same transaction, and the positions go. Their row is held by the caller."""
    owners = {uid}; t = now_ms()
    for s in db.scalars(select(OrbitShare).where(OrbitShare.ended_at.is_(None), or_(OrbitShare.owner_id == uid, OrbitShare.viewer_id == uid)).order_by(OrbitShare.id)):
        _end(s, "account", t); owners.add(s.owner_id)
    db.flush()
    for o in sorted(owners): _drop_unshared(db, o)

def sweep(db: Session) -> int:
    """Hourly: a share that has to end ends also when none of its people calls, and its position goes with it. Each person in a transaction of their own; commits."""
    ids = sorted({i for r in db.execute(select(OrbitShare.owner_id, OrbitShare.viewer_id).where(OrbitShare.ended_at.is_(None)).order_by(OrbitShare.id)) for i in r})
    open_ = lambda: db.scalar(select(func.count()).select_from(OrbitShare).where(OrbitShare.ended_at.is_(None))) or 0
    n = open_(); db.commit()
    for uid in ids:
        _tidy(db, uid); db.commit()
    for owner in sorted(set(db.scalars(select(OrbitPosition.owner_id)))): _drop_unshared(db, owner)      # a position without a running share
    db.commit(); return max(0, n - open_())

def _active(db: Session, owner_id: str) -> list[OrbitShare]:
    return list(db.scalars(select(OrbitShare).where(OrbitShare.owner_id == owner_id, OrbitShare.ended_at.is_(None),
                                                    OrbitShare.expires_at > now_ms())))


def _drop_unshared(db: Session, owner_id: str):
    if not _active(db, owner_id): db.execute(delete(OrbitPosition).where(OrbitPosition.owner_id == owner_id))


def _store(db: Session, owner_id: str, lat: float, lng: float, starting: bool = False):
    """starting: a share begins now, so the place is kept at once: an older, coarser one would show the wrong area for ten seconds."""
    shares = _active(db, owner_id)
    if not shares: raise HTTPException(409, "You're not sharing your location")
    exact = any(s.precision == "precise" for s in shares); area = None if exact else _area(db, db.get(M.User, owner_id)); d = 4 if exact else 2
    if area and any(s.started_at >= _area_since(db) for s in shares): lat, lng = snap(lat, lng, area); d = 6
    p = db.get(OrbitPosition, owner_id)
    if p and not starting and now_ms() - p.at < MIN_UPDATE_MS: return p, True
    if not p: p = OrbitPosition(owner_id=owner_id, lat=0, lng=0); db.add(p)
    p.lat, p.lng, p.at = round(lat, d), round(lng, d), now_ms()
    return p, False


@router.get("/orbit/status")
def status(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _tidy(db, u.id); db.commit()
    on = _enabled(db, u); ttl, mv = _limits(db, u); t = now_ms()
    mine = _active(db, u.id)
    vs = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_([s.viewer_id for s in mine] or [""])))}
    my_pos = db.get(OrbitPosition, u.id)
    incoming = db.scalars(select(OrbitShare).where(OrbitShare.viewer_id == u.id, OrbitShare.ended_at.is_(None),
                                                   OrbitShare.expires_at > t).order_by(OrbitShare.started_at.desc())).all()
    owners = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_([s.owner_id for s in incoming] or [""])))}
    from .leaving import leaving
    since = _area_since(db) if _area(db, u) else None; area_of = {i: _area(db, x) for i, x in owners.items()} if since is not None else {}; hidden = {i for i, x in owners.items() if _shows(db, x) == "Nothing"}; my_area = _area(db, u)
    if since is not None: db.commit()
    sized = lambda s, m: m if m and since is not None and s.precision == "approx" and s.started_at >= since else None
    with_me = []
    for s in incoming:
        if leaving(owners[s.owner_id]): continue      # asked when it is read: a share can be older than the deletion, or made beside it
        pos = None
        if on and s.owner_id not in hidden and (p := db.get(OrbitPosition, s.owner_id)):
            d = DIGITS[s.precision]; m = sized(s, area_of.get(s.owner_id)); la, ln = snap(p.lat, p.lng, m) if m else (round(p.lat, d), round(p.lng, d))
            pos = {"lat": la, "lng": ln, "at": p.at, "stale": t - p.at > STALE_MS, **({"area": m} if m else {})}
        with_me.append({"id": s.id, "owner": user_json(owners[s.owner_id]), "precision": s.precision, "startedAt": s.started_at,
                        "expiresAt": s.expires_at, "position": pos})
    return {"enabled": on, "ttlOptionsMin": ttl, "maxViewers": mv,
            "mine": {"active": bool(mine), "lastUpdate": my_pos.at if my_pos else None,
                     "shares": [{"id": s.id, "viewer": user_json(vs[s.viewer_id]), "precision": s.precision, "startedAt": s.started_at,
                                 "expiresAt": s.expires_at, **({"area": m} if (m := sized(s, my_area)) else {})} for s in mine if s.viewer_id in vs]},
            **({"area": my_area, "show": _shows(db, u)} if my_area else {}),
            "withMe": with_me}


class ShareIn(BaseModel):
    viewerIds: list[str] = Field(min_length=1, max_length=50)
    ttlMin: int = Field(ge=1, le=1440)
    precision: Literal["approx", "precise"] = "approx"
    lat: float | None = Field(None, ge=-90, le=90)
    lng: float | None = Field(None, ge=-180, le=180)


@router.post("/orbit/shares")
def start(b: ShareIn, u: M.User = Depends(write_limit("orbit_share")), db: Session = Depends(get_db)):
    if not _enabled(db, u): raise HTTPException(403, "Orbit Map is switched off")
    from .leaving import leaving
    if leaving(u) or _gone(u): raise HTTPException(403, "Your account is set to be deleted, so your location isn't shared")
    if _minor(u):
        from .adult import need_adult; need_adult(u, NO_MINORS)      # without a birth date it says so, to the owner only
    ttl, mv = _limits(db, u)
    if b.ttlMin not in ttl: raise HTTPException(400, f"Choose one of: {', '.join(str(x) for x in ttl)} minutes")
    ids = list(dict.fromkeys(b.viewerIds))
    if len(ids) > mv: raise HTTPException(400, f"You can share with up to {mv} friends at a time")
    if u.id in ids: raise HTTPException(400, "That's you")
    bad = [v for v in ids if not are_friends(db, u.id, v) or blocked_between(db, u.id, v) or _gone(db.get(M.User, v)) or _minor(db.get(M.User, v))]      # one answer: it tells nobody who is under 18
    if bad: raise HTTPException(400, "You can only share your location with friends")
    _tidy(db, u.id); t = now_ms(); exp = t + b.ttlMin * 60_000
    for s in _active(db, u.id):
        if s.viewer_id in ids: _end(s, "stopped", t)            # re-sharing replaces the old window/precision
    db.flush()
    if _shows(db, u) == "Nothing": raise HTTPException(403, "Friends' places are hidden right now")
    prec = _precision(db, u, b.precision); area = _area(db, u) if prec == "approx" else None
    if area: _area_since(db); t = max(t, now_ms())
    for v in ids:
        db.add(OrbitShare(owner_id=u.id, viewer_id=v, precision=prec, started_at=t, expires_at=exp))
        span = f"{b.ttlMin} min" if b.ttlMin < 60 else f"{b.ttlMin // 60} h" + (f" {b.ttlMin % 60} min" if b.ttlMin % 60 else "")
        chat_notice(db, v, "orbit", f"{u.name} is sharing their location with you", f"For {span}" + (f" · an area of about {area} m" if area else " · approximate area" if prec == "approx" else ""), "Orbit")
    db.flush()
    if b.lat is not None and b.lng is not None: _store(db, u.id, b.lat, b.lng, starting=True)
    db.commit()
    return status(u, db)


class LocIn(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)


@router.put("/orbit/me/location")
def update_location(b: LocIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not _enabled(db, u): raise HTTPException(403, "Orbit Map is switched off")
    from .leaving import leaving
    if leaving(u): raise HTTPException(403, "Your account is set to be deleted, so your location isn't shared")
    _tidy(db, u.id); db.commit()      # what ended stays ended, also when this is refused
    p, throttled = _store(db, u.id, b.lat, b.lng); db.commit()
    return {"ok": True, "at": p.at, "throttled": throttled}


@router.delete("/orbit/shares/{sid}")
def stop_one(sid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    s = db.get(OrbitShare, sid)
    if not s or u.id not in (s.owner_id, s.viewer_id): raise HTTPException(404, "Share not found")
    if s.ended_at is None: _end(s, "stopped" if s.owner_id == u.id else "hidden")
    db.flush(); _drop_unshared(db, s.owner_id); db.commit()
    return {"ok": True}


@router.delete("/orbit/shares")
def stop_all(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    n = 0
    for s in _active(db, u.id): _end(s, "stopped"); n += 1
    db.flush(); db.execute(delete(OrbitPosition).where(OrbitPosition.owner_id == u.id)); db.commit()
    return {"ok": True, "stopped": n}


@router.get("/admin/orbit/stats")
def admin_stats(staff: M.User = Depends(perm("privacy.read")), db: Session = Depends(get_db)):
    """Aggregates only. No user ids, no pairs, no coordinates."""
    t = now_ms(); day = t - 86_400_000
    for s in db.scalars(select(OrbitShare).where(OrbitShare.ended_at.is_(None), OrbitShare.expires_at <= t)): _end(s, "expired", s.expires_at)
    db.flush()
    db.execute(delete(OrbitPosition).where(OrbitPosition.owner_id.not_in(
        select(OrbitShare.owner_id).where(OrbitShare.ended_at.is_(None), OrbitShare.expires_at > t))))
    db.execute(delete(OrbitShare).where(OrbitShare.ended_at.is_not(None), OrbitShare.ended_at < t - RETAIN_MS))
    db.commit()
    act = select(OrbitShare).where(OrbitShare.ended_at.is_(None)).subquery()
    ended = dict(db.execute(select(OrbitShare.end_reason, func.count()).where(OrbitShare.ended_at >= day).group_by(OrbitShare.end_reason)).all())
    return {"activeShares": db.scalar(select(func.count()).select_from(act)) or 0,
            "activeSharers": db.scalar(select(func.count(func.distinct(act.c.owner_id)))) or 0,
            "preciseShares": db.scalar(select(func.count()).select_from(act).where(act.c.precision == "precise")) or 0,
            "started24h": db.scalar(select(func.count()).select_from(OrbitShare).where(OrbitShare.started_at >= day)) or 0,
            "ended24h": {k: ended.get(k, 0) for k in ("stopped", "hidden", "expired", "unfriended", "blocked")},
            "positionsStored": db.scalar(select(func.count()).select_from(OrbitPosition)) or 0,
            "retentionDays": RETAIN_MS // 86_400_000, "staleAfterMin": STALE_MS // 60_000}
