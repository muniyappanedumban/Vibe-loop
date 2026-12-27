"""L281 invite attribution (features.inviteAttribution, OFF): "who brought whom", for counting only.
Each person has one invite code to share (a link {site}/signup?i=CODE). Someone new may say, within 7 days of making the account, which
code brought them, once. The inviter sees only HOW MANY joined through their code, never who: an invite is not a way to find people.
The number is counted once a day and shown rounded down to 5 ("fewer than 5", 5, 10, ...): a code sent to one person must not tell
whether, or when, that person joined or took it back (bg vibeloop4's read).
The new person can take it back at any time (the next day's count leaves them out). No rewards, money or ranks hang on it: those would be the owner's call.
  GET  /me/invite              {code, link, joined, fewerThan5}  (a code is made on first use)      POST /me/invite/new   a new code; the old one stops
  POST /me/invited-by {code}   once, within 7 days of sign-up                           DELETE /me/invited-by  take it back
  GET  /me/invited-by          {said: bool, at}  (never who)
Invite rewards (features.inviteRewards, OFF, owner's yes 16 Dec; needs inviteAttribution): a thank-you, never money or rank. When enough friends (limits.inviteFriends, 3) have
really joined, the person gets a ring around their profile photo, which they can hide. A friend counts once their account is at least limits.inviteActiveDays old and they used LoopVib on that
many separate days; one whose account is closed, suspended, not proved, or has been signed in on the inviter's phone or on a counted friend's phone never counts; at most limits.inviteMonth a
month. Still only a number and never who; the new person is told that it is counted, and can take it back.   PUT /me/invite/frame {show}      KV ("invite_gift", uid) {"at", "show"}
Codes can't be tried one after another (20 in 10 minutes per person, 100 per address). Lookup is by a keyed hash (hmac_keys)."""
import secrets
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .security import audit, current_user

BASE["features"].setdefault("inviteAttribution", False); META["inviteAttribution"] = ("core", "vibeloop2", "privacy", [])
BASE["features"].setdefault("inviteRewards", False); META["inviteRewards"] = ("core", "vibeloop6", "privacy", ["inviteAttribution"])
from . import feature_center as _FC  # noqa: E402
BASE["features"].setdefault("invitePoints", False); META["invitePoints"] = ("core", "vibeloop9", "privacy", ["inviteRewards"])
_FC.USER_OFF |= {"inviteRewards", "invitePoints"}
GIFT = "invite_gift"
router = APIRouter(tags=["invites"])
NS, MINE, BY = "invite_code", "invite_of", "invited_by"      # code hash -> {owner}; person -> {code, h, day, n}; new person -> {by, at}
ALPHABET, LEN, WINDOW = "23456789ABCDEFGHJKMNPQRSTVWXYZ", 8, 7 * 86_400_000
NOPE = "This invite code isn't valid"


def _h(code: str) -> str:
    from .hmac_keys import mac
    return mac("invitecode", code.encode(), 40)
def _clean(code: str) -> str: return "".join(c for c in (code or "").upper() if c in ALPHABET)[:LEN]


def _on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "inviteAttribution"): raise HTTPException(404, "Not available")


def _one_at_a_time(db: Session, u: M.User) -> None:
    from sqlalchemy import select
    db.scalar(select(M.User.id).where(M.User.id == u.id).with_for_update(key_share=True))


def _new_code(db: Session, u: M.User) -> M.KV:
    if (p := db.get(M.KV, (MINE, u.id))):
        if (k := db.get(M.KV, (NS, (p.value or {}).get("h", "")))): db.delete(k)
        db.delete(p); db.flush()
    code = "".join(secrets.choice(ALPHABET) for _ in range(LEN))
    db.add(M.KV(ns=NS, key=_h(code), value={"owner": u.id}))
    p = M.KV(ns=MINE, key=u.id, value={"code": code, "h": _h(code), "at": M.now_ms()}); db.add(p)
    return p


def _joined(db: Session, p: M.KV) -> int:
    """How many said this person's invite brought them, counted from the rows themselves (an erased or withdrawn person drops out),
    taken at the first read of each India day and kept for that day (the rounding to 5 is what hides small numbers)."""
    import datetime
    from sqlalchemy import select, func
    today = (datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)).date().isoformat()
    v = p.value or {}
    if v.get("day") != today:
        n = db.scalar(select(func.count()).select_from(M.KV).where(M.KV.ns == BY, M.KV.value["by"].as_string() == p.key)) or 0
        p.value = {**v, "day": today, "n": int(n)}; db.commit()
    return int((p.value or {}).get("n") or 0)


