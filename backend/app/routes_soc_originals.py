"""Social roadmap originals (vlq #248), behind features.socOriginals (OFF by default). No migration: KV + existing tables.

  Secret Cheer (SOC-111) — private appreciation; the creator sees the words, never the sender.
    POST /users/{uid}/cheer {text}        3–200 chars; 5 a day per sender; not to yourself, not across a block, not from/to teens
    GET  /me/cheers                       cheers you received (no sender); PUT /me/cheers {on} turns receiving off
    POST /me/cheers/{cid}/report          hides it and queues it for staff with the sender kept server-side for abuse review
  First 100 Club (SOC-120) — recognition for a creator's earliest supporters, from real follow times (Edge kind=follow).
    GET  /users/{uid}/first100            the first 100 current followers in follow order (handles only) + whether you're in
  Color Day (SOC-115) — one daily colour prompt; posts join with the #colorday tag.
    GET  /colorday                        today's colour (IST) + recent public #colorday Drops
    PUT  /admin/colorday {days: {YYYY-MM-DD: {name, hex}}}   content perm; days without an entry use a built-in rotation
  60-Second Fame (SOC-114) — rotating spotlight for emerging creators (under 1,000 followers, a public Drop in the last
  7 days, not suspended, not teens). The pick changes every 60 seconds and is the same for everyone.
    GET  /fame                            {creator, post, endsAt}
  Local Talent (150 list #80) — emerging creators of the reader's own state who asked to be shown there.
    GET  /fame/local · PUT /fame/local {on}"""
import time
from datetime import date
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Body, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from .kvutil import kv_lock
from . import models as M
from .security import current_user, audit
from .perms import perm

BASE["features"].setdefault("socOriginals", False)
router = APIRouter()
STAFF = perm("content")
IST = 19800
WEEK = 7 * 86_400_000
ROTATION = [("Sunrise orange", "#FF8A3D"), ("Peacock blue", "#1F6FB2"), ("Leaf green", "#3BA55C"), ("Marigold", "#F2B807"),
            ("Kumkum red", "#D7263D"), ("Lotus pink", "#E86A92"), ("Monsoon grey", "#6B7A8F")]


def _gate(db, u):
    from .realtime import feature
    if not feature(db, u, "socOriginals"): raise HTTPException(404, "Not available")


def _kv(db, ns, key, default):
    r = db.get(M.KV, (ns, key)); return r.value if r and r.value is not None else default


def _put(db, ns, key, value):
    r = db.get(M.KV, (ns, key))
    if r: r.value = value
    else: db.add(M.KV(ns=ns, key=key, value=value))
    db.flush()


def _teen(u):
    from .routes_trust import is_teen
    return is_teen(u)


def _today():
    return time.strftime("%Y-%m-%d", time.gmtime(time.time() + IST))


# ---- Secret Cheer ----
@router.post("/users/{uid}/cheer")
def cheer(uid: str, b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); to = db.get(M.User, uid)
    if not to or to.id == u.id: raise HTTPException(404, "User not found")
    from .v2common import blocked_between
    if blocked_between(db, u.id, to.id) or _teen(u) or _teen(to): raise HTTPException(404, "User not found")
    if not _kv(db, "cheer", f"on:{to.id}", {"on": True})["on"]: raise HTTPException(403, "This person isn't taking cheers")
    t = (b.get("text") or "").strip()
    if not 3 <= len(t) <= 200: raise HTTPException(400, "A cheer is 3–200 characters")
    if _kv(db, "cheer", f"stop:{u.id}", None): raise HTTPException(403, "You can't send cheers: some were reported. Contact Support if you think this is a mistake.")
    day = _today(); n = _kv(db, "cheer", f"n:{u.id}:{day}", {"n": 0})["n"]
    if n >= 5: raise HTTPException(429, "You can send 5 cheers a day")
    box = _kv(db, "cheer", f"box:{to.id}", {"items": []})["items"]
    c = {"id": M.nid("chr"), "text": t, "from": u.id, "at": M.now_ms(), "hidden": False}
    _put(db, "cheer", f"box:{to.id}", {"items": [*box, c][-300:]}); _put(db, "cheer", f"n:{u.id}:{day}", {"n": n + 1})
    db.add(M.Notice(user_id=to.id, kind="system", title="Someone sent you a secret cheer", body=t[:120], route="Cheers"))
    db.commit(); return {"ok": True, "left": 4 - n}


@router.get("/me/cheers")
def my_cheers(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); box = _kv(db, "cheer", f"box:{u.id}", {"items": []})["items"]
    return {"on": _kv(db, "cheer", f"on:{u.id}", {"on": True})["on"],
            "items": [{"id": c["id"], "text": c["text"], "at": c["at"]} for c in reversed(box) if not c.get("hidden")]}


