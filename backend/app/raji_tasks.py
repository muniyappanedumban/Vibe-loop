"""One task list, and tasks that wait for something (RAJI page samples 1 and 2, owner's yes 16 Dec). Extends rji_auto's tasks and rules; nothing here sends, posts or pays.

rjiTaskList (OFF)  a task can also have a priority, a deadline and a last day, be held, changed, and kept quiet at night. Fields on the same items in
                   KV ("rji", "tasks:<uid>"): priority low|normal|high, deadline ms, until ms, plannedAt ms (the time it was planned for, when quiet hours or a
                   retry moved dueAt), status also "held" (the person paused this one; "paused" stays the pause of everything) and "expired".
                   Quiet hours KV ("rji", "quiet:<uid>") {on, from, to}: India time; a high task comes through, the others come when the quiet ends.
rjiWhen (OFF)      KV ("rji", "watch:<uid>") {items: [{id, what, target, n, text, until, on, was, lastAt, state}]}: RAJI looks once a minute at something of the
                   person's OWN (stock of a product, hearts or comments of a post, followers) and tells them once when it is reached, and again only
                   after it went back. It ends on its last day."""
import datetime as dt, logging, re
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from . import models as M
from .config_resolver import BASE
from .db import get_db
from .feature_registry import META
from .kvutil import kv_lock
from .security import audit, current_user

log = logging.getLogger("vibeloop.rji")
router = APIRouter(tags=["rji-tasks"])
LIST, WHEN, NS, DAY = "rjiTaskList", "rjiWhen", "rji", 86_400_000
for _k in (LIST, WHEN): BASE["features"].setdefault(_k, False)
META[LIST] = ("rji", "vibeloop3", "normal", ["rji", "rjiScheduling"]); META[WHEN] = ("rji", "vibeloop3", "normal", ["rji", "rjiScheduling"])
OPEN = ("waiting", "paused", "held")
HM = re.compile(r"([01]\d|2[0-3]):[0-5]\d")


def _base(db: Session, u: M.User) -> bool:
    from .realtime import feature
    from .rji_ai import on_for
    return on_for(db, u) and feature(db, u, "rjiScheduling") is True

def list_on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return _base(db, u) and feature(db, u, "rjiTaskList") is True

def when_on(db: Session, u: M.User) -> bool:
    from .realtime import feature
    return _base(db, u) and feature(db, u, "rjiWhen") is True

def _doc(db: Session, key: str) -> dict:
    r = db.get(M.KV, (NS, key)); return dict((r.value if r else None) or {})


# ---------------------------------------------------------------- quiet hours
def quiet_of(db: Session, uid: str) -> dict: return {"on": False, "from": "22:00", "to": "07:00", **_doc(db, f"quiet:{uid}")}

def quiet_end(q: dict, now: int) -> int | None:
    """The moment the quiet ends when it is quiet now, else None."""
    from .rji_auto import IST
    if not q.get("on") or q["from"] == q["to"]: return None
    t = dt.datetime.fromtimestamp(now / 1000, IST); hm = t.strftime("%H:%M"); over = q["from"] > q["to"]
    if not (hm >= q["from"] or hm < q["to"] if over else q["from"] <= hm < q["to"]): return None
    h, m = map(int, q["to"].split(":")); end = t.replace(hour=h, minute=m, second=0, microsecond=0)
    return int((end if end > t else end + dt.timedelta(days=1)).timestamp() * 1000)

class QuietIn(BaseModel): on: bool; start: str = Field(default="22:00", pattern=HM.pattern + "$"); end: str = Field(default="07:00", pattern=HM.pattern + "$")