def _limit(db: Session, key: str, default: int) -> int:
    from .user_app import setting
    v = setting(db, f"limits.{key}"); return v if isinstance(v, int) and not isinstance(v, bool) and v > 0 else default

def _rewards_on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return feature(db, u, "inviteRewards") is True

def real_friends(db: Session, uid: str) -> int:
    """How many of those who named this person are really somebody else and really use LoopVib."""
    from sqlalchemy import func, select
    from .activity import ActiveDay, IST
    from .leaving import gone_for
    import datetime as dt
    days, month = _limit(db, "inviteActiveDays", 7), _limit(db, "inviteMonth", 10); old = M.now_ms() - days * 86_400_000
    rows = db.scalars(select(M.KV).where(M.KV.ns == BY, M.KV.value["by"].as_string() == uid).limit(2000)).all()
    rows = sorted(rows, key=lambda r: ((r.value or {}).get("at") or 0, r.key)); ids = [r.key for r in rows]
    if not ids: return 0
    people = {p.id: p for p in db.scalars(select(M.User).where(M.User.id.in_(ids)))}
    used = dict(db.execute(select(ActiveDay.user_id, func.count()).where(ActiveDay.user_id.in_(ids)).group_by(ActiveDay.user_id)).all())
    phones: dict[str, set] = {}
    for who, dev in db.execute(select(M.AuthSession.user_id, M.AuthSession.device_id).where(M.AuthSession.user_id.in_([uid, *ids]), M.AuthSession.device_id != "").distinct()): phones.setdefault(who, set()).add(dev)
    seen, n, per = set(phones.get(uid, ())), 0, {}
    for r in rows:
        p = people.get(r.key); mine_ = phones.get(r.key, set())
        if not p or not p.verified or p.suspended or gone_for(None, p) or (p.created_at or 0) > old or used.get(p.id, 0) < days or mine_ & seen: continue
        m = dt.datetime.fromtimestamp(((r.value or {}).get("at") or 0) / 1000, IST).strftime("%Y-%m")
        if per.get(m, 0) >= month: continue
        per[m] = per.get(m, 0) + 1; seen |= mine_; n += 1
    return n

def _gift(db: Session, u: M.User, p: M.KV) -> dict | None:
    """Counted once an India day, like the number above. A gift once given stays."""
    if not _rewards_on(db, u): return None
    from .activity import today
    from .kvutil import kv_put
    need = _limit(db, "inviteFriends", 3); v = p.value or {}; g = db.get(M.KV, (GIFT, u.id))
    if v.get("realDay") != today():
        p.value = v = {**v, "realDay": today(), "real": real_friends(db, u.id)}; db.commit()
    n = int(v.get("real") or 0)
    if not g and n >= need: kv_put(db, GIFT, u.id, {"at": M.now_ms(), "show": True}); audit(db, u.handle, "invite.gift"); db.commit(); g = db.get(M.KV, (GIFT, u.id))
    return {"friends": min(n, need), "need": need, "days": _limit(db, "inviteActiveDays", 7), "got": bool(g), "show": bool(g and (g.value or {}).get("show"))}

def frame_shown(db: Session, t: M.User) -> bool:
    """The thank-you ring around a profile photo: only while the part is on for the person who earned it and they show it."""
    if not _rewards_on(db, t): return False
    g = db.get(M.KV, (GIFT, t.id)); return bool(g and (g.value or {}).get("show"))