@router.put("/me/cheers")
def set_cheers(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); on = bool(b.get("on")); _put(db, "cheer", f"on:{u.id}", {"on": on}); db.commit(); return {"on": on}


@router.post("/me/cheers/{cid}/report")
def report_cheer(cid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); box = [dict(c) for c in _kv(db, "cheer", f"box:{u.id}", {"items": []})["items"]]
    c = next((c for c in box if c["id"] == cid), None)
    if not c: raise HTTPException(404, "Cheer not found")
    c["hidden"] = True; _put(db, "cheer", f"box:{u.id}", {"items": box})
    row = kv_lock(db, "cheer", "reports", {"items": []})      # staff may be closing one just now
    q = (row.value or {}).get("items") or []
    row.value = {"items": [*q, {"cheer": cid, "to": u.id, "from": c["from"], "text": c["text"], "at": M.now_ms()}][-1000:]}
    audit(db, u.handle, "cheer.report", cid); db.commit(); return {"ok": True}


@router.get("/admin/cheers/reports")
def cheer_reports(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Only staff see who sent it: the person who got the cheer never does."""
    items = [i for i in _kv(db, "cheer", "reports", {"items": []})["items"] if i["to"] != a.id]      # nor does staff who got one; somebody else decides
    ids = {i[k] for i in items for k in ("from", "to")}
    names = dict(db.execute(select(M.User.id, M.User.handle).where(M.User.id.in_(ids))).all()) if ids else {}
    off = {k.key[5:]: [t["text"] for t in (k.value or {}).get("items", []) if t["to"] != a.id] for k in db.scalars(select(M.KV).where(M.KV.ns == "cheer", M.KV.key.startswith("stop:", autoescape=True)).limit(500))}
    return {"items": [{**i, "sender": names.get(i["from"]), "receiver": names.get(i["to"])} for i in items],
            "stopped": [{"id": i, "handle": h, "texts": off[i]} for i, h in db.execute(select(M.User.id, M.User.handle).where(M.User.id.in_(off)).order_by(M.User.handle)).all()] if off else []}


class CheerAct(BaseModel):
    action: Literal["close", "stop"]
    reason: str = Field(min_length=3, max_length=300)


@router.post("/admin/cheers/reports/{cid}")
def decide_cheer(cid: str, b: CheerAct, a: M.User = Depends(perm("moderation.write")), db: Session = Depends(get_db)):
    """close: nothing wrong, the report goes. stop: the sender can't send cheers any more, all reports on them go."""
    r = kv_lock(db, "cheer", "reports", {"items": []}); items = (r.value or {}).get("items") or []; it = next((i for i in items if i["cheer"] == cid), None)
    if not it: raise HTTPException(404, "Report not found")
    if a.id in (it["from"], it["to"]): raise HTTPException(403, "Somebody else has to decide about your own cheers")
    if b.action == "stop":
        had = _kv(db, "cheer", f"stop:{it['from']}", None)      # what was reported stays with the stop, so that an appeal can be judged
        _put(db, "cheer", f"stop:{it['from']}", {"at": (had or {}).get("at") or M.now_ms(), "items": [*(had or {}).get("items", []), *[{"text": i["text"], "to": i["to"], "at": i["at"]} for i in items if i["from"] == it["from"]]][-50:]})
        if not had:
            db.add(M.Notice(user_id=it["from"], kind="system", title="You can't send secret cheers any more", body="Some of them were reported. Contact Support if you think this is a mistake."))
        r.value = {"items": [i for i in items if i["from"] != it["from"]]}
    else: r.value = {"items": [i for i in items if i["cheer"] != cid]}
    audit(db, a.handle, f"cheer.{b.action}", f"{cid} {it['from']} {b.reason}"); db.commit(); return {"ok": True}


@router.delete("/admin/cheers/stopped/{uid}")
def allow_cheers(uid: str, reason: str = Query(min_length=3, max_length=300), a: M.User = Depends(perm("moderation.write")), db: Session = Depends(get_db)):
    k = db.get(M.KV, ("cheer", f"stop:{uid}"))
    if not k: raise HTTPException(404, "They can send cheers")
    if uid == a.id: raise HTTPException(403, "Somebody else has to decide about your own cheers")
    db.delete(k); audit(db, a.handle, "cheer.allow", f"{uid} {reason}"); db.commit(); return {"ok": True}


# ---- First 100 Club ----
@router.get("/users/{uid}/first100")
def first100(uid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u)
    from .routes_feed import blocked_ids
    from .routes_v6 import hidden_private
    hide, hid = __import__("app.leaving", fromlist=["Blocked"]).Blocked(db, u.id), hidden_private(db, u)
    t = db.get(M.User, uid)
    from .leaving import hidden_from
    if not t or uid in hide or t.suspended or (t.settings or {}).get("deletedAt") or hidden_from(u, t): raise HTTPException(404, "User not found")
    rows = db.execute(select(M.Edge.user_id).where(M.Edge.kind == "follow", M.Edge.target == uid).order_by(M.Edge.at, M.Edge.user_id).limit(100)).scalars().all()
    users = {x.id: x for x in db.scalars(select(M.User).where(M.User.id.in_(rows)))} if rows else {}
    fans = [i for i in rows if i in users and not _teen(users[i])]; hid.load([uid, *fans]); hide.load([uid, *fans])
    shown = [] if uid in hid else [{"handle": users[i].handle, "name": users[i].name} for i in fans
             if i not in hide and i not in hid and not users[i].suspended and not (users[i].settings or {}).get("deletedAt")]   # a number names nobody; names only as the viewer may see them
    return {"count": len(fans), "members": shown, "youreIn": u.id in rows}


# ---- Color Day ----
def color_of(db, day: str):
    d = _kv(db, "appcfg", "colorday", {"days": {}})["days"].get(day)
    if d: return {"name": d["name"], "hex": d["hex"]}
    n, h = ROTATION[int(day.replace("-", "")) % len(ROTATION)]; return {"name": n, "hex": h}


@router.get("/colorday")
def colorday(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); day = _today(); since = M.now_ms() - 86_400_000
    posts = db.scalars(select(M.Post).where(M.Post.at >= since, M.Post.hidden == False, M.Post.audience == "public").order_by(M.Post.at.desc()).limit(300)).all()
    from .routes_feed import blocked_ids, can_see
    from .routes_v6 import hidden_private
    hide, hid = __import__("app.leaving", fromlist=["Blocked"]).Blocked(db, u.id).load(p.author_id for p in posts), hidden_private(db, u).load(p.author_id for p in posts)
    ids = [p.id for p in posts if p.author_id not in hide and can_see(db, p, u, hidden=hid) and "colorday" in [str(t).lower().lstrip("#") for t in (p.tags or [])]][:30]
    return {"day": day, "color": color_of(db, day), "tag": "#colorday", "posts": ids}


@router.get("/admin/colorday")
def colour_days(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """Today and the next 13 days, with what people will see. own: set by staff; the others follow the built-in order."""
    own = _kv(db, "appcfg", "colorday", {"days": {}})["days"]; days = [time.strftime("%Y-%m-%d", time.gmtime(time.time() + IST + 86_400 * i)) for i in range(14)]
    return [{"day": d, **color_of(db, d), "own": d in own} for d in days]


class ColourDay(BaseModel):
    day: date
    name: str | None = Field(default=None, min_length=2, max_length=30)
    hex: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")


@router.patch("/admin/colorday")
def set_one_day(b: ColourDay, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """One day, so that two people setting different days keep both. Without a name and a colour the day follows the built-in order again."""
    if (b.name is None) != (b.hex is None): raise HTTPException(400, "A day needs a name and a colour")
    day = b.day.isoformat()
    if day < _today(): raise HTTPException(400, "That day is over")
    r = db.get(M.KV, ("appcfg", "colorday"), with_for_update=True, populate_existing=True)
    days = {k: v for k, v in (((r.value or {}).get("days") or {}) if r else {}).items() if k != day and k >= _today()}
    if b.name is not None: days[day] = {"name": b.name.strip(), "hex": b.hex}
    if len(days) > 400: raise HTTPException(400, "400 days at most")
    _put(db, "appcfg", "colorday", {"days": days}); audit(db, a.handle, "colorday.set", f"{day} {b.name or 'built-in'}"); db.commit(); return {"day": day, **color_of(db, day), "own": b.name is not None}


@router.put("/admin/colorday")
def set_colorday(b: dict = Body(...), a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    import re
    days = b.get("days") or {}
    if not isinstance(days, dict) or len(days) > 400: raise HTTPException(400, "days must be an object")
    for k, v in days.items():
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", k) or not isinstance(v, dict) or not re.fullmatch(r"#[0-9a-fA-F]{6}", str(v.get("hex", ""))) or not 2 <= len(str(v.get("name", ""))) <= 30:
            raise HTTPException(400, f"{k}: needs name (2–30) and hex #RRGGBB")
    _put(db, "appcfg", "colorday", {"days": {k: {"name": v["name"], "hex": v["hex"]} for k, v in days.items()}})
    audit(db, a.handle, "colorday.set", str(len(days))); db.commit(); return {"days": len(days)}


# ---- 60-Second Fame ----
@router.get("/fame")
def fame(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    _gate(db, u); slot = int(time.time() // 60)
    # The newest public Drops, not all of the week's: the same work for a thousand people as for ten million. Those from before this minute first, so that the pick stays the same within it.
    q = select(M.Post.author_id).where(M.Post.at >= M.now_ms() - WEEK, M.Post.hidden == False, M.Post.audience == "public").order_by(M.Post.at.desc()).limit(2000)  # noqa: E712
    cands = _emerging(db, set(db.scalars(q.where(M.Post.at < slot * 60_000)))) or _emerging(db, set(db.scalars(q)))
    if not cands: return {"creator": None, "post": None, "endsAt": (slot + 1) * 60_000}
    x = cands[slot % len(cands)]
    p = db.scalar(select(M.Post).where(M.Post.author_id == x.id, M.Post.hidden == False, M.Post.audience == "public").order_by(M.Post.at.desc()).limit(1))
    return {"creator": {"id": x.id, "handle": x.handle, "name": x.name}, "post": p.id if p else None, "endsAt": (slot + 1) * 60_000}


def _emerging(db: Session, ids: set[str]) -> list[M.User]:
    """Those of them who may be shown to everyone and have under 1,000 followers, by id."""
    from .leaving import gone_for
    from .private_account import is_private
    if not ids: return []
    ok = [x for x in db.scalars(select(M.User).where(M.User.id.in_(ids)).order_by(M.User.id)) if not (gone_for(None, x) or _teen(x) or is_private(x))]
    n = dict(db.execute(select(M.Edge.target, func.count()).where(M.Edge.kind == "follow", M.Edge.target.in_([x.id for x in ok])).group_by(M.Edge.target)).tuples().all())
    return [x for x in ok if n.get(x.id, 0) < 1000]


# ---- Local Talent (150 list #80) ----
TALENT = "localtalent"      # KV key "<state>:<uid>": only people who asked to be shown in their state (a state is private account data)

def _home(u: M.User) -> str | None:
    from .india_states import codes
    return min(codes(u.state), default=None)

@router.get("/fame/local")
def local_talent(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    """Up to 20 emerging creators of my own state, other ones each day."""
    import hashlib
    _gate(db, u); st = _home(u)
    if not st: return {"state": None, "on": False, "canJoin": False, "creators": []}
    day = _today(); start = f"{st}:usr_{hashlib.sha256(f'{day}{st}'.encode()).hexdigest()[:4]}"; q = select(M.KV.key).where(M.KV.ns == TALENT, M.KV.key.startswith(st + ":", autoescape=True)).order_by(M.KV.key).limit(100)
    keys = list(db.scalars(q.where(M.KV.key >= start)))
    if len(keys) < 100: keys += db.scalars(q.where(M.KV.key < start).limit(100 - len(keys)))
    ids = [k.partition(":")[2] for k in keys]
    posts = {a: p for a, p in db.execute(select(M.Post.author_id, M.Post.id).distinct(M.Post.author_id).where(M.Post.author_id.in_(ids), M.Post.at >= M.now_ms() - WEEK, M.Post.hidden == False, M.Post.audience == "public").order_by(M.Post.author_id, M.Post.at.desc())).tuples()} if ids else {}  # noqa: E712
    from .adult import is_known_adult
    from .leaving import Blocked
    hide = Blocked(db, u.id).load(posts); ok = {x.id: x for x in _emerging(db, set(posts)) if x.id not in hide and x.id != u.id and _home(x) == st and is_known_adult(x)}      # moved away: no longer in this list
    return {"state": st, "on": db.get(M.KV, (TALENT, f"{st}:{u.id}")) is not None, "canJoin": _may_join(u),
            "creators": [{"id": i, "handle": ok[i].handle, "name": ok[i].name, "post": posts[i]} for i in ids if i in ok][:20]}

def _may_join(u: M.User) -> bool:
    from .adult import is_known_adult
    from .private_account import is_private
    return is_known_adult(u) and not is_private(u)

@router.put("/fame/local")
def join_local_talent(b: dict = Body(...), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from sqlalchemy import delete
    from sqlalchemy.dialects.postgresql import insert
    from .geo_india import STATES
    from .india_states import PAIRS
    st = _home(u); on = b.get("on")
    if not isinstance(on, bool): raise HTTPException(422, "on must be true or false")
    if on: _gate(db, u)      # taking it back always works
    if on and not st: raise HTTPException(409, "Add your state to your profile first")
    if on and not _may_join(u): raise HTTPException(403, "Only public accounts of adults can be shown")
    db.execute(delete(M.KV).where(M.KV.ns == TALENT, M.KV.key.in_([f"{c}:{u.id}" for c in {*(s[0] for s in STATES), *PAIRS, st} if c])))      # also the one of a state they lived in before
    if on: db.execute(insert(M.KV).values(ns=TALENT, key=f"{st}:{u.id}", value={"at": M.now_ms()}).on_conflict_do_nothing())
    db.commit(); return {"on": on}
