"""CAT10K M024 Notifications (catalogue 02301-02400) — adds to push.py's existing categories + quiet hours (no duplicates):
priority contacts (break through quiet hours and focus modes), mention-only groups, per-chat / per-contact sound and
vibration, and a Glow digest (social pushes batched into one summary push per interval). Stored in user.settings["notifRules"]."""
import copy, logging, time
from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as M, catalog10k as CAT
from .security import current_user

router = APIRouter(); log = logging.getLogger(__name__)
AREA = {"priority": 3, "groups": 4, "mention": 5, "sound": 8, "vibration": 9, "digest": 10}
SOUNDS = ("default", "chime", "pop", "drum", "bell", "none")
VIBES = ("default", "short", "long", "pulse", "off")
def on(db, k, app="hush", p=1): return CAT.enabled(CAT.state(db), CAT.item_id(24, AREA[k], p), app)
def need(db, k, p=1):
    st = CAT.state(db); i = CAT.item_id(24, AREA[k], p)
    if not (CAT.enabled(st, i, "hush") or CAT.enabled(st, i, "glow")): raise HTTPException(403, f"Feature {i} is turned off")
def rules(u) -> dict:
    return {"priority": [], "mentionOnly": [], "sounds": {}, "digest": {"on": False, "everyMin": 60}, **copy.deepcopy((u.settings or {}).get("notifRules") or {})}

def _conv(db, data):
    p = (data or {}).get("params") or {}; cid = p.get("convId") or p.get("id")
    return db.get(M.Conv, cid) if isinstance(cid, str) else None
def sender(db, u, data):
    p = (data or {}).get("params") or {}
    if p.get("from"): return p["from"]
    c = _conv(db, data)
    if c is not None and not c.group: return next((m for m in c.members or [] if m != u.id), None)
    return None

def is_priority(db, u, module, data) -> bool:
    app = "glow" if module == "social" else "hush"
    s = sender(db, u, data); return bool(s) and on(db, "priority", app) and s in rules(u)["priority"]

def allow(db, u, kind, module, data) -> bool:
    """mention-only groups: in listed groups only @mentions push."""
    c = _conv(db, data)
    if c is not None and c.group and c.id in rules(u)["mentionOnly"] and on(db, "mention") and kind != "mention": return False
    return True

def style(db, u, data) -> tuple[str, str]:
    """(sound, vibration) for this push: chat override, else contact override, else default."""
    r = rules(u)["sounds"]; c = _conv(db, data); s = sender(db, u, data)
    o = (r.get(f"chat:{c.id}") if c is not None else None) or (r.get(f"contact:{s}") if s else None) or {}
    snd = o.get("sound", "default") if on(db, "sound", p=3 if c is not None else 4) else "default"
    vib = o.get("vibration", "default") if on(db, "vibration", p=3 if c is not None else 4) else "default"
    return snd, vib

def digest_of(db, u) -> dict:
    """The rule made here, or else "Daily digest" of Wellbeing: once a day."""
    from .routes_wellbeing import daily_digest
    d = rules(u)["digest"]; return d if d.get("on") or not daily_digest(db, u) else {"on": True, "everyMin": 1440}

def hold_for_digest(db, u, kind, module, title) -> bool:
    """Glow social pushes go into the digest when it is on. True = held (do not send now)."""
    from .push import CATEGORY
    d = digest_of(db, u)
    if module != "social" or not d.get("on") or not on(db, "digest", "glow") or CATEGORY.get(kind) != "social": return False
    r = db.get(M.KV, ("notif_digest", u.id), with_for_update=True); v = dict(r.value) if r else {"items": [], "since": int(time.time() * 1000)}
    v["items"] = (v["items"] + [title[:80]])[-50:]; db.merge(M.KV(ns="notif_digest", key=u.id, value=v)); db.commit(); return True