def _out(db: Session, req: Request, p: M.KV) -> dict:
    from .public_site import cfg as site_cfg
    v = p.value or {}; n = _joined(db, p)
    return {"code": v["code"], "link": f"{site_cfg(req)['base']}/signup?i={v['code']}", "joined": n // 5 * 5, "fewerThan5": n < 5, **({"gift": g} if (g := _gift(db, db.get(M.User, p.key), p)) else {})}


@router.get("/me/invite")
def mine(req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u)
    p = db.get(M.KV, (MINE, u.id))
    if not p:
        _one_at_a_time(db, u); p = db.get(M.KV, (MINE, u.id))      # the page opened twice at once: the second takes the code the first just made
        if not p: p = _new_code(db, u); audit(db, u.handle, "invite.code"); db.commit()
    return _out(db, req, p)


@router.post("/me/invite/new")
def renew(req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); _one_at_a_time(db, u)
    old = db.get(M.KV, (MINE, u.id)); kept = {k: (old.value or {}).get(k) for k in ("day", "n", "realDay", "real")} if old else {}
    p = _new_code(db, u); p.value = {**(p.value or {}), **{k: v for k, v in kept.items() if v is not None}}      # the day's count stays
    audit(db, u.handle, "invite.code_new"); db.commit()
    return _out(db, req, p)


class FrameIn(BaseModel): show: bool

@router.put("/me/invite/frame")
def frame(b: FrameIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    g = db.get(M.KV, (GIFT, u.id))
    if not g or (b.show and not _rewards_on(db, u)): raise HTTPException(404, "Not available")      # hiding it is always possible
    g.value = {**(g.value or {}), "show": b.show}; db.commit(); return {"show": b.show}


class UseIn(BaseModel): code: str = Field(min_length=4, max_length=20)


@router.post("/me/invited-by")
def say(b: UseIn, req: Request, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """One answer for every reason it doesn't count, so nobody learns which codes exist."""
    _on(db, u)
    from .ratelimit import limiter, _deny, client_ip
    if retry := limiter.hit(f"invitecode:{u.id}", 20, 600): _deny(retry)
    if retry := limiter.hit(f"invitecode-ip:{client_ip(req)}", 100, 600): _deny(retry)
    if db.get(M.KV, (BY, u.id)): raise HTTPException(409, "You already said who invited you")
    if M.now_ms() - (u.created_at or 0) > WINDOW: raise HTTPException(409, "This can only be said in the first 7 days")
    k = db.get(M.KV, (NS, _h(_clean(b.code)))) if len(_clean(b.code)) == LEN else None
    owner = db.get(M.User, (k.value or {}).get("owner") or "") if k else None
    from .leaving import gone_for
    if not owner or owner.id == u.id or gone_for(None, owner) or owner.created_at >= u.created_at: raise HTTPException(404, NOPE)   # an account can't be brought by a newer one
    db.add(M.KV(ns=BY, key=u.id, value={"by": owner.id, "at": M.now_ms()}))
    audit(db, u.handle, "invite.said"); db.commit()      # the inviter isn't named in the log line either
    return {"ok": True}


@router.get("/me/invited-by")
def said(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _on(db, u); r = db.get(M.KV, (BY, u.id))
    return {"said": bool(r), "at": (r.value or {}).get("at") if r else None, "canSay": not r and M.now_ms() - (u.created_at or 0) <= WINDOW}


@router.delete("/me/invited-by")
def unsay(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Always possible, also with the switch off: what one said about oneself can be taken back."""
    if (r := db.get(M.KV, (BY, u.id))):
        db.delete(r); audit(db, u.handle, "invite.unsaid"); db.commit()
    return {"ok": True}


# Idea 9 (owner yes 21 Dec via vibeloop1, features.invitePoints, OFF): points for friends who really joined (real_friends above).
# Points only: never cash, never sent anywhere. They can be asked for as one ad credit or one Party extra; the request waits for
# an admin (marketing), who gives it by hand. GET /me/invite/points   POST /me/invite/points/use {what}
# Admin: GET /admin/invite-points/asks   POST /admin/invite-points/asks/{uid}/{at} {done}. KV "invite_pts" uid {spent}, "invite_ask" uid:ms.
from typing import Literal  # noqa: E402
from .perms import perm  # noqa: E402
PTS, ASK = "invite_pts", "invite_ask"
USES = {"adCredit": ("One ad credit", "invitePointsAdCredit", 50), "partyExtra": ("One Party extra", "invitePointsPartyExtra", 30)}

def _pts(db: Session, u: M.User) -> dict:
    from .realtime import feature
    if feature(db, u, "invitePoints") is not True or not _rewards_on(db, u): raise HTTPException(404, "Not available")
    p = db.get(M.KV, (MINE, u.id)); v = (p.value or {}) if p else {}
    if p and v.get("realDay") is None: _gift(db, u, p); v = p.value or {}
    got = int(v.get("real") or 0) * _limit(db, "invitePointsPer", 10)
    s = db.get(M.KV, (PTS, u.id)); spent = int((s.value or {}).get("spent") or 0) if s else 0
    return {"points": got, "spent": spent, "left": max(0, got - spent), "uses": [{"id": k, "label": l, "cost": _limit(db, c, d)} for k, (l, c, d) in USES.items()]}

@router.get("/me/invite/points")
def points(u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _pts(db, u)

class UsePts(BaseModel): what: Literal["adCredit", "partyExtra"]

@router.post("/me/invite/points/use")
def use_points(b: UsePts, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .kvutil import kv_put
    r = _pts(db, u); l, c, d = USES[b.what]; cost = _limit(db, c, d)
    if r["left"] < cost: raise HTTPException(409, "Not enough points yet")
    kv_put(db, PTS, u.id, {"spent": r["spent"] + cost}); k = f"{u.id}:{M.now_ms()}"
    kv_put(db, ASK, k, {"who": u.id, "what": b.what, "cost": cost, "at": M.now_ms(), "done": False})
    audit(db, u.handle, "invite.points_use", b.what); db.commit(); return {**_pts(db, u), "asked": l}

@router.get("/admin/invite-points/asks")
def asks(a: M.User = Depends(perm("marketing")), db: Session = Depends(get_db)):
    from sqlalchemy import select
    from sqlalchemy import case
    from .kvutil import kv_ms
    rows = db.scalars(select(M.KV).where(M.KV.ns == ASK).order_by(case((M.KV.value["done"].as_boolean() == True, 1), else_=0), kv_ms("at").desc(), M.KV.key).limit(500)).all()      # noqa: E712
    who = {p.id: p.handle for p in db.scalars(select(M.User).where(M.User.id.in_({(r.value or {}).get("who") or "" for r in rows})))} if rows else {}
    return {"items": sorted([{"key": r.key, **(r.value or {}), "handle": who.get((r.value or {}).get("who") or ""), "label": USES.get((r.value or {}).get("what") or "", ("",))[0]} for r in rows], key=lambda x: (bool(x.get("done")), -(x.get("at") or 0)))}

class Done(BaseModel): done: bool = True

@router.post("/admin/invite-points/asks/{uid}/{at}")
def ask_done(uid: str, at: int, b: Done, a: M.User = Depends(perm("marketing")), db: Session = Depends(get_db)):
    key = f"{uid}:{at}"; r = db.get(M.KV, (ASK, key))
    if not r: raise HTTPException(404, "Not found")
    r.value = {**(r.value or {}), "done": b.done}; audit(db, a.handle, "invite.points_done", key); db.commit(); return {"ok": True}


# Next phase 58 (owner yes 21 Dec, canvas: "Invite by district — referral leaderboard per district"; features.districtInvites, OFF):
# districts ranked by how many new people said an invite brought them this month (India time), by the new person's district
# (profile district, or from their PIN). Only districts, never people: each total is rounded down to 5 and one under 5 is not shown.
#   GET /invites/districts?state=TN   {month, items: [{district, name, state, joined}], mine: {district, name, joined, rank} | null}
TOP = 20

@router.get("/invites/districts")
def district_board(state: str = "", u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    import datetime as dt
    from sqlalchemy import select
    from .activity import IST
    from .geo_india import GeoDistrict
    from .leaving import gone_for
    from .promotions import district_of
    from .realtime import feature
    if feature(db, u, "districtInvites") is not True: raise HTTPException(404, "Not available")
    now = dt.datetime.now(IST); start = int(dt.datetime(now.year, now.month, 1, tzinfo=IST).timestamp() * 1000)
    rows = db.scalars(select(M.KV).where(M.KV.ns == BY).limit(200_000)).all()
    ids = [r.key for r in rows if int((r.value or {}).get("at") or 0) >= start]
    n: dict[str, int] = {}
    for i in range(0, len(ids), 1000):
        for p in db.scalars(select(M.User).where(M.User.id.in_(ids[i:i + 1000]))):
            if p.suspended or gone_for(None, p) or not (d := district_of(p)): continue
            n[d] = n.get(d, 0) + 1
    names = {g.id: g for g in db.scalars(select(GeoDistrict).where(GeoDistrict.id.in_(list(n))))} if n else {}
    st = state.strip().upper()[:4]
    board = sorted(((d, c // 5 * 5) for d, c in n.items() if c >= 5 and d in names and (not st or names[d].state_code == st)), key=lambda x: (-x[1], names[x[0]].name))
    me = district_of(u); rank = next((i + 1 for i, (d, _) in enumerate(board) if d == me), None)
    item = lambda d, c: {"district": d, "name": names[d].name, "state": names[d].state_code, "joined": c}  # noqa: E731
    return {"month": now.strftime("%Y-%m"), "items": [item(d, c) for d, c in board[:TOP]], "mine": {**item(me, dict(board)[me]), "rank": rank} if rank else None}
