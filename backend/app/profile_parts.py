"""What other people see of a person, and how they are found (owner's yes, 16 Dec, "Profiles and finding people"). It extends what is there and keeps no second copy of it:
the 24-hour line is the Mood Drop (routes_profile), "Together" is the tagged list (routes_collab), "Passed on" are reposts (reposts.py), a request is the friend request
(routes_identity). Every switch is OFF, and each person may switch each one off for themselves.

  features.profileTabs     the profile in our own layout: the name on the cover, tabs, one large post first
  features.profileLine     the 24-hour line on the Glow profile and the Hush profile
  features.repostsTab      GET /users/{uid}/passed-on     posts this person passed on; only those whose author allows it, always with the first author
  features.aiPersonLabel   "This profile shows an AI-made person", said by the person themselves
  features.hushPerson      GET /people/{uid}/hush         a friend's calm page in Hush: no follower numbers; media, files, links and groups together
  features.hushGlowLink    a row from that page to the person's Glow profile, only if they link it
  features.findRequest     one request with a few words in it, and the "Who can find me" page

The person's own choices: GET/PUT /me/profile-parts, kept in users.profile["parts"], so they go with the account. A choice that hides something is kept to also while a switch is off."""
import re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session, object_session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .ratelimit import enforce_daily
from .security import current_user

SWITCHES = {"profileTabs": ("glow", "normal", []), "profileLine": ("glow", "normal", []), "repostsTab": ("glow", "normal", ["reposts"]), "aiPersonLabel": ("glow", "normal", []),
            "hushPerson": ("hush", "normal", []), "hushGlowLink": ("hush", "privacy", ["hushPerson"]), "findRequest": ("hush", "privacy", [])}
for _k, (_m, _risk, _need) in SWITCHES.items(): BASE["features"].setdefault(_k, False); META[_k] = (_m, "vibeloop6", _risk, _need)
from . import feature_center as _FC
_FC.USER_OFF |= set(SWITCHES)
router = APIRouter(tags=["profile parts"])
PAGE, ASK_NS = 30, "friend_ask"
DEFAULTS = {"line": "everyone", "reposts": True, "together": True, "numbers": True, "links": True, "aiPerson": False, "glowInHush": False, "suggest": True, "gender": ""}
LINKY = re.compile(r"https?:|www\.|\b[\w-]+\.(com|in|net|org|co|io|me|ly|app|xyz|info|link)\b", re.I)


def on(db: Session, u: M.User, key: str) -> bool:
    from .realtime import feature
    return feature(db, u, key) is True

def need(db: Session, u: M.User, key: str):
    if not on(db, u, key): raise HTTPException(404, "Not available")

def parts(u: M.User) -> dict:
    p = (u.profile or {}).get("parts"); return {**DEFAULTS, **(p if isinstance(p, dict) else {})}

def _mine(u: M.User) -> bool:
    from .v2common import VIEWER
    v = VIEWER.get(); return bool(v) and v["id"] == u.id


# ---- what others get (asked by v2common.mood_drop and serial.creator_json) ----
def line_shown(u: M.User) -> bool:
    """The 24-hour line: to everyone, to friends or to nobody, as the person chose."""
    w = parts(u)["line"]
    if w == "everyone" or _mine(u): return True
    from .v2common import VIEWER, are_friends
    v = VIEWER.get(); db = object_session(u)
    return w == "friends" and bool(v) and db is not None and are_friends(db, u.id, v["id"])

def shown_links(u: M.User, links: list) -> list: return links if _mine(u) or parts(u)["links"] else []
def shown_numbers(u: M.User) -> bool: return _mine(u) or parts(u)["numbers"]

def public(u: M.User, j: dict) -> dict:
    """The links and the follower number on a person's card, without those they keep to themselves."""
    p = parts(u)
    if _mine(u): return j
    if not p["links"]: j["links"] = []
    if not p["numbers"]: j["followers"] = None
    return j

def extra(db: Session, me: M.User, t: M.User) -> dict:
    """For a profile page: which tabs it has for this viewer, and the label."""
    p = parts(t); own = me.id == t.id
    return {"parts": {"reposts": on(db, me, "repostsTab") and (own or p["reposts"]), "together": on(db, me, "taggedTab") and (own or p["together"]), "numbers": own or p["numbers"]},
            "aiPerson": p["aiPerson"] and on(db, me, "aiPersonLabel"), **({} if own or p["links"] else {"links": []})}


# ---- the person's own choices ----
class PartsIn(BaseModel):
    line: Literal["everyone", "friends", "nobody"] | None = None
    reposts: bool | None = None; together: bool | None = None; numbers: bool | None = None; links: bool | None = None
    aiPerson: bool | None = None; glowInHush: bool | None = None; suggest: bool | None = None
    gender: Literal["", "woman", "man", "other"] | None = None      # only the person sees it

def _out(db: Session, u: M.User) -> dict:
    from .v2common import mood_drop
    return {**parts(u), "now": mood_drop(u)}

@router.get("/me/profile-parts")
def get_parts(u: M.User = Depends(current_user), db: Session = Depends(get_db)): return _out(db, u)

