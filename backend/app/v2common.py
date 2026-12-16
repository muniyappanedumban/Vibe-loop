"""Shared helpers for the v2 identity + chat modules."""
import re
from fastapi import HTTPException
from sqlalchemy import select, or_, and_, text
from sqlalchemy.orm import Session
from . import models as M

HANDLE_RE = re.compile(r"^[a-z0-9._]{3,20}$")
RESERVED = {"admin", "support", "vibeloop", "loopvib", "staff", "root", "help", "security", "official", "mod", "moderator"}
EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[a-z]{2,24}$")
MAX_ACCOUNTS_PER_EMAIL = 5
DAY = 86_400_000
PROFILE_DEFAULTS = {"chat_bio": "", "hidden": False, "who_can_message": "everyone", "ghost_hours": False, "ghost_at": None, "focus_social_muted": False,
                    "social_private": False, "chat_read_receipts": True, "sound_clips": True, "mood": None, "country": None, "lang": None}

def bare_handle(raw: str) -> str: return (raw or "").strip().lstrip("@").lower()

def stored_handle(raw: str) -> str: return "@" + bare_handle(raw)

TAKEN = "That @ID is taken"
def handle_problem(db: Session, raw: str, for_user: M.User | None = None) -> tuple[int, str] | None:
    """Validate a handle for registration/change. Returns (status, message) or None if OK."""
    h = bare_handle(raw)
    if not HANDLE_RE.match(h): return 400, "@ID must be 3–20 characters: a–z, 0–9, dot or underscore"
    if db.get_bind().dialect.name == "postgresql": db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"), {"k": "handle:" + h})      # two asking for one @ID at once: the second looks after the first is done
    if db.get(M.KV, ("biz_handle", h), populate_existing=True): return 409, "That @ID is taken"      # a business's page (business_page.py)
    kv = db.get(M.KV, ("reserved", h))
    if h in RESERVED or (kv and (kv.value or {}).get("on", True)): return 409, "That @ID is reserved"
    if db.scalar(select(M.User.id).where(M.User.handle == "@" + h)): return 409, TAKEN
    held = db.scalar(select(M.HandleChange).where(M.HandleChange.old == "@" + h, M.HandleChange.at > M.now_ms() - 30 * DAY))
    if held and (not for_user or held.user_id != for_user.id): return 409, "That @ID was recently released and is reserved for 30 days"
    return None

def moved_to(db: Session, raw: str) -> M.User | None:
    """Whoever had this @ID and changed it within the 30 days it stays reserved (owner, 12 Dec: old profile links lead to the new @ID). After that the @ID is free for anybody, so nothing."""
    h = bare_handle(raw)
    if not HANDLE_RE.match(h): return None
    hc = db.scalar(select(M.HandleChange).where(M.HandleChange.old == "@" + h, M.HandleChange.at > M.now_ms() - 30 * DAY).order_by(M.HandleChange.at.desc()).limit(1))
    return db.get(M.User, hc.user_id) if hc else None

def find_by_handle(db: Session, raw: str) -> M.User | None:
    h = bare_handle(raw)
    if not HANDLE_RE.match(h): return None
    return db.scalar(select(M.User).where(M.User.handle == "@" + h))

def real_email(e: str | None) -> str:
    """The address to show or hand on: empty for an account made by its number alone (its column holds auth_otp.NOMAIL's placeholder)."""
    return "" if (e or "").lower().endswith("@phone.vibeloop.invalid") else (e or "")

def mask_email(e: str) -> str:
    local, _, dom = (e or "").partition("@")
    if dom.lower() == "phone.vibeloop.invalid": return ""      # an account made by its number alone (auth_otp.NOMAIL): there is no address to show, anywhere
    return f"{local[:1]}***@{dom}" if dom else "***"

def mask_ip(ip: str) -> str:
    if ":" in (ip or ""): return ip.split(":")[0] + ":***"
    parts = (ip or "").split(".")
    return ".".join(parts[:2] + ["*", "*"]) if len(parts) == 4 else "***"

def prof(u: M.User) -> dict:
    from .private_account import is_private
    from .settings_registry import held      # VibeControl: an admin rule that holds wins over the stored choice
    p = {**PROFILE_DEFAULTS, **(u.profile or {}), "social_private": is_private(u)}
    p["who_can_message"] = held(u, "profile.who_can_message", p["who_can_message"])
    return p   # one truth: either of the two switches (private_account.py)