# R72 (vibeloop8): pushes that quiet hours kept back are delivered after the window as one summary, not lost. features.quietHoldDeliver, OFF.
_B = __import__("app.config_resolver", fromlist=["BASE"]).BASE["features"]; _B.setdefault("quietHoldDeliver", False); _B.setdefault("creatorHeart", False)   # R72, both OFF
QUIET_NS, QUIET_MAX = "quiet_held", 30

def hold_for_quiet(db, u, kind: str, title: str) -> None:
    """Called when quiet hours stop a push. Safety alarms and security never get here (force). Titles only, at most 30 kept.
    db is push._send's own session (it opens SessionLocal), never a caller's request transaction: committing here commits nothing of theirs."""
    from .realtime import feature
    if not feature(db, u, "quietHoldDeliver"): return
    r = db.get(M.KV, (QUIET_NS, u.id), with_for_update=True); v = dict(r.value) if r and isinstance(r.value, dict) else {"items": [], "since": int(time.time() * 1000)}
    v["items"] = (list(v.get("items") or []) + [{"kind": kind[:20], "title": title[:80]}])[-QUIET_MAX:]
    if r: r.value = v
    else: db.add(M.KV(ns=QUIET_NS, key=u.id, value=v))
    db.commit()

_few = lambda titles: "; ".join(titles[:3]) + (f" and {len(titles) - 3} more" if len(titles) > 3 else "")   # noqa: E731
_items = M.KV.value["items"]
_HAS_ITEMS = case((func.json_typeof(_items) == "array", func.json_array_length(_items)), else_=0) > 0      # the length of something else would fail the whole query
_AT: dict[str, str] = {}      # where the last run stopped

def _pages(db: Session, ns: str, *more, size: int = 500, seconds: float = 10):
    """(rows held for this run, their people) by 500. A run that takes too long goes on from there next time, so everybody's turn comes."""
    end = time.monotonic() + seconds; at = _AT.pop(ns, "")
    while rows := db.scalars(select(M.KV).where(M.KV.ns == ns, M.KV.key > at, *more).order_by(M.KV.key).limit(size).with_for_update(skip_locked=True).execution_options(populate_existing=True)).all():
        at = rows[-1].key; yield rows, {u.id: u for u in db.scalars(select(M.User).where(M.User.id.in_([r.key for r in rows])))}
        if time.monotonic() > end: _AT[ns] = at; return

def quiet_due(db: Session) -> int:
    """After a person's quiet hours: one push saying what came in. Runs with the digest (routes_schedule)."""
    from . import push
    n = 0
    for rows, who in _pages(db, QUIET_NS):
        out = []
        for r in rows:
            try:
                u = who.get(r.key); v = r.value if isinstance(r.value, dict) else {}
                if not u or u.suspended or (u.settings or {}).get("deletedAt") or not v.get("items"):
                    db.delete(r); continue
                if push.in_quiet_hours(u.settings or {}): continue           # still quiet: keep holding
                titles = [i.get("title", "") for i in v["items"] if isinstance(i, dict)]
                out.append((u.id, f"{len(titles)} notifications during quiet hours", _few(titles))); db.delete(r)
            except (AttributeError, KeyError, TypeError, ValueError): log.exception("quiet summary: one person's row was skipped")
        db.commit()
        # the normal path, not force (vibeloop2): a pause, push off, a muted category or a focus mode set since still stops it; only quiet hours are over
        for uid, title, body in out: push.queue(uid, "digest", title, body, {"route": "Notifications", "kind": "quiet"})
        n += len(out)
    return n

def bundle_ready(d: dict, waiting: int, waited_ms: int) -> bool:
    """Audit E/036: the bundle goes out after its time, or earlier once enough updates wait (atCount, 0 = by time only)."""
    n = d.get("atCount"); n = n if isinstance(n, int) else 0
    return waited_ms >= int(d.get("everyMin", 60)) * 60_000 or (n > 0 and waiting >= n)