@router.put("/rji/quiet")
def put_quiet(b: QuietIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not list_on(db, u): raise HTTPException(404, "Not available")
    if b.on and b.start == b.end: raise HTTPException(422, "Choose two different times")
    row = kv_lock(db, NS, f"quiet:{u.id}", {}); row.value = {"on": b.on, "from": b.start, "to": b.end}; db.commit(); return row.value


# ---------------------------------------------------------------- 1. the task list
class More(BaseModel):
    """What a task may also have. Everything is optional; an empty deadline or 0 days takes it away."""
    priority: Literal["low", "normal", "high"] | None = None
    deadline: str | None = Field(default=None, max_length=80); untilDays: int | None = Field(default=None, ge=0, le=365)

def extras(b: More, now: int) -> dict:
    from .rji_auto import parse_when
    out: dict = {}
    if b.priority is not None: out["priority"] = b.priority
    if b.deadline is not None:
        out["deadline"] = parse_when(b.deadline, now, soft=True) if b.deadline.strip() else None
        if b.deadline.strip() and not out["deadline"]: raise HTTPException(422, "Say the deadline like 'on Friday at 6 pm' or 'tomorrow'")
    if b.untilDays is not None: out["until"] = now + b.untilDays * DAY if b.untilDays else None
    return out

class Change(More):
    text: str | None = Field(default=None, max_length=300); when: str | None = Field(default=None, min_length=1, max_length=80)
    trigger: Literal["at", "daily", "weekly"] | None = None; hold: bool | None = None

@router.put("/rji/tasks/{tid}")
def change(tid: str, b: Change, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not list_on(db, u): raise HTTPException(404, "Not available")
    from .rji_ai import gate
    from .rji_auto import _held, when_of
    gate(db, u, "scheduling", count=False, switches=False); now = M.now_ms(); row, items = _held(db, f"tasks:{u.id}")
    t = next((x for x in items if x["id"] == tid and x.get("status") in OPEN), None)
    if not t: raise HTTPException(404, "This task is over or was removed")
    if b.text is not None:
        if t["action"] == "remind" and not b.text.strip(): raise HTTPException(422, "Say what to remind you of")
        t["payload"] = {**(t.get("payload") or {}), "text": b.text.strip()}
    if b.when is not None:
        m = when_of(db, "", b.when, now); t["dueAt"], t["tries"], t["error"] = m.due, 0, None; t.pop("plannedAt", None)
        if m.trigger != "at" and b.trigger in (None, "at"): b.trigger = m.trigger      # "every day at 9" typed as the new time
    if b.trigger is not None: t["trigger"] = b.trigger
    t.update(extras(b, now))
    if b.hold is True: t["status"] = "held"
    elif b.hold is False and t["status"] == "held":
        from .rji_ai import settings_of
        t["status"] = "paused" if settings_of(db, u)["paused"] else "waiting"
        if int(t["dueAt"]) <= now and t["trigger"] in ("daily", "weekly"): t["dueAt"] = later(int(t["dueAt"]), t["trigger"], now)      # it was held past its time: the next one, not a late one
    row.value = {"items": items}; audit(db, u.handle, "rji.task", f"{tid} changed"); db.commit(); return t

def later(at: int, trigger: str, now: int) -> int:
    step = DAY if trigger == "daily" else 7 * DAY
    at += step
    while at <= now: at += step
    return at

def before(t: dict, now: int, quiet: int | None) -> bool:
    """From run_due, before a due task runs. True: it does not run now (its last day is over, or it is quiet)."""
    if t.get("until") and now > t["until"]: t["status"] = "expired"; return True
    if quiet and t.get("priority") != "high": t.setdefault("plannedAt", t["dueAt"]); t["dueAt"] = quiet; return True
    return False

def extra_of(db: Session, u: M.User) -> dict:
    """What GET /rji/tasks also says while the list is on: the requests waiting for a yes are on the same page."""
    from .rji_auto import _items
    return {"full": True, "quiet": quiet_of(db, u.id), "asks": [{"id": x["id"], "title": x.get("title"), "words": (x.get("draft") or "")[:120], "endsAt": x.get("endsAt")} for x in _items(db, f"inbox:{u.id}") if x.get("kind") == "ask" and x.get("status") == "waiting" and int(x.get("endsAt") or 0) > M.now_ms()]}


# ---------------------------------------------------------------- 2. tasks that wait for something
WHAT = {"stock": "stock goes below", "likes": "hearts reach", "comments": "comments reach", "followers": "followers reach"}

def value(db: Session, u: M.User, what: str, target: str | None) -> tuple[int, str]:
    """(the number now, its name). Only the person's own; raises when it is gone or not theirs."""
    if what == "followers": return int(db.scalar(select(func.count()).select_from(M.Edge).where(M.Edge.kind == "follow", M.Edge.target == u.id)) or 0), "My followers"
    if what == "stock":
        p = db.get(M.Product, target or "")
        if not p or p.creator_id != u.id or not p.active: raise HTTPException(404, "Choose one of your products")
        if p.stock is None: raise HTTPException(409, "This product has no counted stock. Type its stock in your shop first.")
        return p.stock, p.title
    p = db.get(M.Post, target or "")
    if not p or p.author_id != u.id or p.hidden: raise HTTPException(404, "Choose one of your posts")
    q = select(func.count()).select_from(M.PostReaction).where(M.PostReaction.post_id == p.id) if what == "likes" else select(func.count()).select_from(M.Comment).where(M.Comment.post_id == p.id, M.Comment.by != u.id)
    return int(db.scalar(q) or 0), (p.text or "").strip()[:60] or "My post"

def reached(what: str, v: int, n: int) -> bool: return v < n if what == "stock" else v >= n

class WatchIn(BaseModel):
    id: str | None = Field(default=None, max_length=40); what: Literal["stock", "likes", "comments", "followers"]; target: str | None = Field(default=None, max_length=40)
    n: int = Field(ge=1, le=100_000_000); text: str = Field(default="", max_length=200); untilDays: int = Field(default=30, ge=1, le=365); on: bool = True

def _watches(db: Session, u: M.User) -> list:
    out = []
    for w in _doc(db, f"watch:{u.id}").get("items") or []:
        try: v, name = value(db, u, w["what"], w.get("target")); gone = False
        except HTTPException: v, name, gone = None, w.get("name") or "", True
        out.append({**w, "now": v, "name": name, "state": "gone" if gone else "ended" if w["until"] < M.now_ms() else "held" if not w["on"] else "reached" if reached(w["what"], v, w["n"]) else "watching"})
    return out

@router.get("/rji/watches")
def watches(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not when_on(db, u): raise HTTPException(404, "Not available")
    from .rji_ai import gate
    g = gate(db, u, "automations", count=False, switches=False)
    prods = db.scalars(select(M.Product).where(M.Product.creator_id == u.id, M.Product.active.is_(True), M.Product.stock.is_not(None)).order_by(M.Product.at.desc()).limit(30))
    posts = db.scalars(select(M.Post).where(M.Post.author_id == u.id, M.Post.hidden.is_(False)).order_by(M.Post.at.desc()).limit(15))
    return {"items": _watches(db, u), "limit": g["value"], "products": [{"id": p.id, "name": p.title, "now": p.stock} for p in prods], "posts": [{"id": p.id, "name": (p.text or "").strip()[:60] or "My post"} for p in posts]}

@router.put("/rji/watches")
def put_watch(b: WatchIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not when_on(db, u): raise HTTPException(404, "Not available")
    from .rji_ai import gate
    g = gate(db, u, "automations", count=False, switches=False); _v, name = value(db, u, b.what, b.target)
    row = kv_lock(db, NS, f"watch:{u.id}", {"items": []}); items = list((row.value or {}).get("items") or [])
    old = next((x for x in items if x["id"] == b.id), None) if b.id else None
    if b.id and not old: raise HTTPException(404, "This was removed")
    if not old and isinstance(g["value"], int) and len(items) >= g["value"]: raise HTTPException(429, f"Your plan allows {g['value']} of these.")
    same = old and (old["what"], old.get("target"), old["n"]) == (b.what, b.target, b.n)      # only another limit starts it again: switching off and on does not tell twice
    it = {"id": old["id"] if old else M.nid("watch"), "what": b.what, "target": b.target if b.what != "followers" else None, "name": name, "n": b.n, "text": b.text.strip(), "until": M.now_ms() + b.untilDays * DAY, "days": b.untilDays, "on": b.on,
          "was": bool(old["was"]) if same else False, "lastAt": old.get("lastAt") if same else None}
    row.value = {"items": [it if x["id"] == it["id"] else x for x in items] if old else [*items, it]}; audit(db, u.handle, "rji.watch", f"{it['id']} {b.what}"); db.commit()
    return next(x for x in _watches(db, u) if x["id"] == it["id"])

@router.delete("/rji/watches/{wid}")
def drop_watch(wid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not when_on(db, u): raise HTTPException(404, "Not available")
    row = kv_lock(db, NS, f"watch:{u.id}", {"items": []}); row.value = {"items": [x for x in (row.value or {}).get("items") or [] if x["id"] != wid]}; db.commit(); return {"ok": True}

def run_watches(db: Session, now: int | None = None) -> int:
    """Once a minute from the rji loop. Each person's list is locked while it is looked at, so two servers never tell twice."""
    from .ai_stop import stopped
    from .rji_auto import _held, _ready
    now = now or M.now_ms(); told = 0
    if stopped(db): return 0
    for key in list(db.scalars(select(M.KV.key).where(M.KV.ns == NS, M.KV.key.like("watch:%")))):
        try:
            u = db.get(M.User, key.split(":", 1)[1])
            if not u or u.suspended or not when_on(db, u): continue
            if list_on(db, u) and quiet_end(quiet_of(db, u.id), now): continue      # quiet: it is looked at again in the morning
            row, items = _held(db, key); hit = False
            for w in items:
                if not w["on"] or w["until"] < now: continue
                try: v, name = value(db, u, w["what"], w.get("target"))
                except HTTPException: continue      # gone: the page says so
                yes = reached(w["what"], v, w["n"])
                if yes and not w["was"]:
                    if not _ready(db, u, "scheduling"): continue      # paused, off or not in the plan: told when that is over
                    db.add(M.Notice(user_id=u.id, kind="rji", title="RAJI: it happened", body=(w["text"] or f"{name}: {WHAT[w['what']]} {w['n']}. It is {v} now.")[:200], route="RjiRules", params={"id": w["id"]})); w["lastAt"] = now; told += 1
                if yes != w["was"]: w["was"] = yes; hit = True
            if hit: row.value = {"items": items}
            db.commit()
        except Exception: db.rollback(); log.exception("rji watches of %s failed", key)
    return told