def ghost_now(u: M.User) -> bool:
    """Hidden now: always (ghost_hours), or in the hours the person chose (ghost_at). The switch ghostSchedule decides only who may choose hours: what was chosen goes on hiding."""
    p = u.profile or {}
    if p.get("ghost_hours"): return True
    g = p.get("ghost_at")
    if not isinstance(g, dict): return False
    from .push import in_quiet_hours
    return in_quiet_hours({"quietHours": {"on": True, "from": g.get("start"), "to": g.get("end"), "tzOffsetMin": g.get("tz", 330)}})

# v4: per-request viewer context (set by RequestContextMiddleware) → module-appropriate avatar + reciprocal last-seen
from contextvars import ContextVar
UNLOCK: ContextVar[str] = ContextVar("vl_chat_unlock", default="")  # the private-chat PIN's token (X-Private-Unlock) of the request being answered
METHOD: ContextVar[str] = ContextVar("vl_method", default="GET")  # of the request being answered
PATH: ContextVar[str] = ContextVar("vl_path", default="")  # its path
VIEWER: ContextVar[dict | None] = ContextVar("vl_viewer", default=None)  # {"id", "lsv"} of the signed-in caller
ASKED: ContextVar[str | None] = ContextVar("vl_asked", default=None)  # the add-on whose switch this request asked last (user_app.setting)
MODULE: ContextVar[str] = ContextVar("vl_module", default="social")

def avatar_for(u: M.User, module: str | None = None) -> str | None:
    m = module or MODULE.get()
    return (u.avatar_chat or u.avatar_social) if m == "chat" else (u.avatar_social or u.avatar_chat)

def by_itself(fn):
    """What the clock does and not the person whose request happens to run it: the pushes inside aren't theirs (push.queue)."""
    import functools
    @functools.wraps(fn)
    def run(*a, **k):
        t = VIEWER.set(None)
        try: return fn(*a, **k)
        finally: VIEWER.reset(t)
    return run

def last_seen_for(u: M.User) -> int | None:
    """Null when that user hides it — and if the viewer hides theirs, they can't see anyone's (reciprocal)."""
    v = VIEWER.get()
    if not v: return None
    if v["id"] == u.id: return u.last_seen_at
    if u.last_seen_visible is False or not v.get("lsv", True): return None
    if u.id in _viewer_blocks(u, v) or _hides_seen_from(u, v): return None   # R114 port (351c3ae45, f5bfbfa82)
    return u.last_seen_at


def _hides_seen_from(u: M.User, v: dict) -> bool:
    """CAT10K M026 hideLastSeenFrom in lists too (it applied only to the live event)."""
    if v["id"] not in (((u.settings or {}).get("privacyRules") or {}).get("hideLastSeenFrom") or []): return False
    if "seen_rule_on" not in v:
        from sqlalchemy.orm import object_session
        from . import privacy_rules as PR
        db = object_session(u)
        if db is None: return True
        with db.no_autoflush: v["seen_rule_on"] = PR.on(db, "lastseen", 4)
    return v["seen_rule_on"]


def _viewer_blocks(u: M.User, v: dict) -> set[str]:
    """Blocks either way of the request's viewer, loaded once per request (v is that request's viewer dict): a list costs one query."""
    if "blocks" not in v:
        from sqlalchemy.orm import object_session
        db = object_session(u)
        if db is None: return {u.id}   # can't check: show nothing
        with db.no_autoflush: v["blocks"] = blocked_ids(db, v["id"])
    return v["blocks"]


def blocked_ids(db, uid) -> set[str]:
    """Both directions, one query: people uid blocked and people who blocked uid."""
    uid = uid if isinstance(uid, str) else uid.id
    return {t if a == uid else a for a, t in db.execute(select(M.Edge.user_id, M.Edge.target).where(M.Edge.kind == "block", or_(M.Edge.user_id == uid, M.Edge.target == uid)))}

def mood_drop(u: M.User) -> dict | None:
    md = (u.profile or {}).get("moodDrop")
    if not md or md.get("at", 0) <= M.now_ms() - DAY: return None
    from .profile_parts import line_shown      # who may see it: the person's own choice
    return md if line_shown(u) else None

def photo_rule(u: M.User) -> str:
    """everyone | nobody | friends. Any other stored value counts as friends, in single lookups and lists alike."""
    w = (((u.settings or {}).get("hush") or {}).get("photoVisibility")) or "everyone"
    return w if w in ("everyone", "nobody") else "friends"