# R71: the daily bundle comes when this person usually reads (features.digestHour, OFF, and their own choice digest.usual). Kept: how often they marked
# notifications as read in each of the 24 hours (UTC, so no place or time zone is needed). Switching it off deletes that.
_B.setdefault("digestHour", False); HOURS, ENOUGH, HOUR = "read_hours", 5, 3_600_000

def _may_count(db: Session, u: M.User) -> bool:
    """Adults only: for a child it could count as following what they do."""
    from .realtime import feature
    from .adult import is_known_adult
    return bool(feature(db, u, "digestHour")) and is_known_adult(u)

def noted(db: Session, u: M.User) -> None:
    """The person marked notifications as read. Caller commits."""
    if not rules(u)["digest"].get("usual") or not _may_count(db, u): return
    from .kvutil import kv_lock
    r = kv_lock(db, HOURS, u.id); h = list((r.value or {}).get("h") or [0] * 24); h[time.gmtime().tm_hour] += 1
    r.value = {"h": [x // 2 for x in h] if sum(h) > 60 else h}      # what they do now counts more than last year

def usual_hour(h: list[int]) -> int | None: return max(range(24), key=lambda i: h[i] * 2 + h[i - 1] + h[(i + 1) % 24]) if sum(h) >= ENOUGH else None

def daily_ready(hour: int, now_hour: int, waited_ms: int) -> bool:
    """At their hour, though not twice within twelve hours; never later than a day and a half."""
    return waited_ms >= 36 * HOUR or (now_hour == hour and waited_ms >= 12 * HOUR)

def _hour_of(db: Session, u: M.User, d: dict) -> int | None:
    if not d.get("usual") or d.get("everyMin") != 1440 or not _may_count(db, u): return None
    r = db.get(M.KV, (HOURS, u.id)); return usual_hour((r.value or {}).get("h") or []) if r else None

def _digest_ready(db: Session, u: M.User | None, v: dict, t: int) -> bool:
    from .realtime import feature
    from .routes_wellbeing import quiet_now
    if not u or not v.get("items"): return False
    d = digest_of(db, u)
    if d.get("atCount") and not feature(db, u, "pushBundles"): d = {**d, "atCount": 0}      # switched off since: by time only
    waited = t - int(v.get("since", t)); full = d.get("atCount") and len(v["items"]) >= d["atCount"]
    hour = None if full else _hour_of(db, u, d)
    due = bundle_ready(d, len(v["items"]), waited) if hour is None else daily_ready(hour, time.gmtime(t / 1000).tm_hour, waited)
    return due and not quiet_now(db, u)      # in quiet time it goes out afterwards, nothing is lost

def digest_due(db: Session) -> int:
    from . import push
    from .routes_wellbeing import quiet_now
    t = int(time.time() * 1000); n = 0
    for rows, who in _pages(db, "notif_digest", _HAS_ITEMS):
        out = []
        for r in rows:
            try:
                u = who.get(r.key); v = r.value or {}
                if not _digest_ready(db, u, v, t): continue
                out.append((u.id, f"{len(v['items'])} updates on Glow", _few(v["items"]))); r.value = {"items": [], "since": t}
            except (AttributeError, KeyError, TypeError, ValueError): log.exception("digest: one person's row was skipped")
        db.commit()
        for uid, title, body in out: push.queue(uid, "digest", title, body, {"route": "Notifications", "kind": "digest"}, force=True)
        n += len(out)
    return n

@router.get("/me/notif-rules")
def get_rules(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    return {**rules(u), "options": {"sounds": SOUNDS, "vibrations": VIBES, "usual": _may_count(db, u)}}

@router.put("/me/notif-rules")
def put_rules(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_account import fresh_settings; fresh_settings(db, u)
    r = rules(u)
    def ids(v, name, model):      # only what is new is asked: somebody who was deleted since doesn't stop every later change, they fall out of the list
        if not isinstance(v, list) or len(v) > 100 or not all(isinstance(x, str) for x in v): raise HTTPException(400, f"{name}: up to 100 ids")
        v = list(dict.fromkeys(v))
        known = set(db.scalars(select(model.id).where(model.id.in_(v))))
        if any(x not in known and x not in r[name] for x in v): raise HTTPException(400, f"{name}: unknown id")
        return [x for x in v if x in known]
    if "priority" in b: need(db, "priority", 4); r["priority"] = ids(b["priority"], "priority", M.User)
    if "mentionOnly" in b:
        need(db, "mention", 5); v = ids(b["mentionOnly"], "mentionOnly", M.Conv)
        mine = lambda x: (c := db.get(M.Conv, x)) is not None and c.group and u.id in (c.members or [])
        if any(not mine(x) and x not in r["mentionOnly"] for x in v): raise HTTPException(400, "mentionOnly: your groups only")
        r["mentionOnly"] = [x for x in v if mine(x)]
    if "sound" in b:  # {"scope": "chat"|"contact", "id": "...", "sound"?: ..., "vibration"?: ..., "clear"?: true}
        o = b["sound"] or {}; sc = o.get("scope")
        if sc not in ("chat", "contact") or not isinstance(o.get("id"), str) or not 0 < len(o["id"]) <= 64: raise HTTPException(400, "sound: scope chat|contact + id")
        key = f"{sc}:{o['id']}"
        if o.get("clear"): r["sounds"].pop(key, None)
        else:
            val = dict(r["sounds"].get(key) or {})
            if "sound" in o:
                need(db, "sound", 3 if sc == "chat" else 4)
                if o["sound"] not in SOUNDS: raise HTTPException(400, f"sound one of {SOUNDS}")
                val["sound"] = o["sound"]
            if "vibration" in o:
                need(db, "vibration", 3 if sc == "chat" else 4)
                if o["vibration"] not in VIBES: raise HTTPException(400, f"vibration one of {VIBES}")
                val["vibration"] = o["vibration"]
            if len(r["sounds"]) >= 300 and key not in r["sounds"]: raise HTTPException(400, "override limit")
            r["sounds"][key] = val
    if "digest" in b:
        need(db, "digest", 2); d = b["digest"] or {}
        every = d.get("everyMin", r["digest"].get("everyMin", 60))
        if every not in (30, 60, 180, 360, 720, 1440): raise HTTPException(400, "everyMin 30|60|180|360|720|1440")
        at = d.get("atCount", r["digest"].get("atCount", 0))
        if type(at) is not int or at not in (0, 5, 10, 20): raise HTTPException(400, "atCount 0|5|10|20")
        if at and "atCount" in d:
            from .realtime import feature
            if not feature(db, u, "pushBundles"): raise HTTPException(403, "Not enabled")
        usual = d.get("usual", r["digest"].get("usual", False))
        if type(usual) is not bool: raise HTTPException(400, "usual true|false")
        if usual and "usual" in d:
            if not _may_count(db, u): raise HTTPException(403, "Not enabled")
        if not usual and (k := db.get(M.KV, (HOURS, u.id))): db.delete(k)
        r["digest"] = {"on": bool(d.get("on", r["digest"].get("on"))), "everyMin": every, **({"atCount": at} if at else {}), **({"usual": True} if usual else {})}
    u.settings = {**(u.settings or {}), "notifRules": r}; db.commit(); return r

@router.post("/me/notif-rules/item")
def put_item(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """{key: priority|mentionOnly, id, on}: one in or out, on what stands there NOW (two devices don't put back each other's change)."""
    from .private_account import fresh_settings; fresh_settings(db, u)
    k, i, on_ = b.get("key"), b.get("id"), b.get("on")
    if k not in ("priority", "mentionOnly") or not isinstance(i, str) or not 0 < len(i) <= 64 or not isinstance(on_, bool): raise HTTPException(400, "key priority|mentionOnly, id, on")
    v = rules(u)[k]; v = v if isinstance(v, list) else []
    return put_rules({k: [x for x in v if x != i] + ([i] if on_ else [])}, u, db)