@router.put("/me/profile-parts")
def put_parts(b: PartsIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    d = b.model_dump(exclude_none=True)
    # hiding always works; showing something new only while the admin has it on
    for k, key in (("aiPerson", "aiPersonLabel"), ("glowInHush", "hushGlowLink")):
        if d.get(k): need(db, u, key)
    from .private_account import fresh; fresh(db, u)
    u.profile = {**(u.profile or {}), "parts": {**parts(u), **d}}; db.commit(); return _out(db, u)


# ---- Passed on ----
@router.get("/users/{uid}/passed-on")
def passed_on(uid: str, cursor: int = Query(0, ge=0, le=10_000), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    need(db, u, "repostsTab")
    from .leaving import Blocked, hidden_from
    from .reposts import showable
    from .routes_feed import can_see
    from .serial import posts_json
    t = u if uid == "me" else db.get(M.User, uid[:40])
    if not t or t.suspended or (t.id != u.id and (t.id in Blocked(db, u.id) or hidden_from(u, t))): raise HTTPException(404, "User not found")
    if t.id != u.id and not parts(t)["reposts"]: return {"items": [], "nextCursor": None}
    of = M.Post.canvas["repostOf"].as_string()
    rows = db.scalars(select(M.Post).where(M.Post.author_id == t.id, M.Post.hidden == False, M.Post.publish_at.is_(None), of.is_not(None))  # noqa: E712
                      .order_by(M.Post.at.desc(), M.Post.id.desc()).offset(cursor).limit(PAGE + 1)).all()
    more = len(rows) > PAGE; rows = [p for p in rows[:PAGE] if can_see(db, p, u)]
    first = {p.id: p for p in db.scalars(select(M.Post).where(M.Post.id.in_([str(p.canvas["repostOf"]) for p in rows] or [""])))}
    pairs = [(p, o) for p in rows if (o := first.get(str(p.canvas["repostOf"]))) and showable(db, o, u, p.author_id)]
    cards = {c["id"]: c for c in posts_json(db, list({o.id: o for _, o in pairs}.values()), u)}
    by = {a.id: a for a in db.scalars(select(M.User).where(M.User.id.in_({o.author_id for _, o in pairs} or {""})))}
    return {"items": [{"id": p.id, "at": p.at, "words": p.text or "", "post": cards[o.id], "author": {"id": by[o.author_id].id, "handle": by[o.author_id].handle, "name": by[o.author_id].name}}
                      for p, o in pairs if o.id in cards and o.author_id in by], "nextCursor": cursor + PAGE if more else None}


# ---- a person's page in Hush ----
@router.get("/people/{uid}/hush")
def hush_person(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """The same rules as looking up an @ID. No follower numbers here, and the Glow profile only if the person links it."""
    if not (on(db, u, "hushPerson") or on(db, u, "findRequest")): raise HTTPException(404, "Not available")
    from .leaving import gone_for
    from .routes_identity import lookup
    t = db.get(M.User, uid[:40])
    if gone_for(u, t): raise HTTPException(404, "No one with that @ID")
    who = lookup(t.handle, u, db)
    f = db.get(M.Friend, (u.id, t.id)) if who["friend"] else None
    groups = db.scalars(select(M.Conv).where(M.Conv.group == True, M.has_member(M.Conv.members, u.id), M.has_member(M.Conv.members, t.id)).order_by(M.Conv.last_at.desc()).limit(50)).all() if who["friend"] else []  # noqa: E712
    ask = db.scalar(select(M.FriendRequest).where(M.FriendRequest.status == "pending", M.FriendRequest.from_id == t.id, M.FriendRequest.to_id == u.id))
    return {"user": {k: v for k, v in who.items() if k in ("id", "handle", "name", "hue", "bio", "avatar", "verified", "lastSeen", "seals")}, "friend": who["friend"], "pending": who["pending"], "me": who["me"],
            "line": who.get("moodDrop") if on(db, u, "profileLine") else None, "since": f.since if f else None, "groups": [{"id": c.id, "title": c.title} for c in groups],
            "glow": on(db, u, "hushGlowLink") and parts(t)["glowInHush"] is True, "aiPerson": parts(t)["aiPerson"] and on(db, u, "aiPersonLabel"),
            "request": {"id": ask.id, "text": words_for(db, [ask]).get(ask.id, "")} if ask else None}


# ---- one request with a few words ----
def ask_words(db: Session, u: M.User, text: str | None) -> str:
    """Before a friend request: the day's number, and the words themselves. Off = as before, and words are not taken."""
    if not on(db, u, "findRequest"): return ""
    t = " ".join((text or "").split())
    if LINKY.search(t): raise HTTPException(400, "No links in a request. You can send them once you are friends")
    from .user_app import limit
    enforce_daily("friend_request", u.id, cap=limit(db, "limits.friendRequestsDay", 20, 1, 200, u)); return t

def keep_words(db: Session, r: M.FriendRequest, text: str):
    if text: db.merge(M.KV(ns=ASK_NS, key=f"{r.from_id}:{r.id}", value={"text": text, "at": M.now_ms()}))

def drop_words(db: Session, r: M.FriendRequest):
    if k := db.get(M.KV, (ASK_NS, f"{r.from_id}:{r.id}")): db.delete(k)

def words_for(db: Session, reqs: list) -> dict[str, str]:
    """{request id: its words} for a list of requests, in one read."""
    keys = [f"{r.from_id}:{r.id}" for r in reqs]
    return {k.split(":")[-1]: (v or {}).get("text", "") for k, v in db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == ASK_NS, M.KV.key.in_(keys)))} if keys else {}

def together(db: Session, u: M.User, ids: list[str]) -> dict[str, int]:
    """{person: friends we share}, for people found by name or @ID. One read; blocked people are never in the list that comes in."""
    if not ids or not on(db, u, "findRequest"): return {}
    from .v2common import friends_of
    mine = friends_of(db, u.id)
    return dict(db.execute(select(M.Friend.user_id, func.count()).where(M.Friend.user_id.in_(ids), M.Friend.friend_id.in_(mine or [""])).group_by(M.Friend.user_id)).all())