def photo_visible(u: M.User, friends: set | None = None) -> bool:
    """Hush photoVisibility: may the current viewer see u's chat photo? Lists pass `friends` (see photo_friends) to avoid a query each."""
    w = photo_rule(u)
    v = VIEWER.get()
    if v and v["id"] == u.id: return True
    if v and v["id"] in photo_hidden_from(u): return False      # R163 "except these people", whatever the rule says
    if w == "everyone": return True
    if w == "nobody" or not v: return False
    if friends is not None: return u.id in friends
    from sqlalchemy.orm import object_session
    db = object_session(u)
    return bool(db) and are_friends(db, u.id, v["id"])

def photo_hidden_from(u: M.User):
    """hush.photoHideFrom: people who never see this person's chat photo. Unreadable: hidden from everybody (user_json HideAll)."""
    from .user_json import HideAll
    h = ((u.settings or {}).get("hush") or {}).get("photoHideFrom")
    return HideAll() if h is not None and not (isinstance(h, list) and all(isinstance(x, str) for x in h)) else HideAll() if h and "*" in h else set(h or [])

def publish_as(publish, uids, evt: dict, key: str, u: M.User) -> None:
    """A realtime frame that carries u's user_json (made in u's own request, so u's photo is in it) under `key`: the people on u's
    hush.photoHideFrom get the same frame without the photo. publish is realtime.publish (passed in: no import cycle)."""
    hid = photo_hidden_from(u); uids = list(uids or [])
    them = [i for i in uids if i in hid]; rest = [i for i in uids if i not in hid]
    if rest: publish(rest, evt)
    if them: publish(them, {**evt, key: {**(evt.get(key) or {}), "avatar": None}})

def glow_photo(u: M.User, friends: set | None = None) -> str | None:
    """Photo for Glow content: the Glow one, else the Hush one only for people its photoVisibility allows."""
    if u.avatar_social: return u.avatar_social
    return u.avatar_chat if u.avatar_chat and photo_visible(u, friends) else None

def short_shown(u: M.User) -> str | None:
    if getattr(u, "short_id", None) is None: return None      # most accounts today: nothing is asked
    from .short_id import shown; return shown(u)

def photo_friends(db: Session, users: list) -> set:
    """Which of these "friends only" Hush photos the viewer may see: one query, and none when nobody on the list needs it."""
    v = VIEWER.get()
    ids = [x.id for x in users if not x.avatar_social and x.avatar_chat and photo_rule(x) == "friends"]
    if not v or not ids: return set()
    return set(db.scalars(select(M.Friend.user_id).where(M.Friend.user_id.in_(ids), M.Friend.friend_id == v["id"])))

def people(db: Session, ids) -> list:
    """Before a list asks db.get(M.User, …) for each row: all of them in one query. Keep the answer in a name until the list is made, because SQLAlchemy forgets rows nobody holds."""
    ids = {i for i in ids if i}
    return db.scalars(select(M.User).where(M.User.id.in_(ids))).all() if ids else []

def user_json(u: M.User) -> dict:
    p = prof(u)
    if u.avatar_chat and not photo_visible(u):
        return {"id": u.id, "handle": u.handle, "name": u.name, "hue": u.hue, "bio": p["chat_bio"], "verified": bool(u.verified), "mood": p["mood"],
                "avatar": u.avatar_social if MODULE.get() != "chat" else None, "lastSeen": last_seen_for(u), "moodDrop": mood_drop(u), "shortId": short_shown(u)}
    return {"id": u.id, "handle": u.handle, "name": u.name, "hue": u.hue, "bio": p["chat_bio"], "verified": bool(u.verified), "mood": p["mood"],
            "avatar": avatar_for(u), "lastSeen": last_seen_for(u), "moodDrop": mood_drop(u), "shortId": short_shown(u)}   # R138: only while features.short_id is ON

# Blocking someone leaves the friendship and the follows where they are, so whoever asks for them asks for the block too, here.
def are_friends(db: Session, a: str, b: str) -> bool: return db.get(M.Friend, (a, b)) is not None and not blocked_between(db, a, b)
def _not_blocked(col, uid: str):
    return col.not_in(select(M.Edge.target).where(M.Edge.user_id == uid, M.Edge.kind == "block")) & col.not_in(select(M.Edge.user_id).where(M.Edge.target == uid, M.Edge.kind == "block"))
def friends_of(db: Session, uid: str) -> list[str]:
    """The friends of this person, without those blocked by either of them."""
    return list(db.scalars(select(M.Friend.friend_id).where(M.Friend.user_id == uid, _not_blocked(M.Friend.friend_id, uid))))
