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
    GET  /fame                            {creator, post, endsAt}"""
import time
from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .db import get_db
from . import models as M
from .security import current_user, audit
from .perms import perm

BASE["features"].setdefault("socOriginals", False)
router = APIRouter()
STAFF = perm("content")
IST = 19800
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
    q = _kv(db, "cheer", "reports", {"items": []})["items"]
    _put(db, "cheer", "reports", {"items": [*q, {"cheer": cid, "to": u.id, "from": c["from"], "text": c["text"], "at": M.now_ms()}][-1000:]})
    audit(db, u.handle, "cheer.report", cid); db.commit(); return {"ok": True}


@router.get("/admin/cheers/reports")
def cheer_reports(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    return _kv(db, "cheer", "reports", {"items": []})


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
    _gate(db, u); since = M.now_ms() - 7 * 86_400_000
    recent = db.execute(select(M.Post.author_id, func.max(M.Post.at)).where(M.Post.at >= since, M.Post.hidden == False, M.Post.audience == "public").group_by(M.Post.author_id)).all()
    from .leaving import gone_for
    from .private_account import is_private
    cands = []
    for aid, _ in sorted(recent, key=lambda r: r[0]):
        x = db.get(M.User, aid)
        if gone_for(None, x) or _teen(x) or is_private(x): continue
        fol = db.scalar(select(func.count()).select_from(M.Edge).where(M.Edge.kind == "follow", M.Edge.target == aid)) or 0
        if fol < 1000: cands.append(x)
    slot = int(time.time() // 60)
    if not cands: return {"creator": None, "post": None, "endsAt": (slot + 1) * 60_000}
    x = cands[slot % len(cands)]
    p = db.scalar(select(M.Post).where(M.Post.author_id == x.id, M.Post.hidden == False, M.Post.audience == "public").order_by(M.Post.at.desc()).limit(1))
    return {"creator": {"id": x.id, "handle": x.handle, "name": x.name}, "post": p.id if p else None, "endsAt": (slot + 1) * 60_000}