def followed_by(db: Session, uid: str) -> list[str]:
    """Whom this person follows, without those blocked by either of them."""
    return list(db.scalars(select(M.Edge.target).where(M.Edge.user_id == uid, M.Edge.kind == "follow", _not_blocked(M.Edge.target, uid))))

def pending_deletion_ids(db: Session) -> set:
    """People whose account deletion is waiting (the grace days, or an erasure hold), and self-deactivated accounts: hidden from everyone, as if already gone,
    until they cancel. One query per request (cached on the session); cancel and request clear the cache."""
    k = "vl_pending_deletion"
    if k not in db.info:
        ids = set(db.scalars(select(M.PrivacyRequest.user_id).where(M.PrivacyRequest.kind == "deletion", M.PrivacyRequest.status == "scheduled")))
        db.info[k] = {u.id for u in db.scalars(select(M.User).where(M.User.id.in_(ids)))
                      if (u.settings or {}).get("deleteAt") and not (u.settings or {}).get("deletedAt")} if ids else set()
        from .leaving import deactivated_ids   # a self-deactivated account is hidden the same way until it signs in again: from the list beside users (leaving.DEACT), never a scan
        db.info[k] |= deactivated_ids(db)
    return db.info[k]

def forget_pending_deletion(db: Session): db.info.pop("vl_pending_deletion", None); db.info.pop("vl_pending_known", None)


class Pending:
    """`x in pending(db)`: pending_deletion_ids() asked about the people in hand (scale: not every scheduled deletion and deactivated account per
    request). Known answers are kept on the session (one request), cleared with forget_pending_deletion. load(ids) = two keyed queries."""
    def __init__(self, db: Session):
        self.db = db; self.known = db.info.setdefault("vl_pending_known", {})

    def load(self, ids) -> "Pending":
        ids = {i for i in ids if isinstance(i, str) and i and i not in self.known}
        if ids:
            from .leaving import DEACT
            from .db import among
            sched = {u.id for u in self.db.scalars(select(M.User).where(among(M.User.id, ids), M.User.id.in_(
                        select(M.PrivacyRequest.user_id).where(M.PrivacyRequest.kind == "deletion", M.PrivacyRequest.status == "scheduled"))))
                     if (u.settings or {}).get("deleteAt") and not (u.settings or {}).get("deletedAt")}
            deact = set(self.db.scalars(select(M.KV.key).where(M.KV.ns == DEACT, among(M.KV.key, ids))))
            for i in ids: self.known[i] = i in sched or i in deact
        return self

    def __contains__(self, i) -> bool:
        if i not in self.known: self.load({i})
        return bool(self.known.get(i, False))

    def _no(self, *a): raise TypeError("Pending answers `id in pending` only; pending_deletion_ids() is the whole set")
    __bool__ = __len__ = __iter__ = __or__ = __ror__ = __and__ = __rand__ = __sub__ = __rsub__ = _no


def pending(db: Session) -> Pending: return Pending(db)

def blocked_between(db: Session, a: str, b: str) -> bool:
    P = pending(db).load((a, b))
    if a in P or b in P: return True   # a pending deletion hides the account both ways (vibeloop3, 30 Nov)
    return db.scalar(select(M.Edge).where(M.Edge.kind == "block", or_(and_(M.Edge.user_id == a, M.Edge.target == b), and_(M.Edge.user_id == b, M.Edge.target == a)))) is not None

def blocked_with(db: Session, a: str, ids) -> set[str]:
    """Of `ids`, the ones in a block with `a` (either way), in ONE query; the same rule as blocked_between."""
    ids = {i for i in ids if i and i != a}
    if not ids: return set()
    P = pending(db).load(ids | {a})
    if a in P: return ids
    out = {i for i in ids if i in P}
    for x, y in db.execute(select(M.Edge.user_id, M.Edge.target).where(M.Edge.kind == "block", or_(and_(M.Edge.user_id == a, M.Edge.target.in_(ids)), and_(M.Edge.target == a, M.Edge.user_id.in_(ids))))):
        out.add(y if x == a else x)
    return out

def blocked_pair(db: Session, c: M.Conv) -> bool:
    """A chat of two who blocked each other, whichever of them: nothing new goes into it and nothing rings."""
    m = list(dict.fromkeys(c.members or [])); return not c.group and len(m) == 2 and blocked_between(db, m[0], m[1])

def can_message(db: Session, me: M.User, target: M.User):
    """Raise 403 if `me` may not start a conversation / friend request with `target`."""
    from .leaving import gone_for
    if blocked_between(db, me.id, target.id) or gone_for(me, target): raise HTTPException(403, "You can't message this person")      # new contact only: a chat that is there doesn't ask
    w = prof(target)["who_can_message"]
    if w == "nobody": raise HTTPException(403, "This person isn't accepting messages")
    from .social_more import keeps_away
    if keeps_away(db, target, me): raise HTTPException(403, "This person isn't accepting messages")      # a quiet time from strangers (features.calmTime): the same words, so nobody learns of it

def shown_params(n) -> dict | None:
    """As it goes out: whose name stands in a safety notice ("by") is for the erasure only."""
    return {k: v for k, v in n.params.items() if k != "by"} if n.kind == "safety" and isinstance(n.params, dict) else n.params

def chat_notice(db: Session, user_id: str, kind: str, title: str, body: str = "", route: str | None = None, params: dict | None = None):
    db.add(M.Notice(user_id=user_id, kind=kind, title=title[:200], body=body[:500], route=route, params=params, module="chat"))

def stopped(v) -> bool:
    """The value of an emergency stop that has a row. {"on": false}: running. Anything else, also what nobody can read: stopped, that is what it is there for."""
    return not (isinstance(v, dict) and v.get("on") is False)

def stop_row(db: Session, key: str) -> bool:
    """Read from the database, not from this session. The ROW is asked for: a stored null is a row nobody can read, not "no row"."""
    r = db.execute(select(M.KV.key, M.KV.value).where(M.KV.ns == "kill", M.KV.key == key)).first()
    return r is not None and stopped(r[1])

def publishing_open(db: Session) -> None:
    """The platform's emergency stop "all publishing": nothing new becomes visible to others. What is there stays; reading, editing a draft, deleting and private chats aren't touched."""
    if (flag := db.get(M.KV, ("kill", "publishing"))) and stopped(flag.value): raise HTTPException(503, "Publishing is paused by the platform. Nothing was posted: please try again later.")

PAYOUTS_STOPPED = "Payouts are stopped by the platform (kill switch). Nothing was sent or approved. What a provider already has is not affected."
def payouts_stopped(db: Session):
    """Call it once the payout's row is locked. Read from the database, not from this session: the switch may have been thrown while we waited."""
    from .pay_orders import PayError
    if stop_row(db, "payouts"): raise PayError(503, PAYOUTS_STOPPED, "payouts_stopped")

def kill_on(db: Session, key: str) -> bool:
    return stop_row(db, key)

LENS_KEYS = set("none,warm,cool,noir,neon,vintage,festival,city,mood,sparkle,chai,mint,dusk,blush,arctic,matcha,velvet,sunburst,citrus,ocean,lilac,ember,slate,peach,volt,cocoa,aurora,rosegold,midnight,polaroid,film,cinema,grid,vignette,glitch,heartframe,cinematic,portrait,natural,hushglow,lightleak,diwali,holi,pongal,onam,ugadi,eid,movie,zoomin,softblur,portraitblur".split(","))

def glow_off(db: Session, u: M.User) -> bool:
    """Glow is switched off for this person, or stopped. For paths outside middleware.SOCIAL_PREFIXES that also do something in Glow."""
    from .config_resolver import resolve
    return resolve(db, u)["modules"].get("social") is not True or stop_row(db, "social")

# What a shared search may show from each side: with a side off its results are left out, people and the rest still come.
SIDE_RESULTS = {"social": {"posts", "flicks", "blinks", "hashtags", "tags", "tag", "loops", "audio"}, "chat": {"hoods", "hood", "groups"}}

def sides_shut(db: Session, u: M.User | None) -> set[str]:
    """The result kinds of every side the admin switched off."""
    from .config_resolver import resolve
    m = resolve(db, u)["modules"]
    return {k for side, kinds in SIDE_RESULTS.items() if m.get(side) is not True for k in kinds}

def need_glow(db: Session, u: M.User) -> None:      # 403, not 503: the app would send a 503 again and again
    if glow_off(db, u): raise HTTPException(403, "Glow is switched off right now")

def side_off(db: Session, u: M.User | None, side: str) -> bool:
    """For what doesn't come in by an address (live frames): the side is switched off, or stopped by the platform."""
    from .config_resolver import resolve
    return resolve(db, u)["modules"].get(side) is not True or bool(stop_row(db, side))
